import io
import json
import zipfile
import re

import fitz


def _rectangles(page):
    for drawing in page.get_drawings():
        for item in drawing['items']:
            if item[0]=='re':
                yield item[1]

def _is_square(rect,side,tol=.10):
    return abs(rect.width-side)<tol and abs(rect.height-side)<tol

def _pdf(response):
    assert response.status_code==200,(response.status_code,response.text[:500])
    assert 'application/pdf' in response.headers.get('content-type','')
    doc=fitz.open(stream=response.content,filetype='pdf')
    assert len(doc)>0
    return doc


def _cut_drawings(page):
    """Solid green fabrication boundaries; gray registration guides are not cuts."""
    return [d for d in page.get_drawings() if d['color'] and
            all(abs(a-b)<.001 for a,b in zip(d['color'],(.12,.28,.23)))]


def _segments(drawing):
    result=[]
    for item in drawing['items']:
        if item[0]=='l': result.append((tuple(item[1]),tuple(item[2])))
        elif item[0]=='re':
            r=item[1]
            pts=[(r.x0,r.y0),(r.x1,r.y0),(r.x1,r.y1),(r.x0,r.y1)]
            result.extend(zip(pts,pts[1:]+pts[:1]))
        else: raise AssertionError(('Unexpected cut primitive',item))
    return result

def test_real_pdf_exact_connected_outlines_and_holes(api,create_project,fixture_data,evidence_dir):
    sample=fixture_data('floating.json')
    p=create_project(sample['document'])
    response=api.get(f"/api/projects/{p['id']}/plans.pdf")
    (evidence_dir/'plans.pdf').write_bytes(response.content)
    pdf=_pdf(response)
    cut_pages=[]
    assembly_pages=[]
    for page in pdf:
        assert abs(page.rect.width-612)<.1 and abs(page.rect.height-792)<.1
        text=page.get_text().upper()
        if any(line=='CUT SHEET' or line.startswith('CUT SHEET |') for line in text.splitlines()): cut_pages.append(page)
        if 'ASSEMBLY' in text: assembly_pages.append(page)
    assert cut_pages and assembly_pages, 'Must contain cut and assembly instructions'
    assert any('100%' in page.get_text() for page in cut_pages)
    assert len(cut_pages)==4, '8 builder cells form 4 continuous pieces on separate layers'
    cuts=[d for page in cut_pages for d in _cut_drawings(page)]
    assert len(cuts)==4
    expected_vertices=[(18,36),(126,36),(126,72),(54,72),(54,108),(18,108)]
    expected_edges={tuple(sorted(edge)) for edge in zip(expected_vertices,expected_vertices[1:]+expected_vertices[:1])}
    assert {tuple(sorted(edge)) for edge in _segments(cuts[0])}==expected_edges, 'L-shaped piece must have six exterior edges and zero internal cuts'
    assert [(round(d['rect'].width,2),round(d['rect'].height,2)) for d in cuts]==[(108,72),(36,36),(72,36),(36,36)]
    assert any(_is_square(r,72) for page in pdf for r in _rectangles(page)), 'Missing 1-inch calibration'
    for page in cut_pages:
        for d in _cut_drawings(page):
            for a,b in _segments(d):
                assert all(18<=x<=594 and 36<=y<=756 for x,y in (a,b))
    text='\n'.join(page.get_text() for page in pdf)
    for idx in ('0','5','20','100'):
        assert idx in text,('missing layer',idx)
    for i,page in enumerate(pdf[:min(3,len(pdf))]):
        pix=page.get_pixmap(matrix=fitz.Matrix(2,2),alpha=False)
        pix.save(evidence_dir/'pdf-pages'/f'plans-page-{i+1:02}.png')
    # A closed ring is one piece with a real hole. Corner-only contact is a
    # separate piece, even though it touches the first shape at a point.
    d=fixture_data('empty.json')['document']
    d['layers']={'0':[[x,y] for y in range(3) for x in range(3) if (x,y)!=(1,1)]+[[3,3]],'1':[[0,0]]}
    ring=create_project(d)
    m=api.get(f"/api/projects/{ring['id']}/manifest.json").json()
    assert m['total_tiles']==10 and m['total_pieces']==3 and m['by_layer_pieces']=={'0':2,'1':1}
    pdf=_pdf(api.get(f"/api/projects/{ring['id']}/plans.pdf"))
    first=_cut_drawings(next(page for page in pdf if 'CUT SHEET' in page.get_text()))
    assert len(first)==2 and len(_segments(first[0]))==8 and len(_segments(first[1]))==4, 'Ring must retain exterior AND interior hole outlines'
    expected=[]
    for x,y,size in [(18,36,108),(54,72,36)]:
        corners=[(x,y),(x+size,y),(x+size,y+size),(x,y+size)]
        expected.extend(zip(corners,corners[1:]+corners[:1]))
    assert {tuple(sorted(e)) for e in _segments(first[0])}=={tuple(sorted(e)) for e in expected}, 'Hole must be exactly one cell wide, independent of PDF primitive choice'


def test_approved_pdf_frozen_after_new_draft(api,fixture_data,create_project):
    p=create_project(fixture_data('repeat.json')['document'])
    path=f"/api/projects/{p['id']}"
    assert api.get(path+'/plans.pdf?version=approved').status_code==409
    assert api.post(path+'/approve',json={'expected_revision':1}).status_code==200
    original=api.get(path+'/plans.pdf?version=approved').content
    changed=json.loads(json.dumps(p['document']))
    changed['layers']['3'].append([5,5])
    assert api.put(path,json={'expected_revision':1,'document':changed}).status_code==200
    approved_again=api.get(path+'/plans.pdf?version=approved').content
    assert approved_again==original,'Frozen approval must export deterministically'
    current=api.get(path+'/plans.pdf?version=draft').content
    assert current!=original
    assert len(_pdf(api.get(path+'/plans.pdf?version=draft')))>0


def test_approved_zip_is_self_consistent(api,fixture_data,create_project,evidence_dir):
    p=create_project(fixture_data('floating.json')['document'])
    path=f"/api/projects/{p['id']}"
    assert api.get(path+'/bundle.zip?version=approved').status_code==409
    approval=api.post(path+'/approve',json={'expected_revision':1}).json()
    r=api.get(path+'/bundle.zip?version=approved')
    assert r.status_code==200,r.text[:300]
    assert 'application/zip' in r.headers.get('content-type','')
    (evidence_dir/'approved-bundle.zip').write_bytes(r.content)
    with zipfile.ZipFile(io.BytesIO(r.content)) as z:
        assert set(z.namelist())=={'project.json','manifest.json','plans.pdf','README.txt'}
        project=json.loads(z.read('project.json'))
        manifest=json.loads(z.read('manifest.json'))
        assert project==p['document']
        assert manifest['total_tiles']==8
        assert manifest['total_pieces']==4 and manifest['fabrication']=='connected-layer-pieces-v1'
        assert manifest['source_revision']==1
        assert manifest['source_sha256']==approval['approved_sha256']
        assert z.read('plans.pdf')[:5]==b'%PDF-'
        assert '100%' in z.read('README.txt').decode('utf-8')


def test_dense_single_piece_poster_is_exact_and_not_subdivided(api,fixture_data,create_project):
    d=fixture_data('empty.json')['document']
    d['layers']={'0':[[x,y] for y in range(24) for x in range(24)]}
    p=create_project(d)
    pdf=_pdf(api.get(f"/api/projects/{p['id']}/plans.pdf"))
    cut_pages=[pg for pg in pdf if 'CUT SHEET' in pg.get_text()]
    assert len(cut_pages)==4, 'One 12-inch square uses four joined paper sections, not 576 cardboard cuts'
    segments=[]
    for pg in cut_pages:
        match=re.search(r'column (\d+)/2, row (\d+)/2',pg.get_text())
        assert match
        col,row=(int(v)-1 for v in match.groups())
        for drawing in _cut_drawings(pg):
            for a,b in _segments(drawing):
                assert all(18<=x<=594 and 36<=y<=756 for x,y in (a,b))
                a=(a[0]-18+col*576,a[1]-36+row*720)
                b=(b[0]-18+col*576,b[1]-36+row*720)
                assert a[0]==b[0] and a[0] in (0,864) or a[1]==b[1] and a[1] in (0,864), 'Internal grid or paper join incorrectly marked as a cut'
                segments.append((a,b))
    assert sum(abs(a[0]-b[0])+abs(a[1]-b[1]) for a,b in segments)==3456, 'Exact 48-inch perimeter required'
    for axis,value in [(0,0),(0,864),(1,0),(1,864)]:
        intervals=sorted((min(a[1-axis],b[1-axis]),max(a[1-axis],b[1-axis])) for a,b in segments if a[axis]==b[axis]==value)
        assert intervals[0][0]==0 and intervals[-1][1]==864
        assert all(a[1]==b[0] for a,b in zip(intervals,intervals[1:])), 'Poster boundary is missing or duplicated'


def test_eight_by_ten_prints_as_one_full_size_cut_sheet(api,fixture_data,create_project,evidence_dir):
    doc=fixture_data('empty.json')['document']
    doc.update(width_cells=16,depth_cells=20,layers={'0':[[x,y] for y in range(20) for x in range(16)]})
    project=create_project(doc)
    response=api.get('/api/projects/'+project['id']+'/plans.pdf')
    pdf=_pdf(response)
    cuts=[page for page in pdf if 'CUT SHEET' in page.get_text()]
    assert len(cuts)==1 and 'POSTER' not in cuts[0].get_text()
    drawing=_cut_drawings(cuts[0])
    assert len(drawing)==1
    assert drawing[0]['rect']==fitz.Rect(18,36,594,756)
    assert drawing[0]['rect'].width==8*72 and drawing[0]['rect'].height==10*72
    assert 'PRINT CHECK' in pdf[0].get_text()
    assert any(_is_square(rect,72) for rect in _rectangles(pdf[0]))
    (evidence_dir/'8x10-plans.pdf').write_bytes(response.content)
    cuts[0].get_pixmap(matrix=fitz.Matrix(2,2),alpha=False).save(evidence_dir/'pdf-pages/8x10-cut-sheet.png')
