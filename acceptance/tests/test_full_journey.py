"""Actual one-project human lifecycle, including real browser downloads and PDFs."""
import io
import json
import zipfile

import fitz
from playwright.sync_api import expect


def test_full_human_browser_design_approve_download_modify(page,base_url,api,evidence_dir):
    page.goto(base_url+'/new',wait_until='networkidle')
    page.get_by_test_id('new-project-name').fill('End-to-end floating build')
    page.get_by_test_id('new-project-tile-size').select_option('12700')
    page.get_by_test_id('new-project-thickness').fill('3')
    expect(page.get_by_test_id('new-project-width')).to_have_value('16')
    expect(page.get_by_test_id('new-project-depth')).to_have_value('20')
    page.get_by_test_id('create-project').click()
    expect(page.get_by_test_id('render-status')).to_contain_text('Ready',timeout=20000)
    page.get_by_test_id('tool-paint').click()
    page.get_by_test_id('cell-2-2').click()
    page.get_by_test_id('cell-3-2').click()
    page.get_by_test_id('layer-number').fill('100')
    page.get_by_test_id('layer-number').press('Enter')
    page.get_by_test_id('cell-1-1').click()
    expect(page.get_by_test_id('save-status')).to_contain_text('Saved',timeout=45000)
    page.screenshot(path=str(evidence_dir/'screenshots/18-letter-paper.png'),full_page=True)
    page.get_by_test_id('approve').click()
    expect(page.get_by_test_id('approval-status')).to_contain_text('Approved')
    with page.expect_download(timeout=20000) as evt:
        page.get_by_test_id('download-approved-pdf').click()
    downloaded=evt.value
    pdfbytes=downloaded.path().read_bytes()
    pdf=fitz.open(stream=pdfbytes,filetype='pdf')
    assert any('CUT SHEET' in p.get_text() for p in pdf)
    cut_rects=[part[1] for p in pdf if 'CUT SHEET' in p.get_text() for shape in p.get_drawings()
               if shape['color'] and abs(shape['color'][0]-.12)<.001
               for part in shape['items'] if part[0]=='re']
    assert sorted((round(r.width),round(r.height)) for r in cut_rects)==[(36,36),(72,36)], 'Adjacent builder squares must be one continuous rectangular cut'
    with page.expect_download(timeout=20000) as evt:
        page.get_by_test_id('download-approved-bundle').click()
    with zipfile.ZipFile(evt.value.path()) as bundle:
        manifest=json.loads(bundle.read('manifest.json'))
        assert manifest['total_tiles']==3 and manifest['bounding_height_um']==303000
        assert manifest['total_pieces']==2
        assert manifest['footprint_width_um']==203200 and manifest['footprint_depth_um']==254000
        project=json.loads(bundle.read('project.json'))
        assert project['layers']['100']==[[1,1]]
    page.get_by_test_id('layer-number').fill('100')
    page.get_by_test_id('layer-number').press('Enter')
    page.get_by_test_id('cell-2-1').click()
    expect(page.get_by_test_id('save-status')).to_contain_text('Saved',timeout=45000)
    expect(page.get_by_test_id('approval-status')).to_contain_text('Draft')
    # The approved source is immutable; subsequent drafts do not change that PDF or manifest.
    project_id=page.url.split('/projects/')[1].split('?')[0]
    base=f'/api/projects/{project_id}'
    a=api.get(base+'/manifest.json?version=approved').json()
    d=api.get(base+'/manifest.json?version=draft').json()
    assert a['total_tiles']==3 and d['total_tiles']==4
    assert a['source_revision']<d['source_revision']
    page.reload(wait_until='networkidle')
    expect(page.get_by_test_id('render-status')).to_contain_text('Ready',timeout=20000)
    page.get_by_test_id('layer-number').fill('100')
    page.get_by_test_id('layer-number').press('Enter')
    expect(page.get_by_test_id('cell-2-1')).to_have_attribute('aria-pressed','true')
