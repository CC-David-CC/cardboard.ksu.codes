from concurrent.futures import ThreadPoolExecutor

import fitz
from fastapi import HTTPException
import pytest

from app.model import digest, manifest, normalize
from app.plans import plans
from app.store import Store
from app.pieces import components, contours, area2, pieces


def document():
    return {'name': ' Core study ', 'tile_size_um': 12700, 'thickness_um': 3000,
            'width_cells': 24, 'depth_cells': 24, 'layers': {'100': [[1, 1]], '0': [[4, 2], [2, 1]]}}


def test_normalization_idempotent_and_sparse():
    d = normalize(document())
    assert d['name'] == 'Core study'
    assert list(d['layers']) == ['0', '100']
    assert d['layers']['0'] == [[2, 1], [4, 2]]
    assert normalize(d) == d
    assert manifest(d, 1)['bounding_height_um'] == 303000
    assert '99' not in d['layers']
    assert digest(d) == digest(normalize(d))


@pytest.mark.parametrize('change', [
    {'thickness_um': True}, {'tile_size_um': 1}, {'width_cells': 25},
    {'layers': {'-1': [[0, 0]]}}, {'layers': {'01': [[0, 0]]}},
    {'layers': {'0': [[False, 1]]}}, {'layers': {'0': [[0, 0], [0, 0]]}},
    {'layers': {'101': [[0, 0]]}}, {'layers': {'0': [[-1, 0]]}},
])
def test_invalid_documents(change):
    with pytest.raises(ValueError): normalize(document() | change)


def test_empty_layers_normalize_away_and_empty_height():
    d = normalize(document() | {'layers': {'0': [], '100': []}})
    assert d['layers'] == {} and manifest(d, 1)['bounding_height_um'] == 0


def test_extreme_layer_boundary():
    d = normalize(document() | {'thickness_um': 1, 'layers': {'304799': [[1, 1]]}})
    assert manifest(d, 1)['bounding_height_um'] == 304800


def test_cross_store_conflict_and_reload(tmp_path):
    first, second = Store(tmp_path), Store(tmp_path)
    p = first.create(document())
    def update(s):
        try:
            return s.update(p['id'], 1, document())['revision']
        except HTTPException as e:
            return e.status_code
    with ThreadPoolExecutor(max_workers=2) as ex:
        assert sorted(ex.map(update, [first, second])) == [2, 409]
    assert Store(tmp_path).read(p['id'])['revision'] == 2
    assert not list(tmp_path.glob('*.tmp'))


def test_approval_archive_and_failed_transaction(tmp_path):
    s = Store(tmp_path); p = s.create(document())
    a = s.update(p['id'], 1, approve=True)
    frozen = s.selected(p['id'], 'approved')
    with pytest.raises(ValueError): s.update(p['id'], 1, {'wrong': 1})
    assert s.envelope(s.read(p['id'])) == a
    d = normalize(document()); d['layers']['0'].append([8, 8])
    s.update(p['id'], 1, d)
    assert s.selected(p['id'], 'approved') == frozen
    s.update(p['id'], 2, approve=True)
    assert s.read(p['id'])['snapshots']['1'] == frozen[0]


@pytest.mark.parametrize('tile', [6350, 12700, 25400])
def test_pdf_cut_inventory_and_calibration(tile):
    d = normalize(document() | {'tile_size_um': tile, 'width_cells': 12, 'depth_cells': 12})
    pdfbytes = plans(d, 9)
    assert pdfbytes == plans(d, 9)
    pdf = fitz.open(stream=pdfbytes, filetype='pdf')
    cuts = [p for p in pdf if 'CUT SHEET' in p.get_text()]
    side = tile/25400*72
    rects = [i[1] for p in pdf for shape in p.get_drawings() for i in shape['items'] if i[0] == 're']
    cut_rects = [i[1] for p in pdf for shape in p.get_drawings() if shape['color'] and abs(shape['color'][0]-.12)<.001 for i in shape['items'] if i[0]=='re']
    assert sum(abs(r.width-side)<.1 and abs(r.height-side)<.1 for r in cut_rects) == 3
    assert len(cuts)==2
    assert any(abs(r.width-72)<.1 and abs(r.height-72)<.1 for r in rects)
    assert all(r.x0 >= 18 and r.x1 <= 594 and r.y0 >= 36 and r.y1 <= 756 for r in rects)


def test_pdf_grouping_lists_all_indices():
    d = normalize(document() | {'layers': {'0': [[1, 1]], '2': [[1, 1]], '100': [[1, 1]]}})
    pdf = fitz.open(stream=plans(d, 1), filetype='pdf')
    text = '\n'.join(p.get_text() for p in pdf)
    assert '0, 2, 100' in text and 'repeat quantity 3' in text and 'AIR GAP' in text


def test_empty_oversized_design_has_no_poster_or_phantom_tile():
    d = normalize(document() | {'tile_size_um': 304800, 'width_cells': 1, 'depth_cells': 1, 'layers': {}})
    pdf = fitz.open(stream=plans(d, 1), filetype='pdf')
    assert len(pdf) == 3
    text = '\n'.join(p.get_text() for p in pdf)
    assert 'EMPTY' in text and 'Poster template' not in text
    rects = [i[1] for shape in pdf[0].get_drawings() for i in shape['items'] if i[0] == 're']
    assert len(rects) == 1 and rects[0].width == 72


def test_all_3x3_occupancies_contours_exact_area_and_perimeter():
    points=[(x,y) for y in range(3) for x in range(3)]
    for mask in range(1,512):
        cells={p for i,p in enumerate(points) if mask>>i&1}
        groups=components(cells)
        assert sum(map(len,groups))==len(cells)
        for group in groups:
            rings=contours(group)
            assert sum(area2(r) for r in rings)==2*len(group)
            perimeter=sum(abs(a[0]-b[0])+abs(a[1]-b[1]) for r in rings for a,b in zip(r,r[1:]+r[:1]))
            expected=sum((x+dx,y+dy) not in cells for x,y in group for dx,dy in [(1,0),(-1,0),(0,1),(0,-1)])
            assert perimeter==expected
            for x,y in points:
                px,py=x+.5,y+.5
                crossings=sum((a[1]>py)!=(b[1]>py) and px<a[0]+(py-a[1])*(b[0]-a[0])/(b[1]-a[1])
                              for ring in rings for a,b in zip(ring,ring[1:]+ring[:1]))
                assert bool(crossings%2)==((x,y) in group)


def test_holes_diagonal_contact_and_layers_remain_separate():
    d=normalize(document() | {'layers':{'0':[[x,y] for y in range(3) for x in range(3) if (x,y)!=(1,1)]+[[3,3]],'100':[[0,0]]}})
    m=manifest(d,1)
    assert m['total_tiles']==10 and m['total_pieces']==3
    assert m['by_layer_pieces']=={'0':2,'100':1}
    assert m['pieces'][0]['hole_count']==1 and m['pieces'][0]['cell_count']==8
    assert [p['id'] for p in m['pieces']]==['L0-P1','L0-P2','L100-P1']


def test_connected_rectangle_removes_all_interior_cut_edges():
    d=normalize(document() | {'layers':{'0':[[x,y] for y in range(2) for x in range(4)]}})
    p=pieces(d)
    assert len(p)==1 and p[0]['contours']==[[[0,0],[4,0],[4,2],[0,2]]]
    assert plans(d,1)==plans(d,1)


def test_template_groups_are_exact_xy_and_account_for_every_physical_piece():
    from app.pieces import layer_templates
    from app.plans import level_ranges
    ring=[[x,y] for y in range(3) for x in range(3) if (x,y)!=(1,1)]+[[4,4]]
    d=normalize(document() | {'layers':{'0':ring,'1':ring,'3':ring,'4':[[x+1,y] for x,y in ring]}})
    templates=layer_templates(d)
    assert len(templates)==2 and [t['copies'] for t in templates]==[3,1]
    assert templates[0]['layers']==[0,1,3] and templates[0]['pieces_per_copy']==2
    assert templates[0]['physical_piece_ids']==['L0-P1','L0-P2','L1-P1','L1-P2','L3-P1','L3-P2']
    assert sum(t['copies']*t['pieces_per_copy'] for t in templates)==len(pieces(d))==8
    assert level_ranges([0,1,2,4,6,7,100])=='0-2, 4, 6-7, 100'
    pdf=fitz.open(stream=plans(d,1),filetype='pdf')
    cuts=[p for p in pdf if 'CUT SHEET' in p.get_text()]
    assert len(cuts)==2 and 'Print 3 copies' in cuts[0].get_text()
    assert 'Levels (Z): 0-1, 3' in cuts[0].get_text()
    assert manifest(d,1)['total_tiles']==36 and manifest(d,1)['total_pieces']==8


def test_long_sparse_level_list_gets_complete_index_without_clipping_cut_geometry():
    d=normalize(document() | {'thickness_um':1,'layers':{str(z):[[0,0]] for z in range(0,4000,2)}})
    pdf=fitz.open(stream=plans(d,1),filetype='pdf')
    cuts=[p for p in pdf if 'CUT SHEET' in p.get_text()]
    assert len(cuts)==1 and 'Print 2000 copies' in cuts[0].get_text()
    assert 'see Template T01 assembly index' in cuts[0].get_text()
    indices=[]
    for p in pdf:
        text=p.get_text()
        if 'Layer indices (Z):' in text:
            following=text.split('Layer indices (Z):',1)[1].split('Front / row 0')[0]
            indices.extend(int(v.strip()) for v in following.replace('\n',' ').split(',') if v.strip())
    assert indices==list(range(0,4000,2))
    assert all(span['bbox'][2]<=594 for b in cuts[0].get_text('dict')['blocks'] if 'lines' in b for line in b['lines'] for span in line['spans'])


def test_repeated_large_pattern_prints_each_poster_section_once_with_copy_count():
    cells=[[x,y] for y in range(24) for x in range(24)]
    d=normalize(document() | {'layers':{'0':cells,'2':cells,'5':cells}})
    pdf=fitz.open(stream=plans(d,1),filetype='pdf')
    cuts=[p for p in pdf if 'CUT SHEET' in p.get_text()]
    assert len(cuts)==4
    assert all('Print 3 copies' in p.get_text() and 'Levels (Z): 0, 2, 5' in p.get_text() for p in cuts)
    assert manifest(d,1)['total_pieces']==3 and manifest(d,1)['total_cut_templates']==1
