"""SQLite durability and account security, independent temporary databases."""
from concurrent.futures import ThreadPoolExecutor
import sqlite3
import time
import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from app.main import create_app
from app.store import Store
from app.examples import EXAMPLES
from app.model import normalize


def test_hashes_sessions_expiry_and_database_restart(tmp_path):
    store=Store(tmp_path)
    user=store.register('Maker','long-enough-password')
    token=store.session(user['id'])
    with store.connection() as db:
        hashed=db.execute('SELECT password_hash FROM users').fetchone()[0]
        session=db.execute('SELECT token_hash FROM sessions').fetchone()[0]
        assert hashed.startswith('$argon2id$') and 'long-enough-password' not in hashed
        assert session!=token
        assert db.execute('PRAGMA journal_mode').fetchone()[0]=='wal'
    assert Store(tmp_path).user(token)==user
    replacement=store.session(user['id'],token)
    assert store.user(token) is None and store.user(replacement)==user
    with store.connection(write=True) as db: db.execute('UPDATE sessions SET expires_at=?',(time.time()-1,))
    assert Store(tmp_path).user(replacement) is None


@pytest.mark.parametrize('username,password',[('a','long-enough'),('bad name','long-enough'),('x'*33,'long-enough'),('valid','short'),('valid','x'*129)])
def test_credentials_validation(tmp_path,username,password):
    with pytest.raises(HTTPException) as error: Store(tmp_path).register(username,password)
    assert error.value.status_code==422


def test_login_rate_limit_and_username_uniqueness(tmp_path):
    store=Store(tmp_path);store.register('LocalMaker','correct-password')
    with pytest.raises(HTTPException) as error: store.register('localmaker','different-password')
    assert error.value.status_code==409
    for _ in range(10):
        with pytest.raises(HTTPException) as error: store.login('LocalMaker','wrong-password','local')
        assert error.value.status_code==401
    with pytest.raises(HTTPException) as error: store.login('LocalMaker','correct-password','local')
    assert error.value.status_code==429


def test_account_conflict_between_store_instances(tmp_path):
    a,b=Store(tmp_path),Store(tmp_path)
    def register(s):
        try: return s.register('Concurrent','test-password')['id']
        except HTTPException as e: return e.status_code
    with ThreadPoolExecutor(max_workers=2) as pool: results=list(pool.map(register,[a,b]))
    assert sorted(results)==[1,409]


def test_factory_isolation_cookie_and_durability(tmp_path):
    application=create_app(tmp_path)
    with TestClient(application) as client:
        assert client.get('/api/projects').status_code==401
        response=client.post('/api/auth/signup',json={'username':'Private','password':'test-password'})
        assert response.status_code==201
        cookie=client.cookies.get('studio_session')
        created=client.post('/api/examples/future-shock/copy').json()
        client.post('/api/projects/'+created['id']+'/approve',json={'expected_revision':1}).raise_for_status()
        assert client.get('/api/projects').headers['cache-control']=='no-store'
    with TestClient(create_app(tmp_path)) as client:
        client.cookies.set('studio_session',cookie)
        loaded=client.get('/api/projects/'+created['id']).json()
        assert loaded['document']==created['document'] and loaded['approved_revision']==1
        assert client.post('/api/auth/logout',headers={'Origin':'https://other.example'}).status_code==403
        client.post('/api/auth/logout').raise_for_status()
        assert client.get('/api/projects').status_code==401


def test_curated_examples_occupancy_bounds_and_no_shared_mutation():
    for example in EXAMPLES:
        doc=example['document']
        assert normalize(doc)==doc
        assert doc['width_cells']*doc['tile_size_um']==203200
        assert doc['depth_cells']*doc['tile_size_um']==254000
        assert doc['layers'] and max(map(int,doc['layers'])) >= 50
        if example['id']=='wandering-arch':
            assert '3' not in doc['layers'] and '77' in doc['layers'] and '87' in doc['layers']


def test_public_preview_files_are_current_real_pngs_and_cacheable(tmp_path):
    import hashlib
    import io
    import json
    from pathlib import Path
    from PIL import Image
    from app.model import digest
    directory=Path(__file__).resolve().parents[1]/'app/static/previews'
    index=json.loads((directory/'index.json').read_text(encoding='utf-8'))
    assert set(index)=={e['id'] for e in EXAMPLES}
    with TestClient(create_app(tmp_path)) as client:
        for example in EXAMPLES:
            identifier=example['id'];record=index[identifier]
            assert record['document_sha256']==digest(example['document']), 'Regenerate stale example preview'
            response=client.get('/static/previews/'+identifier+'.png')
            assert response.status_code==200 and response.headers['content-type']=='image/png'
            assert response.content==(directory/(identifier+'.png')).read_bytes()
            assert hashlib.sha256(response.content).hexdigest()==record['png_sha256']
            image=Image.open(io.BytesIO(response.content)).convert('RGB')
            assert image.size==(720,480)
            assert len(image.getcolors(720*480))>100, 'Real shaded geometry, not a blank card'
            cached=client.get('/static/previews/'+identifier+'.png',headers={'If-None-Match':response.headers['etag']})
            assert cached.status_code==304 and not cached.content
