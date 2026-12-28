"""The public subdomain must neither see credentials nor operate a second store."""
from importlib import reload

from starlette.testclient import TestClient

from shell import main
from deploy import cardboard_hosting


def test_shared_webos_origin():
    with TestClient(main.app) as c:
        page = c.get('/')
        assert page.status_code == 200
        assert 'src="https://ksu.codes/cardboard.html"' in page.text
        assert page.text.count('<iframe') == 1 and '<script' not in page.text and '<form' not in page.text
        assert 'set-cookie' not in page.headers and page.headers['cache-control'] == 'no-store'
        assert page.headers['cross-origin-embedder-policy'] == 'require-corp'
        assert c.get('/healthz').json() == {'status': 'ok'}
        assert c.get('/shell.css').headers['content-type'].startswith('text/css')
        assert c.head('/').headers['content-length'] == str(len(page.content))
        assert c.get('/login?next=https://example.invalid').content == page.content
        for path in ('/api/projects', '/api/catalog', '/api/auth/me', '/api/auth/login',
                     '/api/auth/signup', '/api/workshop', '/studio.sqlite3'):
            assert c.get(path).status_code == c.post(path).status_code == 404
    policy = cardboard_hosting.CSP
    assert "frame-ancestors 'none'" in policy and "frame-src https://ksu.codes/cardboard.html;" in policy
    assert "form-action 'none'" in policy and "default-src 'none'" in policy


def test_transition_cannot_accept_logins(monkeypatch):
    try:
        with monkeypatch.context() as m:
            m.setenv('CARDBOARD_MAINTENANCE', '1')
            with TestClient(reload(main).app) as c:
                body = c.get('/').text
                assert 'refresh' in body and '<iframe' not in body and '<form' not in body
                assert c.post('/api/auth/signup').status_code == 404
    finally:
        reload(main)
