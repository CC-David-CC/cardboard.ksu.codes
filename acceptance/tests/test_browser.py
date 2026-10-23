"""Human-facing black-box Chromium tests on the same UI people use."""
from urllib.parse import urlparse

import httpx
from PIL import Image, ImageChops
from playwright.sync_api import expect


def _open_model(page,base_url,project_id):
    page.goto(f'{base_url}/projects/{project_id}',wait_until='networkidle')
    expect(page.get_by_test_id('render-status')).to_contain_text('Ready',timeout=20000)
    expect(page.get_by_test_id('grid-editor')).to_be_visible()
    page.get_by_test_id('open-explorer').click()
    expect(page.get_by_test_id('viewer-canvas')).to_be_visible()


def _angle(page,name,screenshot_file):
    button=page.get_by_test_id(f'view-{name}')
    before=page.get_by_test_id('viewer-canvas').get_attribute('data-render-version')
    button.click()
    expect(page.get_by_test_id('viewer-camera')).to_have_attribute('data-view',name)
    page.wait_for_function('''prev => {
       const e=document.querySelector('[data-testid="viewer-canvas"]');
       return e && e.dataset.renderVersion && e.dataset.renderVersion!==prev;
    }''',arg=before,timeout=12000)
    page.get_by_test_id('viewer-canvas').screenshot(path=str(screenshot_file),animations='disabled')


def test_landing_create_real_project(page,base_url,evidence_dir):
    page.goto(base_url+'/new',wait_until='networkidle')
    expect(page.get_by_test_id('new-project-name')).to_be_visible()
    expect(page.get_by_test_id('new-project-width')).to_have_value('16')
    expect(page.get_by_test_id('new-project-depth')).to_have_value('20')
    page.screenshot(path=str(evidence_dir/'screenshots'/'01-landing.png'),full_page=True)
    page.get_by_test_id('new-project-name').fill('Hand-built tiny house')
    page.get_by_test_id('new-project-tile-size').select_option('12700')
    page.get_by_test_id('new-project-thickness').fill('3')
    page.get_by_test_id('new-project-width').fill('24')
    page.get_by_test_id('new-project-depth').fill('24')
    page.get_by_test_id('create-project').click()
    expect(page).to_have_url(__import__('re').compile(r'/projects/[0-9a-f]{32}'))
    expect(page.get_by_test_id('project-title')).to_contain_text('Hand-built tiny house')
    expect(page.get_by_test_id('render-status')).to_contain_text('Ready',timeout=20000)
    expect(page.get_by_test_id('mode-fly')).to_have_attribute('aria-pressed','true')
    expect(page.get_by_test_id('layers-through')).to_have_attribute('aria-pressed','true')
    expect(page.get_by_test_id('cycle-views')).to_have_count(0)
    expect(page.get_by_test_id('save')).to_have_count(0)
    expect(page.locator('.builder').get_by_test_id('undo')).to_be_visible()
    expect(page.locator('.builder').get_by_test_id('redo')).to_be_visible()


def test_actual_grid_click_drag_undo_redo_save_reload(page,base_url,api,fixture_data,create_project):
    p=create_project(fixture_data('empty.json')['document'])
    _open_model(page,base_url,p['id'])
    paint=page.get_by_test_id('tool-paint')
    erase=page.get_by_test_id('tool-erase')
    paint.click()
    cell=page.get_by_test_id('cell-2-3')
    cell.click()
    expect(cell).to_have_attribute('aria-pressed','true')
    cell.click()
    expect(cell).to_have_attribute('aria-pressed','false')
    cell.click()
    expect(cell).to_have_attribute('aria-pressed','true')
    erase.click()
    cell.click()
    expect(cell).to_have_attribute('aria-pressed','false')
    page.get_by_test_id('undo').click()
    expect(cell).to_have_attribute('aria-pressed','true')
    page.get_by_test_id('redo').click()
    expect(cell).to_have_attribute('aria-pressed','false')
    paint.click()
    for x in (2,3,4):page.get_by_test_id(f'cell-{x}-3').click()
    # Pointer-driven drag is a first-class human editing behavior, not a batch API shortcut.
    a=page.get_by_test_id('cell-2-4').bounding_box()
    b=page.get_by_test_id('cell-4-4').bounding_box()
    assert a and b
    page.mouse.move(a['x']+a['width']/2,a['y']+a['height']/2)
    page.mouse.down()
    page.mouse.move(b['x']+b['width']/2,b['y']+b['height']/2,steps=20)
    page.mouse.up()
    for x in (2,3,4):
        expect(page.get_by_test_id(f'cell-{x}-4')).to_have_attribute('aria-pressed','true')
    page.get_by_test_id('layer-number').fill('7')
    page.get_by_test_id('layer-number').press('Enter')
    page.get_by_test_id('cell-10-10').click()
    expect(page.get_by_test_id('save-status')).to_contain_text('Saved',timeout=45000)
    page.reload(wait_until='networkidle')
    expect(page.get_by_test_id('render-status')).to_contain_text('Ready',timeout=20000)
    page.get_by_test_id('layer-number').fill('7')
    page.get_by_test_id('layer-number').press('Enter')
    expect(page.get_by_test_id('cell-10-10')).to_have_attribute('aria-pressed','true')
    manifest=api.get(f"/api/projects/{p['id']}/manifest.json").json()
    assert manifest['total_tiles']==7 and manifest['by_layer']=={'0':6,'7':1}


def test_viewer_real_angles_and_evidence(page,base_url,fixture_data,create_project,evidence_dir):
    p=create_project(fixture_data('asymmetric.json')['document'])
    _open_model(page,base_url,p['id'])
    page.get_by_test_id('layer-number').fill('0')
    page.get_by_test_id('layer-number').press('Enter')
    page.get_by_test_id('layers-all').click()
    page.get_by_test_id('mode-orbit').click()
    shots=evidence_dir/'screenshots'
    page.screenshot(path=str(shots/'02-edit-layer.png'),full_page=True)
    for view,filename in (
        ('iso','03-isometric.png'),('top','04-top.png'),
        ('front','05-front.png'),('right','06-side.png')):
        _angle(page,view,shots/filename)
    page.get_by_test_id('layers-exploded').click()
    expect(page.get_by_test_id('render-status')).to_contain_text('Ready')
    page.screenshot(path=str(shots/'07-exploded.png'),full_page=True)
    # The rendered canvas must differ geometrically, not just toolbar state.
    im_top=Image.open(shots/'04-top.png').convert('RGB')
    im_front=Image.open(shots/'05-front.png').convert('RGB')
    assert im_top.size==im_front.size
    diff=ImageChops.difference(im_top,im_front)
    assert diff.getbbox() is not None,'Top and front cannot be identical screenshots'
    count=sum(1 for r,g,b in diff.getdata() if max(r,g,b)>12)
    assert count>600,('camera switch did not change real geometry sufficiently',count)


def test_fly_controls_and_all_presets(page,base_url,fixture_data,create_project):
    p=create_project(fixture_data('asymmetric.json')['document'])
    _open_model(page,base_url,p['id'])
    for name in ('back','left','bottom','right'):
        page.get_by_test_id(f'view-{name}').click()
        expect(page.get_by_test_id('viewer-camera')).to_have_attribute('data-view',name)
    page.get_by_test_id('mode-fly').click()
    expect(page.get_by_test_id('mode-fly')).to_have_attribute('aria-pressed','true')
    canvas=page.get_by_test_id('viewer-canvas')
    canvas.click()
    before=Image.open(__import__('io').BytesIO(canvas.screenshot())).convert('RGB')
    page.keyboard.down('w')
    page.wait_for_timeout(500)
    page.keyboard.up('w')
    after=Image.open(__import__('io').BytesIO(canvas.screenshot())).convert('RGB')
    diff=ImageChops.difference(before,after)
    assert diff.getbbox() is not None,'Fly mode did not actually move camera'
    page.get_by_test_id('mode-orbit').click()
    expect(page.get_by_test_id('mode-orbit')).to_have_attribute('aria-pressed','true')


def test_approved_is_visible_and_persisted(page,base_url,api,fixture_data,create_project,evidence_dir):
    p=create_project(fixture_data('repeat.json')['document'])
    _open_model(page,base_url,p['id'])
    page.get_by_test_id('approve').click()
    expect(page.get_by_test_id('approval-status')).to_contain_text('Approved',timeout=12000)
    expect(page.get_by_test_id('download-approved-pdf')).to_be_visible()
    page.screenshot(path=str(evidence_dir/'screenshots'/'08-approved.png'),full_page=True)
    page.get_by_test_id('tool-paint').click()
    page.get_by_test_id('cell-6-6').click()
    expect(page.get_by_test_id('approval-status')).to_contain_text('Draft')
    assert api.get('/api/projects/'+p['id']).json()['approved_revision']==1


def test_no_runtime_external_requests_or_js_errors(page,base_url,fixture_data,create_project):
    p=create_project(fixture_data('floating.json')['document'])
    external=[]
    errors=[]
    page.on('request',lambda r: external.append(r.url) if (
        urlparse(r.url).scheme in ('http','https') and
        urlparse(r.url).hostname not in ('127.0.0.1','localhost')
    ) else None)
    page.on('pageerror',lambda error: errors.append(str(error)))
    _open_model(page,base_url,p['id'])
    page.get_by_test_id('view-iso').click()
    page.get_by_test_id('view-front').click()
    assert not external,external
    assert not errors,errors


def test_deep_link_is_real_view_and_layer(page,base_url,fixture_data,create_project):
    p=create_project(fixture_data('floating.json')['document'])
    page.goto(f"{base_url}/projects/{p['id']}?view=top&layer=100&mode=single&cycle=off",wait_until='networkidle')
    expect(page.get_by_test_id('render-status')).to_contain_text('Ready',timeout=20000)
    expect(page.get_by_test_id('viewer-camera')).to_have_attribute('data-view','top')
    expect(page.get_by_test_id('layer-number')).to_have_value('100')
    expect(page.get_by_test_id('cell-1-1')).to_have_attribute('aria-pressed','true')
    expect(page.get_by_test_id('layers-single')).to_have_attribute('aria-pressed','true')


def test_layer_copy_and_keyboard_accessibility(page,base_url,fixture_data,create_project,evidence_dir):
    p=create_project(fixture_data('empty.json')['document'])
    _open_model(page,base_url,p['id'])
    page.get_by_test_id('tool-paint').click()
    cell=page.get_by_test_id('cell-1-2')
    cell.focus()
    page.keyboard.press('Enter')
    expect(cell).to_have_attribute('aria-pressed','true')
    page.get_by_test_id('layer-duplicate').click()
    expect(page.get_by_test_id('layer-number')).to_have_value('1')
    expect(page.get_by_test_id('cell-1-2')).to_have_attribute('aria-pressed','true')
    expect(page.get_by_test_id('layers-through')).to_have_attribute('aria-pressed','true')
    expect(page.get_by_test_id('viewer-canvas')).to_have_attribute('data-piece-count','2')
    page.screenshot(path=str(evidence_dir/'screenshots/17-stacked-layers.png'),full_page=True)
    expect(page.get_by_test_id('save-status')).to_contain_text('Saved',timeout=45000)
    page.reload(wait_until='networkidle')
    page.get_by_test_id('layer-number').fill('1')
    page.get_by_test_id('layer-number').press('Enter')
    expect(page.get_by_test_id('cell-1-2')).to_have_attribute('aria-pressed','true')


def test_responsive_small_desktop(page,base_url,fixture_data,create_project):
    p=create_project(fixture_data('floating.json')['document'])
    page.set_viewport_size({'width':900,'height':800})
    _open_model(page,base_url,p['id'])
    expect(page.get_by_test_id('tool-paint')).to_be_visible()
    expect(page.get_by_test_id('viewer-canvas')).to_be_visible()
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth+2'), 'Page overflows viewport horizontally'
    page.get_by_test_id('view-iso').click()
    expect(page.get_by_test_id('render-status')).to_contain_text('Ready')


def test_tiled_views_fullscreen_and_rotation(page,base_url,api,fixture_data,create_project,evidence_dir):
    p=create_project(fixture_data('asymmetric.json')['document'])
    page.goto(f"{base_url}/projects/{p['id']}",wait_until='networkidle')
    expect(page.get_by_test_id('render-status')).to_have_text('Ready')
    expect(page.get_by_test_id('explorer')).to_be_hidden()
    expect(page.get_by_test_id('cycle-views')).to_have_count(0)
    expect(page.get_by_test_id('tiled-viewer')).to_have_attribute('data-views','iso front right')
    expect(page.get_by_test_id('tiled-canvas')).to_have_attribute('data-piece-count','6')
    for name in ['iso','front','right']: expect(page.get_by_test_id('tile-'+name)).to_be_visible()
    before=api.get('/api/projects/'+p['id']).json()
    page.screenshot(path=str(evidence_dir/'screenshots/16-tiled-views.png'),full_page=True)
    assert page.get_by_test_id('tiled-canvas').evaluate("c=>!!c.getContext('webgl2')")
    image=Image.open(__import__('io').BytesIO(page.get_by_test_id('tiled-canvas').screenshot())).convert('RGB')
    # Check all three viewports contain actual cardboard pixels, not labels.
    for rectangle in [(0,0,image.width,int(image.height*.58)),(0,int(image.height*.58),image.width//2,image.height),(image.width//2,int(image.height*.58),image.width,image.height)]:
        assert sum(max(abs(r-232),abs(g-235),abs(b-226))>30 for r,g,b in image.crop(rectangle).getdata())>100
    page.screenshot(path=str(evidence_dir/'screenshots/16-tiled-views.png'),full_page=True)
    page.get_by_test_id('tile-right').click()
    expect(page.get_by_test_id('viewer-camera')).to_have_attribute('data-view','right')
    expect(page.get_by_test_id('mode-fly')).to_have_attribute('aria-pressed','true')
    expect(page.get_by_test_id('layers-through')).to_have_attribute('aria-pressed','true')
    canvas=page.get_by_test_id('viewer-canvas');canvas.focus()
    def pixels(): return Image.open(__import__('io').BytesIO(canvas.screenshot())).convert('RGB')
    for key in ['z','c']:
        first=pixels();page.keyboard.down(key);page.wait_for_timeout(400);page.keyboard.up(key)
        assert ImageChops.difference(first,pixels()).getbbox(),key+' did not rotate the camera'
    page.get_by_test_id('fullscreen').click()
    page.wait_for_function("() => document.fullscreenElement?.id==='explorer'")
    expect(canvas).to_be_visible()
    box=canvas.bounding_box();assert box['width']>1200 and box['height']>500
    page.screenshot(path=str(evidence_dir/'screenshots/27-fullscreen-explorer.png'))
    page.get_by_test_id('fullscreen').click()
    page.wait_for_function('() => !document.fullscreenElement')
    page.get_by_test_id('close-explorer').click()
    expect(page.get_by_test_id('explorer')).to_be_hidden()
    page.reload(wait_until='networkidle')
    expect(page.get_by_test_id('explorer')).to_be_hidden()
    assert api.get('/api/projects/'+p['id']).json()==before
    (evidence_dir/'viewer-validation.json').write_text(__import__('json').dumps({'simultaneous_views':['iso','front','right'],'cycle_controls':False,'z_c_rotation':True,'actual_fullscreen':True,'geometry_unchanged':True},indent=2))
