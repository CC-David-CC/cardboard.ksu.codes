#!/usr/bin/env python3
"""Start isolated real service -> run black-box pytest/browser/PDF -> save receipt.

This script is deliberately useful before implementation: its failure output tells Codex
which implementation gate is absent. It NEVER manufactures a passing receipt.
"""
import datetime as dt
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request
import xml.etree.ElementTree as ET

ROOT=Path(__file__).resolve().parents[1]
RUN_ID=dt.datetime.now(dt.timezone.utc).strftime('%Y%m%dT%H%M%SZ')
REPORT=ROOT/'.lab'/'reports'/RUN_ID
REPORT.mkdir(parents=True,exist_ok=True)
(REPORT/'screenshots').mkdir(exist_ok=True)
(REPORT/'pdf-pages').mkdir(exist_ok=True)

def free_port():
    with socket.socket(socket.AF_INET,socket.SOCK_STREAM) as s:
        s.bind(('127.0.0.1',0))
        return s.getsockname()[1]

def run_command(command,**kw):
    try:
        return subprocess.run(command,cwd=ROOT,capture_output=True,text=True,**kw)
    except Exception as exc:
        return type('Failure',(),dict(returncode=124 if isinstance(exc,subprocess.TimeoutExpired) else 127,stdout='',stderr=f'{type(exc).__name__}: {exc}'))()

def junit_stats(path):
    if not path.exists():return {}
    root=ET.parse(path).getroot()
    suites=[root] if root.tag=='testsuite' else root.findall('.//testsuite')
    if not suites:return {}
    # pytest commonly writes one testsuite; nested suites sum leaf suites only
    selected=[s for s in suites if not s.findall('testsuite')]
    return {k:sum(int(s.attrib.get(k,0)) for s in selected) for k in ('tests','failures','errors','skipped')}

def make_sheet():
    from PIL import Image,ImageOps,ImageDraw
    images=sorted((REPORT/'screenshots').glob('*.png'))
    if not images:return
    width=1200; tile_w=570; tile_h=380
    rows=(len(images)+1)//2
    sheet=Image.new('RGB',(width,rows*tile_h+20),'#faf8f3')
    draw=ImageDraw.Draw(sheet)
    for i,p in enumerate(images):
        pic=Image.open(p).convert('RGB')
        pic.thumbnail((550,330))
        x=20+(i%2)*600; y=20+(i//2)*tile_h
        sheet.paste(pic,(x,y+24))
        draw.text((x,y+4),p.name,fill='#222222')
    sheet.save(REPORT/'contact-sheet.png')

def main():
    output={'id':RUN_ID,'status':'FAIL','project':'Cardboard Studio v0.1.0',
            'run_dir':str(REPORT),'started_utc':dt.datetime.now(dt.timezone.utc).isoformat(),
            'steps':{},'artifacts':[],'notes':[]}
    build=run_command([sys.executable,'-m','compileall','-q','app'])
    dependencies=run_command([sys.executable,'-m','pip','check'])
    versions=run_command([sys.executable,'-c',
        "import sys,importlib.metadata as m; print(sys.version); [print(p+'=='+m.version(p)) for p in ['fastapi','uvicorn','reportlab','playwright','PyMuPDF','Pillow','pytest','argon2-cffi']]"])
    (REPORT/'build.log').write_text(build.stdout+build.stderr+dependencies.stdout+dependencies.stderr+versions.stdout+versions.stderr,encoding='utf-8')
    output['steps']['build']=build.returncode
    output['steps']['dependencies']=dependencies.returncode
    selfcheck=run_command([sys.executable,'tools/selfcheck.py'])
    (REPORT/'selfcheck.log').write_text(selfcheck.stdout+selfcheck.stderr,encoding='utf-8')
    output['steps']['handoff_selfcheck']=selfcheck.returncode
    if selfcheck.returncode!=0:
        output['notes'].append('Handoff fixture selfcheck failed; do not proceed.')
        finish(output)
        return 1
    port=free_port(); url=f'http://127.0.0.1:{port}'
    local_temp=ROOT/'.lab'/'data'
    local_temp.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='cardboard-verify-',dir=local_temp) as data_dir:
        env=os.environ.copy()
        env.update({'CARDBOARD_DATA_DIR':data_dir,
                    'CARDBOARD_BASE_URL':url,
                    'CARDBOARD_EVIDENCE_DIR':str(REPORT),
                    'PYTHONUNBUFFERED':'1'})
        with (REPORT/'server.log').open('wb') as output_file:
            try:
                server=subprocess.Popen([
                    sys.executable,'-m','uvicorn','app.main:app',
                    '--host','127.0.0.1','--port',str(port),
                ],cwd=ROOT,env=env,stdout=output_file,stderr=subprocess.STDOUT)
            except Exception as exc:
                output['notes'].append('Could not start uvicorn: '+repr(exc))
                finish(output)
                return 1
            try:
                alive=False
                for _ in range(90):
                    if server.poll() is not None:break
                    try:
                        with urllib.request.urlopen(url+'/api/health',timeout=.6) as r:
                            if r.status==200:alive=True;break
                    except Exception:time.sleep(.25)
                output['steps']['server_started']=0 if alive else 1
                if not alive:
                    output['notes'].append('Server never reported health. See server.log.')
                    finish(output)
                    return 1
                cmd=[sys.executable,'-m','pytest','acceptance/tests','-q','-ra',
                     '--junitxml='+str(REPORT/'junit.xml')]
                result=run_command(cmd,env=env,timeout=600)
                (REPORT/'pytest.log').write_text(result.stdout+'\n'+result.stderr,encoding='utf-8')
                output['steps']['independent_pytest']=result.returncode
                output['tests']=junit_stats(REPORT/'junit.xml')
                production=run_command([sys.executable,'-m','pytest','tests','-q','-ra',
                    '--basetemp='+str(Path(data_dir)/'pytest'),
                    '--junitxml='+str(REPORT/'production-junit.xml')],env=env,timeout=180)
                (REPORT/'production-tests.log').write_text(production.stdout+'\n'+production.stderr,encoding='utf-8')
                output['steps']['production_pytest']=production.returncode
                output['production_tests']=junit_stats(REPORT/'production-junit.xml')
                extended=run_command([sys.executable,'tools/extended_check.py'],env=env,timeout=360)
                (REPORT/'extended-checks.log').write_text(extended.stdout+'\n'+extended.stderr,encoding='utf-8')
                output['steps']['extended_checks']=extended.returncode
                autosave_env=dict(env,CARDBOARD_AUTOSAVE_EVIDENCE_DIR=str(REPORT/'autosave'))
                autosave=run_command([sys.executable,'tools/check_autosave.py'],env=autosave_env,timeout=240)
                (REPORT/'autosave-checks.log').write_text(autosave.stdout+'\n'+autosave.stderr,encoding='utf-8')
                output['steps']['autosave_checks']=autosave.returncode
                try: make_sheet()
                except Exception as e:output['notes'].append('Contact sheet error: '+repr(e))
                mandatory=[
                    'screenshots/01-landing.png','screenshots/02-edit-layer.png',
                    'screenshots/03-isometric.png','screenshots/04-top.png',
                    'screenshots/05-front.png','screenshots/06-side.png',
                    'screenshots/07-exploded.png','screenshots/08-approved.png',
                    'plans.pdf','approved-bundle.zip','contact-sheet.png',
                    'screenshots/20-home-examples.png','screenshots/25-my-projects.png',
                    'ten-user-concurrency.json','example-validation.json','viewer-validation.json',
                    'screenshots/27-fullscreen-explorer.png','8x10-plans.pdf','100-repeated-layers.pdf',
                    'gable-house-bundle.zip','wandering-arch-bundle.zip','future-shock-bundle.zip',
                    'home-static-preview-check.json','screenshots/28-home-static-previews.png',
                    'autosave/receipt.json','autosave/01-countdown.png','autosave/05-saved-idle.png',
                ]
                for path in sorted(REPORT.rglob('*')):
                    if path.is_file():output['artifacts'].append(str(path.relative_to(REPORT)))
                missing=[f for f in mandatory if not (REPORT/f).exists()]
                output['missing_evidence']=missing
                stats=output['tests']
                passed=(build.returncode==0 and dependencies.returncode==0 and
                        result.returncode==0 and production.returncode==0 and extended.returncode==0 and autosave.returncode==0 and
                        output['production_tests'].get('skipped',0)==0 and stats.get('tests',0)==44 and
                        stats.get('failures',0)==0 and stats.get('errors',0)==0 and
                        stats.get('skipped',0)==0 and not missing)
                output['status']='PASS' if passed else 'FAIL'
                if not passed:
                    output['notes'].append('Validation incomplete. Fix implementation and rerun. No skips permitted.')
            finally:
                server.terminate()
                try:server.wait(timeout=7)
                except subprocess.TimeoutExpired:server.kill();server.wait()
    finish(output)
    return 0 if output['status']=='PASS' else 1

def finish(output):
    output['completed_utc']=dt.datetime.now(dt.timezone.utc).isoformat()
    (REPORT/'receipt.json').write_text(json.dumps(output,indent=2)+'\n',encoding='utf-8')
    print(f"{output['status']} — evidence: {REPORT}")
    print('Steps:',output['steps'])
    if output.get('tests'):print('Tests:',output['tests'])
    for note in output['notes']:print('Note:',note)
    if output.get('missing_evidence'):print('Missing:',output['missing_evidence'])

if __name__=='__main__':raise SystemExit(main())
