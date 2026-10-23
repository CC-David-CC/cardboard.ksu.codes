"""Real browser check using an isolated local database; never touches user projects."""
import os, socket, subprocess, sys, time, urllib.request
from pathlib import Path
from playwright.sync_api import sync_playwright, expect
ROOT=Path(__file__).resolve().parents[1]
OUT=Path(os.environ.get('CARDBOARD_CATALOG_EVIDENCE_DIR', ROOT/'.lab/reports/catalog-update'))
OUT.mkdir(parents=True,exist_ok=True)
with socket.socket() as s:
    s.bind(('127.0.0.1',0)); port=s.getsockname()[1]
base=f'http://127.0.0.1:{port}'
import tempfile
with tempfile.TemporaryDirectory(dir=ROOT/'.lab/data',prefix='catalog-browser-') as data:
    env=dict(os.environ,CARDBOARD_DATA_DIR=data)
    with (OUT/'server.log').open('w') as log:
        server=subprocess.Popen([sys.executable,'-m','uvicorn','app.main:app','--host','127.0.0.1','--port',str(port)],cwd=ROOT,env=env,stdout=log,stderr=log)
        try:
            for _ in range(120):
                try: urllib.request.urlopen(base+'/api/health',timeout=1); break
                except Exception: time.sleep(.5)
            with sync_playwright() as p:
                expect.set_options(timeout=60000)
                browser=p.chromium.launch(args=['--enable-webgl','--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader'])
                page=browser.new_page(viewport={'width':1440,'height':1100},has_touch=True);page.set_default_timeout(60000)
                page.add_init_script("window.webglRequests=0;const original=HTMLCanvasElement.prototype.getContext;HTMLCanvasElement.prototype.getContext=function(type,...args){if(type.includes('webgl'))window.webglRequests++;return original.call(this,type,...args);};")
                errors=[];page.on('pageerror',lambda error: errors.append(str(error)))
                page.goto(base+'/');expect(page.locator('#example-gallery img[data-ready=true]')).to_have_count(3)
                expect(page.locator('.hero-note')).to_have_count(0)
                page.screenshot(path=str(OUT/'01-home.png'),full_page=True)
                page.goto(base+'/catalog');expect(page.locator('#catalog-starters img[data-ready=true]')).to_have_count(3)
                expect(page.locator('#catalog-starters')).to_contain_text('by Cardboard Studio')
                page.locator('#catalog-starters .card-action').first.click();expect(page).to_have_url(__import__('re').compile('/signup'))
                page.screenshot(path=str(OUT/'02-guest-signup.png'),full_page=True)
                page.request.post(base+'/api/auth/signup',data={'username':'BrowserMaker','password':'test-password'})
                example=page.request.get(base+'/api/examples').json()[1]['document']
                for i in range(13):
                    doc=dict(example,name=f'Catalog study {i}')
                    assert page.request.post(base+'/api/projects',data=doc).status==201
                page.goto(base+'/catalog');expect(page.locator('#catalog-gallery .project-card')).to_have_count(12)
                expect(page.locator('#catalog-gallery')).to_contain_text('by BrowserMaker')
                expect(page.locator('#catalog-gallery img[data-ready=true]')).to_have_count(12)
                assert page.evaluate('window.webglRequests')==0
                page.screenshot(path=str(OUT/'03-catalog.png'),full_page=True)
                page.locator('#catalog-next').click();expect(page.locator('#catalog-gallery .project-card')).to_have_count(1)
                pid=page.request.get(base+'/api/projects').json()[0]['id']
                page.goto(base+'/projects/'+pid+'?explore=on&nav=fly&mode=all')
                canvas=page.locator('#viewer-canvas');expect(canvas).to_be_visible()
                expect(page.locator('#explorer-render-status')).to_have_text('Ready')
                canvas.scroll_into_view_if_needed();page.wait_for_timeout(300)
                box=canvas.bounding_box();cx=box['x']+box['width']/2;cy=box['y']+box['height']/2
                cdp=page.context.new_cdp_session(page)
                def touches(kind,points):
                    cdp.send('Input.dispatchTouchEvent',{'type':kind,'touchPoints':[{'x':x,'y':y,'id':i,'radiusX':4,'radiusY':4} for i,x,y in points]})
                for nav in ['fly','orbit']:
                    page.locator('#mode-'+nav).click();canvas.scroll_into_view_if_needed()
                    before=canvas.screenshot();version=int(canvas.get_attribute('data-render-version'))
                    touches('touchStart',[(1,cx-65,cy),(2,cx+65,cy)])
                    for step in range(1,7):
                        touches('touchMove',[(1,cx-65-step*5,cy+step*5),(2,cx+65+step*8,cy+step*5)])
                    touches('touchEnd',[]);page.wait_for_timeout(400)
                    assert int(canvas.get_attribute('data-render-version'))>version
                    after=canvas.screenshot(path=str(OUT/('05-touch-'+nav+'.png')))
                    assert after!=before
                for view in ['top','right','iso']:
                    page.locator('[data-testid="view-'+view+'"]').click();page.wait_for_timeout(250)
                    canvas.screenshot(path=str(OUT/('06-playground-'+view+'.png')))
                response=page.request.get(base+'/api/projects/'+pid+'/plans.pdf')
                assert response.status==200
                (OUT/'plans.pdf').write_bytes(response.body())
                import fitz
                pdf=fitz.open(stream=response.body(),filetype='pdf')
                assert any('CUT SHEET' in pg.get_text() for pg in pdf)
                for i,pg in enumerate(pdf):
                    if 'CUT SHEET' in pg.get_text():
                        pg.get_pixmap(matrix=fitz.Matrix(1,1)).save(str(OUT/'pdf-actual-scale.png'));break
                page.goto(base+'/my-projects');expect(page.locator('#project-gallery .project-card')).to_have_count(13)
                page.once('dialog',lambda dialog: dialog.dismiss());page.locator('.delete-project').first.click()
                expect(page.locator('#project-gallery .project-card')).to_have_count(13)
                def confirm(dialog):
                    assert 'Catalog study' in dialog.message
                    dialog.accept()
                page.once('dialog',confirm);page.locator('.delete-project').first.click()
                expect(page.locator('#project-gallery .project-card')).to_have_count(12)
                page.reload();expect(page.locator('#project-gallery .project-card')).to_have_count(12)
                expect(page.locator('#project-gallery img[data-ready=true]')).to_have_count(12)
                page.screenshot(path=str(OUT/'04-library.png'),full_page=True)
                assert page.request.get(base+'/api/catalog').json()['total']==13
                assert not errors,errors
                browser.close()
            print('PASS: guest signup, attributed segments, pagination, cancel/confirm removal, persistence, two-finger Fly/Orbit, camera views, PDF; no browser errors')
        finally:
            server.terminate();server.wait(timeout=20)
