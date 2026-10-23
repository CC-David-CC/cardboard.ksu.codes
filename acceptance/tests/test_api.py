import hashlib
import json
from pathlib import Path

import pytest

ROOT=Path(__file__).resolve().parents[2]
CASES=sorted(p.name for p in (ROOT/'acceptance'/'fixtures').glob('*.json'))
INVALID=[n for n in CASES if n not in {'floating.json','asymmetric.json','repeat.json','empty.json'}]

def digest(doc):
    b=json.dumps(doc,sort_keys=True,separators=(',',':'),ensure_ascii=False).encode('utf-8')
    return hashlib.sha256(b).hexdigest()

def test_health(api):
    r=api.get('/api/health')
    assert r.status_code==200 and r.json()['status']=='ok'

def test_create_get_normalization(api,fixture_data,create_project):
    d=fixture_data('repeat.json')['document']
    created=create_project(d)
    expected=json.loads(json.dumps(d))
    for k,cells in expected['layers'].items():
        expected['layers'][k]=sorted(cells,key=lambda xy:(xy[1],xy[0]))
    assert created['document']==expected
    assert created['approved_revision'] is None
    loaded=api.get(f"/api/projects/{created['id']}")
    assert loaded.status_code==200
    assert loaded.json()==created

def test_save_reload_floating_and_gaps(api,fixture_data,create_project):
    case=fixture_data('floating.json')
    p=create_project(case['document'])
    m=api.get(f"/api/projects/{p['id']}/manifest.json")
    assert m.status_code==200,m.text
    data=m.json()
    assert data['source_revision']==1
    for k in ('total_tiles','bounding_height_um','by_layer'):
        assert data[k]==case['expected'][k],(k,data.get(k),case['expected'][k])
    assert data['source_sha256']==digest(p['document'])
    assert data['total_pieces']==case['expected']['total_pieces']==4
    assert data['by_layer_pieces']=={'0':1,'5':1,'20':1,'100':1}
    assert data['footprint_width_um']==304800
    assert data['footprint_depth_um']==304800
    assert api.get(f"/api/projects/{p['id']}").json()['document']['layers']['100']==[[1,1]]
    assert '50' not in p['document']['layers']

def test_revisions_reject_stale_save(api,fixture_data,create_project):
    p=create_project(fixture_data('empty.json')['document'])
    d=dict(p['document'])
    d['layers']={'3':[[4,5]]}
    r=api.put(f"/api/projects/{p['id']}",json={'expected_revision':1,'document':d})
    assert r.status_code==200,r.text
    assert r.json()['revision']==2
    stale=api.put(f"/api/projects/{p['id']}",json={'expected_revision':1,'document':d})
    assert stale.status_code==409
    got=api.get(f"/api/projects/{p['id']}").json()
    assert got['revision']==2 and got['document']['layers']==d['layers']

@pytest.mark.parametrize('name',INVALID)
def test_invalid_creation_rejected(api,fixture_data,name):
    r=api.post('/api/projects',json=fixture_data(name)['document'])
    assert r.status_code==422,(name,r.status_code,r.text)

def test_invalid_update_is_transactional(api,fixture_data,create_project):
    p=create_project(fixture_data('floating.json')['document'])
    bad=fixture_data('invalid_z.json')['document']
    r=api.put(f"/api/projects/{p['id']}",json={'expected_revision':1,'document':bad})
    assert r.status_code==422
    assert api.get(f"/api/projects/{p['id']}").json()==p

def test_unknown_fields_rejected(api,fixture_data):
    d=fixture_data('empty.json')['document']|{'AI_prompt':'build supports'}
    assert api.post('/api/projects',json=d).status_code==422

def test_approval_is_immutable_across_draft_edits(api,fixture_data,create_project):
    p=create_project(fixture_data('floating.json')['document'])
    path=f"/api/projects/{p['id']}"
    assert api.get(path+'/manifest.json?version=approved').status_code==409
    approval=api.post(path+'/approve',json={'expected_revision':1})
    assert approval.status_code==200,approval.text
    a=approval.json()
    assert a['approved_revision']==1
    assert a['approved_sha256']==digest(p['document'])
    assert api.post(path+'/approve',json={'expected_revision':1}).json()['approved_sha256']==a['approved_sha256']
    before=api.get(path+'/manifest.json?version=approved').json()
    change=json.loads(json.dumps(p['document']))
    change['layers']['100'].append([2,2])
    saved=api.put(path,json={'expected_revision':1,'document':change})
    assert saved.status_code==200
    assert saved.json()['revision']==2
    assert saved.json()['approved_revision']==1
    assert api.get(path+'/manifest.json?version=approved').json()==before
    now=api.get(path+'/manifest.json?version=draft').json()
    assert now['total_tiles']==before['total_tiles']+1
    assert now['source_sha256']!=before['source_sha256']
    assert api.post(path+'/approve',json={'expected_revision':1}).status_code==409

def test_bad_ids_cannot_escape_storage(api):
    for part in ('not-an-id','%2e%2e','%2e%2e%2Fsecret'):
        assert api.get(f'/api/projects/{part}').status_code in (400,404,422)

def test_no_cors_for_foreign_origin(api,fixture_data):
    r=api.post('/api/projects',headers={'Origin':'https://untrusted.example'},json=fixture_data('empty.json')['document'])
    assert r.status_code in (400,403)

def test_exact_twelfth_inch_boundary(api,fixture_data,create_project):
    d=fixture_data('empty.json')['document']
    d['layers']={'100':[[23,23]]}
    p=create_project(d)
    assert p['document']['layers']['100']==[[23,23]]
    m=api.get(f"/api/projects/{p['id']}/manifest.json").json()
    assert m['bounding_height_um']==303000
    assert m['footprint_width_um']==304800


def test_no_artificial_low_layer_cap(api,fixture_data,create_project):
    d=fixture_data('empty.json')['document']
    d['thickness_um']=1
    d['layers']={'304799':[[1,1]]}  # exactly 304800 µm high
    p=create_project(d)
    m=api.get(f"/api/projects/{p['id']}/manifest.json").json()
    assert m['bounding_height_um']==304800 and m['total_tiles']==1
    bad=json.loads(json.dumps(d))
    bad['layers']={'304800':[[1,1]]}
    assert api.post('/api/projects',json=bad).status_code==422


def test_dense_24_by_24_layer(api,fixture_data,create_project):
    d=fixture_data('empty.json')['document']
    d['layers']={'0':[[x,y] for y in range(24) for x in range(24)]}
    p=create_project(d)
    m=api.get(f"/api/projects/{p['id']}/manifest.json").json()
    assert m['total_tiles']==576 and m['by_layer']=={'0':576}
    assert m['total_pieces']==1 and m['by_layer_pieces']=={'0':1}
    assert m['bounding_height_um']==3000


def test_editor_scale_minimum_is_explicit(api,fixture_data):
    d=fixture_data('empty.json')['document']
    d['tile_size_um']=1
    assert api.post('/api/projects',json=d).status_code==422
