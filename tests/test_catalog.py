"""Catalog attribution, pagination, ownership and confirmed personal removal."""
from fastapi.testclient import TestClient
from app.main import create_app
from app.examples import EXAMPLES


def test_catalog_and_personal_removal(tmp_path):
    application = create_app(tmp_path)
    with TestClient(application) as owner, TestClient(application) as other:
        owner.post('/api/auth/signup', json={'username':'CatalogMaker','password':'test-password'})
        other.post('/api/auth/signup', json={'username':'OtherMaker','password':'test-password'})
        project = owner.post('/api/projects', json=EXAMPLES[0]['document']).json()
        pid = project['id']
        assert owner.post(f'/api/projects/{pid}/approve', json={'expected_revision':1}).status_code == 200
        assert other.delete(f'/api/projects/{pid}').status_code == 404
        assert other.get(f'/api/projects/{pid}').status_code == 404
        listing = other.get('/api/catalog?page_size=2').json()
        assert listing['total'] == 1 and len(listing['items']) == 1
        assert listing['starters'][0]['username'] == 'Cardboard Studio'
        second = listing['items']
        assert second[-1]['username'] == 'CatalogMaker'
        assert other.get('/api/catalog?page=0').status_code == 422
        assert other.get('/api/catalog?page_size=100').status_code == 422
        copied = other.post(f'/api/catalog/{pid}/copy')
        assert copied.status_code == 201
        assert copied.json()['document'] == project['document']
        assert owner.delete(f'/api/projects/{pid}').status_code == 200
        assert owner.get('/api/projects').json() == []
        assert owner.get(f'/api/projects/{pid}').json()['approved_revision'] == 1
        assert pid in [p['id'] for p in other.get('/api/catalog').json()['items']]
    with TestClient(create_app(tmp_path)) as anonymous:
        assert anonymous.get('/api/catalog').status_code == 200
        assert anonymous.delete(f'/api/projects/{pid}').status_code == 401
        assert anonymous.post(f'/api/catalog/{pid}/copy').status_code == 401


def test_preview_is_persisted_and_changes_with_revision(tmp_path, monkeypatch):
    import app.previews as previews
    from PIL import Image
    import io
    calls=[]
    original=previews.render
    def count(doc):
        calls.append(doc)
        return original(doc)
    monkeypatch.setattr(previews,'render',count)
    with TestClient(create_app(tmp_path)) as client:
        client.post('/api/auth/signup',json={'username':'PreviewMaker','password':'test-password'})
        p=client.post('/api/projects',json=EXAMPLES[1]['document']).json()
        path='/api/catalog/'+p['id']+'/preview.png'
        response=client.get(path)
        assert response.status_code==200
        assert Image.open(io.BytesIO(response.content)).size==(720,480)
        assert len(calls)==1
        assert client.get(path).content==response.content and len(calls)==1
        assert client.get(path,headers={'If-None-Match':response.headers['etag']}).status_code==304
        document=p['document'];document['layers']['100']=[[0,0]]
        assert client.put('/api/projects/'+p['id'],json={'expected_revision':1,'document':document}).status_code==200
        changed=client.get(path)
        assert changed.content!=response.content and len(calls)==2
        assert changed.headers['etag']!=response.headers['etag']
