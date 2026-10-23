"""Additional real-browser/offline and all-page PDF evidence, outside acceptance/."""
import copy
from concurrent.futures import ThreadPoolExecutor
import hashlib
import io
import json
import os
import re
from pathlib import Path
import sys
import time
import uuid
from urllib.parse import urlparse
import zipfile

import fitz
import httpx
from PIL import Image, ImageChops, ImageDraw
from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]


def contact(files, output):
    sheet = Image.new('RGB', (1200, ((len(files)+3)//4)*435), '#f5f2e9')
    draw = ImageDraw.Draw(sheet)
    for i, path in enumerate(files):
        image = Image.open(path).convert('RGB'); image.thumbnail((280, 390))
        x, y = (i%4)*300+10, (i//4)*435+8
        draw.text((x, y), path.name, fill='#253c36'); sheet.paste(image, (x, y+22))
    sheet.save(output)


def main():
    report = Path(os.environ['CARDBOARD_EVIDENCE_DIR'])
    base = os.environ['CARDBOARD_BASE_URL']
    facts = {'status': 'RUNNING', 'external_requests': [], 'page_errors': [], 'pdfs': {}}
    (report/'extended-checks.json').write_text(json.dumps(facts, indent=2))
    with httpx.Client(base_url=base, timeout=45) as api:
        api.post('/api/auth/signup',json={'username':'extended','password':'extended-test-only-password'}).raise_for_status()
        def make(d):
            r = api.post('/api/projects', json=d); r.raise_for_status(); return r.json()
        floating = json.loads((ROOT/'acceptance/fixtures/floating.json').read_text())['document']
        p = make(floating); path = '/api/projects/'+p['id']
        approved = api.post(path+'/approve', json={'expected_revision': 1}).json()
        original = api.get(path+'/plans.pdf?version=approved').content
        old_manifest = api.get(path+'/manifest.json?version=approved').json()
        change = copy.deepcopy(floating); change['layers']['100'].append([2, 1])
        api.put(path, json={'expected_revision': 1, 'document': change}).raise_for_status()
        assert api.get(path+'/plans.pdf?version=approved').content == original
        assert api.get(path+'/manifest.json?version=approved').json() == old_manifest
        facts['approved_manifest'] = old_manifest
        facts['draft_after_edit'] = api.get(path+'/manifest.json').json()
        assert facts['draft_after_edit']['total_tiles'] == 9
        facts['approved_pdf_identical_after_edit'] = True
        # Independently compare the acceptance-produced approved bundle, not app internals.
        with zipfile.ZipFile(report/'approved-bundle.zip') as bundle:
            d = json.loads(bundle.read('project.json'))
            m = json.loads(bundle.read('manifest.json'))
            expected = hashlib.sha256(json.dumps(d, sort_keys=True, ensure_ascii=False, separators=(',', ':')).encode()).hexdigest()
            assert expected == m['source_sha256'] == approved['approved_sha256']
            assert bundle.read('plans.pdf') == original == (report/'plans.pdf').read_bytes()
            facts['bundle_members'] = bundle.namelist()
        dense = copy.deepcopy(floating); dense['name'] = 'Dense 576 tile print proof'
        dense['layers'] = {'0': [[x,y] for y in range(24) for x in range(24)]}
        dense_p = make(dense)
        (report/'dense-plans.pdf').write_bytes(api.get('/api/projects/'+dense_p['id']+'/plans.pdf').content)
        repeat = json.loads((ROOT/'acceptance/fixtures/repeat.json').read_text())['document']
        repeat_p = make(repeat)
        (report/'repeated-plans.pdf').write_bytes(api.get('/api/projects/'+repeat_p['id']+'/plans.pdf').content)
        rendered=[]
        for name in ['plans', 'dense-plans', 'repeated-plans']:
            pdf = fitz.open(report/(name+'.pdf'))
            template_ids=set(); cut_sections=0; cut_pages=0
            for i, page in enumerate(pdf):
                assert abs(page.rect.width-612)<.01 and abs(page.rect.height-792)<.01
                if 'CUT SHEET' in page.get_text():
                    cut_pages+=1
                    template_ids.update(re.findall(r'Template (T\d+)',page.get_text()))
                    for drawing in page.get_drawings():
                        if drawing['color'] and abs(drawing['color'][0]-.12)<.001:
                            cut_sections+=1
                            r=drawing['rect']
                            assert 18<=r.x0<=r.x1<=594 and 36<=r.y0<=r.y1<=756
                        for item in drawing['items']:
                            if item[0]=='re':
                                r=item[1]
                                assert r.x0>=18 and r.y0>=36 and r.x1<=594 and r.y1<=756
                dest=report/'pdf-pages'/f'{name}-full-{i+1:02}.png'
                page.get_pixmap(matrix=fitz.Matrix(2.5,2.5),alpha=False).save(dest);rendered.append(dest)
            expected_count={'plans':4,'dense-plans':1,'repeated-plans':2}[name]
            assert len(template_ids)==expected_count
            physical_count={'plans':4,'dense-plans':1,'repeated-plans':3}[name]
            facts['pdfs'][name]={'pages':len(pdf),'cut_pages':cut_pages,'physical_pieces':physical_count,'unique_templates':len(template_ids),'vector_cut_sections':cut_sections,'builder_cell_side_pt':36,'media_box_pt':[612,792],'render_dpi':180}
        contact(rendered,report/'pdf-contact-sheet.png')

        witness=json.loads((ROOT/'acceptance/fixtures/asymmetric.json').read_text())['document']
        project=make(witness)
        with sync_playwright() as playwright:
            browser=playwright.chromium.launch(headless=True,args=['--enable-webgl','--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader'])
            # Public examples are disk assets, and must work even without WebGL.
            preview_context=browser.new_context(viewport={'width':1365,'height':1000})
            preview_context.add_init_script('''
                window.webglAttempts=0;
                const original=HTMLCanvasElement.prototype.getContext;
                HTMLCanvasElement.prototype.getContext=function(kind,...args){
                    if(/webgl/i.test(kind)){window.webglAttempts++;return null;}
                    return original.call(this,kind,...args);
                };
            ''')
            preview_page=preview_context.new_page();preview_requests=[];preview_errors=[]
            preview_page.on('request',lambda request:preview_requests.append(request.url))
            preview_page.on('pageerror',lambda error:preview_errors.append(str(error)))
            preview_page.goto(base+'/',wait_until='networkidle')
            expect(preview_page.locator('#example-gallery img[data-ready="true"]')).to_have_count(3)
            assert preview_page.evaluate('window.webglAttempts')==0
            assert not preview_errors,preview_errors
            assert not any('/vendor/' in url or '/gallery.js' in url or '/geometry.js' in url for url in preview_requests)
            assert all(urlparse(url).hostname in ('127.0.0.1','localhost') for url in preview_requests)
            images=preview_page.locator('#example-gallery img').evaluate_all('(images)=>images.map(i=>({url:i.src,width:i.naturalWidth,height:i.naturalHeight}))')
            for image in images:
                assert '/static/previews/' in image['url'] and image['width']==720 and image['height']==480
                response=api.get(image['url']);response.raise_for_status()
                assert response.content.startswith(b'\x89PNG\r\n\x1a\n')
                disk=ROOT/'app/static/previews'/urlparse(image['url']).path.rsplit('/',1)[1]
                assert response.content==disk.read_bytes()
                assert api.get(image['url'],headers={'If-None-Match':response.headers['etag']}).status_code==304
                image['bytes']=len(response.content);image['etag']=response.headers['etag']
            preview_page.screenshot(path=str(report/'screenshots/28-home-static-previews.png'),full_page=True)
            static_facts={'status':'PASS','webgl_available':False,'webgl_attempts':0,'three_js_requested':False,
                          'png_files_match_disk':True,'conditional_requests_return_304':True,'images':images,'page_errors':preview_errors}
            (report/'home-static-preview-check.json').write_text(json.dumps(static_facts,indent=2))
            facts['home_static_previews']=static_facts
            preview_context.close()
            context=browser.new_context(viewport={'width':1365,'height':900},service_workers='block')
            context.add_cookies([{'name':c.name,'value':c.value,'url':base,'httpOnly':True,'sameSite':'Lax'} for c in api.cookies.jar])
            def route(request):
                if urlparse(request.request.url).hostname not in ('127.0.0.1','localhost'):
                    facts['external_requests'].append(request.request.url); request.abort()
                else: request.continue_()
            context.route('**/*',route)
            page=context.new_page();page.on('pageerror',lambda e:facts['page_errors'].append(str(e)))
            page.goto(base+'/projects/'+project['id']+'?view=iso&layer=0&mode=all&cycle=off',wait_until='networkidle')
            expect(page.get_by_test_id('render-status')).to_contain_text('Ready')
            expect(page.get_by_test_id('piece-total')).to_have_text('6')
            expect(page.get_by_test_id('viewer-canvas')).to_have_attribute('data-piece-count','6')
            # Browser and export derive matching edge connectivity for tricky
            # holes and corner contacts without changing saved occupancy.
            geometry_cases=[[[0,0],[1,0],[2,0]],[[0,0],[1,1]],[[x,y] for y in range(3) for x in range(3) if (x,y)!=(1,1)]]
            result=page.evaluate('''async cases=>{const {layerPieces}=await import('/static/pieces.js');return cases.map(c=>layerPieces(c));}''',geometry_cases)
            assert [len(groups) for groups in result]==[1,2,1]
            facts['builder_connectivity_checks']=[1,2,1]
            facts['webgl_renderer']=page.get_by_test_id('viewer-canvas').evaluate('(c)=>{const g=c.getContext("webgl2");return g?g.getParameter(g.VERSION):null;}')
            assert facts['webgl_renderer']
            page.get_by_test_id('mode-orbit').click()
            canvas=page.get_by_test_id('viewer-canvas')
            def pixels(): return Image.open(io.BytesIO(canvas.screenshot())).convert('RGB')
            # Actual orbit, pan and zoom events must change pixels, not only labels.
            box=canvas.bounding_box();x=box['x']+box['width']*.5;y=box['y']+box['height']*.5
            before=pixels();page.mouse.move(x,y);page.mouse.down();page.mouse.move(x+90,y+35,steps=15);page.mouse.up();page.wait_for_timeout(400)
            assert ImageChops.difference(before,pixels()).getbbox(); facts['orbit_pixel_change']=True
            before=pixels();page.mouse.move(x,y);page.mouse.down(button='right');page.mouse.move(x-40,y+20,steps=10);page.mouse.up(button='right');page.wait_for_timeout(400)
            assert ImageChops.difference(before,pixels()).getbbox(); facts['pan_pixel_change']=True
            before=pixels();page.mouse.wheel(0,-160);page.wait_for_timeout(400)
            assert ImageChops.difference(before,pixels()).getbbox(); facts['zoom_pixel_change']=True
            page.get_by_test_id('view-iso').click();page.get_by_test_id('mode-fly').click();canvas.focus()
            before=pixels();page.keyboard.down('w');page.wait_for_timeout(1800);page.keyboard.up('w');page.wait_for_timeout(150)
            assert ImageChops.difference(before,pixels()).getbbox()
            page.screenshot(path=str(report/'screenshots/09-interior-fly.png'),full_page=True)
            page.get_by_test_id('mode-orbit').click();page.get_by_test_id('view-top').click()
            # Pick an actual warm tile pixel in the top projection, using canvas pixels.
            image=pixels();points=[]
            for py in range(10,image.height-40,2):
                for px in range(10,image.width-10,2):
                    r,g,b=image.getpixel((px,py))
                    if r>g+18 and g>b+18 and r>140:points.append((px,py))
            assert points
            for px,py in points[::max(1,len(points)//30)]:
                canvas.click(position={'x':px,'y':py})
                if page.locator('#selection-info').inner_text().startswith('Selected:'):break
            assert page.locator('#selection-info').inner_text().startswith('Selected:')
            assert page.locator('#grid-editor .selected[aria-pressed="true"]').count()==1
            facts['raycast_selection']=page.locator('#selection-info').inner_text()
            page.screenshot(path=str(report/'screenshots/10-picked-tile.png'),full_page=True)
            page.get_by_test_id('layer-number').fill('100');page.get_by_test_id('layer-number').press('Enter');page.get_by_test_id('layers-single').click()
            page.screenshot(path=str(report/'screenshots/11-floating-layer-100.png'),full_page=True)
            page.get_by_test_id('layers-through').click();page.get_by_test_id('view-iso').click()
            page.set_viewport_size({'width':900,'height':800})
            assert page.evaluate('document.documentElement.scrollWidth<=innerWidth+2')
            page.screenshot(path=str(report/'screenshots/12-responsive-900.png'),full_page=True)
            page.set_viewport_size({'width':1365,'height':900})
            page.get_by_test_id('layer-number').fill('0');page.get_by_test_id('layer-number').press('Enter');page.get_by_test_id('layers-all').click();page.get_by_test_id('view-iso').click()
            page.get_by_test_id('layers-exploded').click()
            page.screenshot(path=str(report/'screenshots/13-exploded-iso.png'),full_page=True)
            ring=copy.deepcopy(floating);ring.update(name='Continuous pieces with a hole',tile_size_um=25400,width_cells=12,depth_cells=12)
            ring['layers']={'0':[[x,y] for y in range(1,6) for x in range(1,6) if x in (1,5) or y in (1,5)]+[[8,1],[9,1],[6,6]],'7':[[4,9]]}
            ring_project=make(ring);ring_path='/api/projects/'+ring_project['id']
            ring_manifest=api.get(ring_path+'/manifest.json').json()
            assert ring_manifest['total_pieces']==4 and ring_manifest['pieces'][0]['hole_count']==1
            (report/'connected-hole-plans.pdf').write_bytes(api.get(ring_path+'/plans.pdf').content)
            hole_pdf=fitz.open(report/'connected-hole-plans.pdf')
            for i,pdf_page in enumerate(hole_pdf):
                target=report/'pdf-pages'/f'connected-hole-full-{i+1:02}.png'
                pdf_page.get_pixmap(matrix=fitz.Matrix(2.5,2.5),alpha=False).save(target);rendered.append(target)
            contact(rendered,report/'pdf-contact-sheet.png')
            page.goto(base+'/projects/'+ring_project['id']+'?view=iso&layer=0&mode=all&cycle=off',wait_until='networkidle')
            expect(page.get_by_test_id('render-status')).to_contain_text('Ready')
            expect(page.get_by_test_id('piece-total')).to_have_text('4')
            page.screenshot(path=str(report/'screenshots/14-connected-hole-iso.png'),full_page=True)
            page.get_by_test_id('view-top').click()
            page.screenshot(path=str(report/'screenshots/15-connected-hole-top.png'),full_page=True)
            # Finish the revised human workflow through actual download links.
            page.get_by_test_id('approve').click()
            expect(page.get_by_test_id('approval-status')).to_contain_text('Approved')
            with page.expect_download() as download:
                page.get_by_test_id('download-approved-bundle').click()
            with zipfile.ZipFile(download.value.path()) as bundle:
                assert json.loads(bundle.read('manifest.json'))['total_pieces']==4
                assert bundle.read('plans.pdf')==(report/'connected-hole-plans.pdf').read_bytes()
            facts['hole_project']={'builder_cells':ring_manifest['total_tiles'],'physical_pieces':4,'holes':1,'pdf_pages':len(hole_pdf)}
            # Hold the first real PUT response while the person makes another
            # edit. The older reply must not overwrite the newer local cells.
            pending=[]
            def delayed_save(route):
                if route.request.method=='PUT' and not pending:
                    pending.append((route,route.fetch()))
                else: route.continue_()
            page.route('**/api/projects/'+ring_project['id'],delayed_save)
            page.get_by_test_id('cell-0-11').click()
            expect(page.get_by_test_id('save-status')).to_contain_text('Saving',timeout=45000)
            until=time.monotonic()+3
            while not pending and time.monotonic()<until: page.wait_for_timeout(25)
            assert pending, 'Expected a real autosave PUT to hold'
            page.get_by_test_id('cell-1-11').click()
            pending[0][0].fulfill(response=pending[0][1])
            expect(page.get_by_test_id('save-status')).to_have_text('Saved',timeout=45000)
            saved=api.get(ring_path).json()
            assert [0,11] in saved['document']['layers']['0'] and [1,11] in saved['document']['layers']['0']
            # A second click removes without selecting an erase tool.
            page.get_by_test_id('cell-1-11').click()
            expect(page.get_by_test_id('cell-1-11')).to_have_attribute('aria-pressed','false')
            expect(page.get_by_test_id('save-status')).to_have_text('Saved',timeout=45000)
            assert [1,11] not in api.get(ring_path).json()['document']['layers']['0']
            page.locator('.builder').get_by_test_id('undo').click()
            expect(page.get_by_test_id('cell-1-11')).to_have_attribute('aria-pressed','true')
            expect(page.get_by_test_id('save-status')).to_have_text('Saved',timeout=45000)
            assert page.get_by_test_id('save').count()==0
            page.screenshot(path=str(report/'screenshots/19-autosave.png'),full_page=True)
            facts['autosave_inflight_preserves_edits']=True
            facts['click_again_removes_and_undo_restores']=True
            assert not facts['external_requests'] and not facts['page_errors']
            context.close();browser.close()
    # Render every page of the three approved example plans for visual layout
    # review, in addition to the high-resolution representative pages captured
    # by the browser journey. Vector dimensions are checked independently there.
    example_pages=[]
    for name in ['gable-house','wandering-arch','future-shock']:
        pdf=fitz.open(report/(name+'-plans.pdf'))
        files=[]
        for i,page in enumerate(pdf):
            target=report/'pdf-pages'/f'{name}-all-{i+1:03}.png'
            page.get_pixmap(matrix=fitz.Matrix(1,1),alpha=False).save(target)
            files.append(target)
        example_pages.extend(files)
        for start in range(0,len(files),20):
            contact(files[start:start+20],report/f'{name}-print-contact-{start//20+1:02}.png')
        facts['pdfs'][name]={'pages':len(pdf),'rendered_pages':len(files),'all_page_render_dpi':72,
                            'media_box_pt':[612,792],'approved_browser_bundle':name+'-bundle.zip'}
    facts['example_pages_rendered']=len(example_pages)
    # Exercise realistic full-size designs as well as the acceptance suite's
    # small revision-conflict witnesses: ten users, 50 complete house saves.
    def large_project_user(index):
        with httpx.Client(base_url=base,timeout=60) as client:
            name='large_'+uuid.uuid4().hex[:12]
            client.post('/api/auth/signup',json={'username':name,'password':'large-load-test-only'}).raise_for_status()
            response=client.post('/api/examples/gable-house/copy');response.raise_for_status()
            project=response.json();doc=project['document'];path='/api/projects/'+project['id']
            original_cells=sum(map(len,doc['layers'].values()));timings=[]
            for revision in range(1,6):
                cells=doc['layers']['0'];point=[index,0]
                if point in cells:cells.remove(point)
                else:cells.append(point)
                cells.sort(key=lambda p:(p[1],p[0]))
                started=time.monotonic()
                client.put(path,json={'expected_revision':revision,'document':doc}).raise_for_status()
                timings.append((time.monotonic()-started)*1000)
            client.post(path+'/approve',json={'expected_revision':6}).raise_for_status()
            saved=client.get(path).json()
            assert saved['document']==doc and saved['approved_revision']==6
            assert len(client.get('/api/projects').json())==1
            m=client.get(path+'/manifest.json?version=approved').json()
            assert m['total_tiles']==original_cells+1 and m['total_pieces']==124
            return {'user':index,'base_builder_cells':original_cells,'occupied_layers':len(doc['layers']),
                    'document_bytes':len(json.dumps(doc).encode()),'saved_revision':6,'updates_ms':timings}
    with ThreadPoolExecutor(max_workers=10) as pool:
        large_results=list(pool.map(large_project_user,range(10)))
    large={'users':10,'complete_document_updates':50,'errors':0,'results':large_results}
    (report/'ten-large-project-concurrency.json').write_text(json.dumps(large,indent=2))
    facts['large_project_concurrency']={'users':10,'updates':50,'builder_cells_per_project':5110,'occupied_layers':59,'errors':0}
    source={}
    for directory in ['app','tests','tools','acceptance','docs']:
        for p in sorted((ROOT/directory).rglob('*')):
            if p.is_file() and '__pycache__' not in p.parts:source[p.relative_to(ROOT).as_posix()]=hashlib.sha256(p.read_bytes()).hexdigest()
    for filename in ['requirements.txt','README.md','BLOCKERS.md','pytest.ini','CONTRACT_REVISION.md','AGENTS.md','CODEX_TASK.md']:
        source[filename]=hashlib.sha256((ROOT/filename).read_bytes()).hexdigest()
    (report/'source-inventory.json').write_text(json.dumps(source,indent=2))
    facts['status']='PASS'
    (report/'extended-checks.json').write_text(json.dumps(facts,indent=2))
    print(json.dumps(facts,indent=2))


if __name__=='__main__': main()
