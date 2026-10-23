"""User-requested local accounts/gallery contract, black-box HTTP and Chromium."""
from concurrent.futures import ThreadPoolExecutor
import hashlib
import io
import json
import re
import time
import uuid
import zipfile

import fitz
import httpx
import pytest
from playwright.sync_api import expect


def signup(client):
    username='maker_'+uuid.uuid4().hex[:12]
    r=client.post('/api/auth/signup',json={'username':username,'password':'test-only-password'})
    assert r.status_code==201,r.text
    return username


def verify_physical_edges(pdf,document,manifest):
    """Reconstruct PDF poster sections into cell coordinates, then independently
    compare every unit boundary against source occupancy. No production imports.
    This checks scale, holes, no internal cuts and complete physical perimeters.
    """
    expected={};actual={}
    def edge(a,b): return tuple(sorted((tuple(a),tuple(b))))
    for layer,cells in document['layers'].items():
        occupied=set(map(tuple,cells));edges=set()
        for x,y in occupied:
            for neighbor,a,b in [((x-1,y),(x,y),(x,y+1)),((x+1,y),(x+1,y),(x+1,y+1)),
                                 ((x,y-1),(x,y),(x+1,y)),((x,y+1),(x,y+1),(x+1,y+1))]:
                if neighbor not in occupied: edges.add(edge(a,b))
        expected[layer]=edges;actual[layer]=set()
    side=document['tile_size_um']/25400*72
    groups={}
    for z,cells in sorted(document['layers'].items(),key=lambda item:int(item[0])):
        key=tuple(sorted(map(tuple,cells)))
        groups.setdefault(key,[]).append(int(z))
    templates={t['id']:t for t in manifest['cut_templates']}
    assert manifest['total_cut_templates']==len(groups)==len(templates)
    assert [t['layers'] for t in templates.values()]==list(groups.values())
    assert {pid for t in templates.values() for pid in t['physical_piece_ids']}=={p['id'] for p in manifest['pieces']}
    assert sum(t['copies']*t['pieces_per_copy'] for t in templates.values())==manifest['total_pieces']
    seen=set()
    for page in pdf:
        text=page.get_text()
        if 'CUT SHEET' not in text: continue
        identifier=re.search(r'Template (T\d+)',text).group(1)
        template=templates[identifier];seen.add(identifier)
        levels=template['layers']
        assert template['copies']==len(levels)
        assert re.search(r'Print '+str(len(levels))+r' cop(?:y|ies)\b',text)
        assert template['pieces_per_copy']==sum(p['layer']==levels[0] for p in manifest['pieces'])
        cells=document['layers'][str(levels[0])]
        xs,ys=zip(*cells);bounds=[min(xs),min(ys),max(xs)+1,max(ys)+1]
        assert template['bounds_cells']==bounds
        x0,y0,_,_=bounds
        section=re.search(r'POSTER: column (\d+)/(\d+), row (\d+)/(\d+)',text)
        col,row=(int(section[1])-1,int(section[3])-1) if section else (0,0)
        segments=[]
        for shape in page.get_drawings():
            if not shape['color'] or abs(shape['color'][0]-.12)>.001: continue
            for item in shape['items']:
                if item[0]=='l': segments.append((item[1],item[2]))
                elif item[0]=='re':
                    r=item[1];points=[r.tl,r.tr,r.br,r.bl]
                    segments.extend(zip(points,points[1:]+points[:1]))
                else: raise AssertionError('Unexpected nonrectilinear cut path')
        def point(p):
            x=(p.x-18+col*576)/side+x0;y=(p.y-36+row*720)/side+y0
            assert abs(x-round(x))<1e-5 and abs(y-round(y))<1e-5,(x,y)
            return round(x),round(y)
        for a,b in segments:
            ax,ay=point(a);bx,by=point(b)
            assert ax==bx or ay==by
            length=abs(bx-ax)+abs(by-ay)
            dx=(bx-ax)//length if length else 0;dy=(by-ay)//length if length else 0
            for layer in levels:
                for k in range(length): actual[str(layer)].add(edge((ax+k*dx,ay+k*dy),(ax+(k+1)*dx,ay+(k+1)*dy)))
    assert seen==set(templates)
    assert actual==expected,'PDF physical boundaries differ from source cells'
    return sum(map(len,actual.values()))*side


def test_public_examples_and_login_required(base_url):
    with httpx.Client(base_url=base_url) as client:
        examples=client.get('/api/examples').json()
        assert [e['id'] for e in examples]==['gable-house','wandering-arch','future-shock']
        assert all(e['document']['layers'] for e in examples)
        assert client.get('/api/auth/me').json()=={'user':None}
        assert client.get('/api/projects').status_code==401
        assert client.post('/api/examples/gable-house/copy').status_code==401
        assert client.post('/api/projects',json=examples[0]['document']).status_code==401
        assert client.get('/api/projects/'+'a'*32+'/plans.pdf').status_code==401


def test_signup_login_logout_and_cookie_revocation(base_url):
    with httpx.Client(base_url=base_url) as client:
        name=signup(client)
        original=client.cookies.get('studio_session')
        assert client.get('/api/auth/me').json()['user']['username']==name
        assert client.post('/api/auth/signup',json={'username':name.upper(),'password':'test-only-password'}).status_code==409
        assert client.post('/api/auth/logout').status_code==200
        assert client.get('/api/auth/me').json()['user'] is None
        assert client.get('/api/projects',headers={'Cookie':'studio_session='+original}).status_code==401
        assert client.post('/api/auth/login',json={'username':name,'password':'wrong-password'}).status_code==401
        r=client.post('/api/auth/login',json={'username':name.upper(),'password':'test-only-password'})
        assert r.status_code==200
        assert 'HttpOnly' in r.headers['set-cookie'] and 'SameSite=lax' in r.headers['set-cookie']
        assert client.cookies.get('studio_session')!=original
        assert client.get('/api/projects').json()==[]
        assert client.post('/api/auth/logout',headers={'Origin':'https://foreign.invalid'}).status_code==403


@pytest.mark.parametrize('suffix',['','/manifest.json','/plans.pdf','/bundle.zip'])
def test_private_project_reads(base_url,suffix):
    with httpx.Client(base_url=base_url) as owner,httpx.Client(base_url=base_url) as other:
        signup(owner);signup(other)
        p=owner.post('/api/examples/gable-house/copy').json()
        assert other.get('/api/projects/'+p['id']+suffix).status_code==404
        assert other.get('/api/projects').json()==[]
        assert owner.get('/api/projects/'+p['id']+suffix).status_code==200


def test_private_project_writes_and_independent_example_copies(base_url):
    with httpx.Client(base_url=base_url) as owner,httpx.Client(base_url=base_url) as other:
        signup(owner);signup(other)
        a=owner.post('/api/examples/wandering-arch/copy').json()
        b=other.post('/api/examples/wandering-arch/copy').json()
        assert a['id']!=b['id'] and a['document']==b['document']
        path='/api/projects/'+a['id']
        assert other.put(path,json={'expected_revision':1,'document':a['document']}).status_code==404
        assert other.post(path+'/approve',json={'expected_revision':1}).status_code==404
        assert owner.get(path).json()==a
        assert owner.get('/api/projects/'+b['id']).status_code==404


def test_ten_concurrent_users_edit_approve_and_reopen(base_url,evidence_dir):
    def maker(index):
        timings=[]
        with httpx.Client(base_url=base_url,timeout=60) as client:
            name=signup(client)
            examples=client.get('/api/examples').json()
            d=examples[0]['document']
            d['name']='Concurrent maker '+str(index);d['layers']={'0':[[index,0]]}
            started=time.monotonic()
            p=client.post('/api/projects',json=d).json();path='/api/projects/'+p['id']
            for revision in range(1,6):
                d['layers'][str(revision)]=[[index,revision]]
                tick=time.monotonic()
                r=client.put(path,json={'expected_revision':revision,'document':d})
                assert r.status_code==200,r.text
                timings.append((time.monotonic()-tick)*1000)
            approved=client.post(path+'/approve',json={'expected_revision':6})
            assert approved.status_code==200,approved.text
            assert len(client.get('/api/projects').json())==1
            client.post('/api/auth/logout').raise_for_status()
            client.post('/api/auth/login',json={'username':name,'password':'test-only-password'}).raise_for_status()
            loaded=client.get(path).json()
            assert loaded['document']==d and loaded['approved_revision']==6
            return {'user':index,'revision':6,'updates_ms':timings,'elapsed_seconds':time.monotonic()-started}
    with ThreadPoolExecutor(max_workers=10) as pool:
        results=list(pool.map(maker,range(10)))
    (evidence_dir/'ten-user-concurrency.json').write_text(json.dumps({'users':10,'updates':50,'errors':0,'results':results},indent=2))


def test_gallery_signup_library_login_and_all_example_exports(browser,base_url,evidence_dir):
    context=browser.new_context(viewport={'width':1365,'height':1000},accept_downloads=True)
    page=context.new_page();page.set_default_timeout(20000)
    errors=[];external=[]
    page.on('pageerror',lambda e:errors.append(str(e)))
    page.on('request',lambda r:external.append(r.url) if r.url.startswith('http') and not r.url.startswith(base_url) else None)
    def gallery():
        expect(page.get_by_test_id('example-gallery')).to_have_attribute('aria-busy','false',timeout=20000)
        expect(page.locator('#example-gallery img[data-ready="true"]')).to_have_count(3,timeout=20000)
    page.goto(base_url+'/',wait_until='networkidle');gallery()
    page.screenshot(path=str(evidence_dir/'screenshots/20-home-examples.png'),full_page=True)
    page.locator('#example-gallery .card-action').first.click()
    expect(page).to_have_url(re.compile('/signup'))
    username='gallery_'+uuid.uuid4().hex[:10]
    page.get_by_test_id('auth-username').fill(username)
    page.get_by_test_id('auth-password').fill('gallery-test-password')
    page.screenshot(path=str(evidence_dir/'screenshots/21-signup.png'),full_page=True)
    page.get_by_test_id('auth-submit').click()
    expect(page.get_by_test_id('render-status')).to_have_text('Ready',timeout=20000)
    page.get_by_test_id('open-explorer').click()
    page.get_by_test_id('layer-number').fill('0');page.get_by_test_id('layer-number').press('Enter')
    page.get_by_test_id('cell-0-0').click()
    expect(page.get_by_test_id('save-status')).to_have_text('Saved',timeout=45000)
    page.get_by_test_id('nav-projects').click()
    expect(page.locator('#project-gallery img[data-ready="true"]')).to_have_count(1,timeout=20000)
    page.locator('#project-gallery .preview-link').click()
    expect(page.get_by_test_id('render-status')).to_have_text('Ready',timeout=20000)
    page.get_by_test_id('layer-number').fill('0');page.get_by_test_id('layer-number').press('Enter')
    expect(page.get_by_test_id('cell-0-0')).to_have_attribute('aria-pressed','true')
    # Undo the added cell directly, preserving the curated example for print QA.
    page.get_by_test_id('cell-0-0').click()
    expect(page.get_by_test_id('save-status')).to_have_text('Saved',timeout=45000)
    page.get_by_test_id('logout').click();gallery()
    page.get_by_test_id('nav-projects').click()
    expect(page).to_have_url(re.compile('/login'))
    page.get_by_test_id('auth-username').fill(username)
    page.get_by_test_id('auth-password').fill('incorrect-password')
    page.get_by_test_id('auth-submit').click()
    expect(page.locator('#auth-error')).to_contain_text('Incorrect')
    page.get_by_test_id('auth-password').fill('gallery-test-password');page.get_by_test_id('auth-submit').click()
    expect(page.locator('#project-gallery img[data-ready="true"]')).to_have_count(1,timeout=20000)
    page.locator('#project-gallery .card-action').click()
    facts=[]
    for index,name in enumerate(['gable-house','wandering-arch','future-shock']):
        if index:
            page.get_by_test_id('nav-home').click();gallery()
            page.locator('#example-gallery .card-action').nth(index).click()
        expect(page.get_by_test_id('render-status')).to_have_text('Ready',timeout=20000)
        page.get_by_test_id('open-explorer').click()
        page.get_by_test_id('layers-all').click()
        for angle in ['iso','top','front']:
            page.get_by_test_id('view-'+angle).click()
            expect(page.get_by_test_id('viewer-camera')).to_have_attribute('data-view',angle)
            page.wait_for_timeout(150)
            page.screenshot(path=str(evidence_dir/f'screenshots/{22+index:02}-{name}-{angle}.png'),full_page=True)
        page.get_by_test_id('approve').click()
        expect(page.get_by_test_id('approval-status')).to_contain_text('Approved')
        with page.expect_download(timeout=60000) as download:
            page.get_by_test_id('download-approved-bundle').click()
        destination=evidence_dir/(name+'-bundle.zip');download.value.save_as(destination)
        with zipfile.ZipFile(destination) as bundle:
            d=json.loads(bundle.read('project.json'));m=json.loads(bundle.read('manifest.json'))
            digest=hashlib.sha256(json.dumps(d,sort_keys=True,ensure_ascii=False,separators=(',',':')).encode()).hexdigest()
            assert m['source_sha256']==digest
            pdfbytes=bundle.read('plans.pdf');(evidence_dir/(name+'-plans.pdf')).write_bytes(pdfbytes)
        pdf=fitz.open(stream=pdfbytes,filetype='pdf')
        assert all(p.rect==fitz.Rect(0,0,612,792) for p in pdf)
        cuts=[p for p in pdf if 'CUT SHEET' in p.get_text()]
        # Every unique layer template is printed; quantities reconstruct ALL pieces.
        ids={tid for p in cuts for tid in re.findall(r'Template (T\d+)',p.get_text())}
        assert ids=={t['id'] for t in m['cut_templates']}
        assert len(cuts)==m['total_cut_templates'], 'All curated patterns fit one 8 x 10 sheet'
        perimeter=verify_physical_edges(pdf,d,m)
        assert any(any(i[0]=='re' and abs(i[1].width-72)<.01 and abs(i[1].height-72)<.01 for shape in p.get_drawings() for i in shape['items']) for p in pdf)
        for number in [0,next(i for i,p in enumerate(pdf) if 'CUT SHEET' in p.get_text()),next(i for i,p in enumerate(pdf) if 'ASSEMBLY' in p.get_text())]:
            pdf[number].get_pixmap(matrix=fitz.Matrix(2,2),alpha=False).save(evidence_dir/f'pdf-pages/{name}-{number+1:03}.png')
        facts.append({'example':name,'layers':len(d['layers']),'pieces':m['total_pieces'],'unique_templates':m['total_cut_templates'],'cut_pages':len(cuts),'print_quantities':{t['id']:t['copies'] for t in m['cut_templates']},'pages':len(pdf),'sha256':digest,'media_box_pt':[612,792],
                      'reconstructed_boundary_length_pt':perimeter,'physical_edges_match_occupancy':True,'cell_side_pt':36})
    page.get_by_test_id('nav-projects').click()
    expect(page.locator('#project-gallery img[data-ready="true"]')).to_have_count(3,timeout=20000)
    page.screenshot(path=str(evidence_dir/'screenshots/25-my-projects.png'),full_page=True)
    page.set_viewport_size({'width':390,'height':844});page.get_by_test_id('nav-home').click();gallery()
    assert page.evaluate('document.documentElement.scrollWidth<=innerWidth+2')
    page.screenshot(path=str(evidence_dir/'screenshots/26-home-mobile.png'),full_page=True)
    assert not errors,errors
    assert not external,external
    (evidence_dir/'example-validation.json').write_text(json.dumps(facts,indent=2))
    context.close()


def test_one_hundred_identical_layers_print_once_with_quantity_and_holes(api,create_project,fixture_data,evidence_dir):
    document=fixture_data('empty.json')['document']
    pattern=[[x,y] for y in range(3) for x in range(3) if (x,y)!=(1,1)]+[[3,3]]
    document['layers']={str(z):pattern for z in range(100)}
    # Same shape shifted in XY is a different layer pattern, not silently merged.
    document['layers']['100']=[[x+1,y+1] for x,y in pattern]
    project=create_project(document);path='/api/projects/'+project['id']
    api.post(path+'/approve',json={'expected_revision':1}).raise_for_status()
    with zipfile.ZipFile(io.BytesIO(api.get(path+'/bundle.zip?version=approved').content)) as bundle:
        manifest=json.loads(bundle.read('manifest.json'))
        assert manifest['total_tiles']==909 and manifest['total_pieces']==202
        assert manifest['total_cut_templates']==2
        assert [t['copies'] for t in manifest['cut_templates']]==[100,1]
        assert manifest['cut_templates'][0]['layers']==list(range(100))
        pdfbytes=bundle.read('plans.pdf')
    pdf=fitz.open(stream=pdfbytes,filetype='pdf')
    cuts=[p for p in pdf if 'CUT SHEET' in p.get_text()]
    assert len(cuts)==2, '101 layers must produce two templates, not 101 cut pages'
    assert 'Levels (Z): 0-99' in cuts[0].get_text()
    assert 'Print 100 copies' in cuts[0].get_text() and '2 pieces per copy' in cuts[0].get_text()
    assert 'Levels (Z): 100' in cuts[1].get_text() and 'Print 1 copy' in cuts[1].get_text()
    verify_physical_edges(pdf,document,manifest)
    (evidence_dir/'100-repeated-layers.pdf').write_bytes(pdfbytes)
    for i,p in enumerate(cuts):
        p.get_pixmap(matrix=fitz.Matrix(2,2),alpha=False).save(evidence_dir/f'pdf-pages/100-repeated-cut-{i+1}.png')
