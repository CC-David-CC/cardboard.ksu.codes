"""Read-only SQLite storage must fail the deployment readiness probe."""
from contextlib import contextmanager
import sqlite3

from fastapi.testclient import TestClient
from app.main import create_app


def test_health_checks_storage_write_transaction(tmp_path, monkeypatch):
    app = create_app(tmp_path)
    with TestClient(app) as client:
        assert client.get('/api/health').json() == {'status': 'ok'}
        calls = []

        @contextmanager
        def readonly(*, write=False):
            calls.append(write)
            raise sqlite3.OperationalError('attempt to write a readonly database')
            yield  # pragma: no cover -- context-manager protocol

        monkeypatch.setattr(app.state.store, 'connection', readonly)
        response = client.get('/api/health')
        assert response.status_code == 503
        assert response.json() == {'detail': 'Project storage is not writable'}
        assert calls == [True]
