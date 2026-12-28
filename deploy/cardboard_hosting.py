"""Cardboard Studio profile for box-webhost's existing managed-site controller.

Installed as ops/cardboard_hosting.py; other sites retain their original paths.
"""
import hashlib
import http.client
import json
import os
from pathlib import Path
import signal
import socket
import stat
import subprocess
import tempfile
import time
import shutil

DOMAIN = 'cardboard.ksu.codes'
CSP = "default-src 'none'; style-src 'self'; img-src data:; frame-src https://ksu.codes/cardboard.html; base-uri 'none'; form-action 'none'; object-src 'none'; frame-ancestors 'none'"


def check(s):
    if s['domain'] != DOMAIN or s.get('cardboard_studio') is not True:
        raise ValueError('Cardboard hosting profile is restricted to its exact hostname')


def unit(s):
    check(s)
    from common import unit as standard_unit
    original = dict(s)
    original.pop('cardboard_studio')
    return standard_unit(original)


def caddy_lines(s):
    check(s)
    return ['\theader >Content-Security-Policy "' + CSP + '"']


def request(s, path='/healthz', port=None):
    check(s)
    route = '/api/health' if path == '/healthz' else path
    connection = http.client.HTTPConnection('127.0.0.1', port or s['port'], timeout=8)
    try:
        connection.request('GET', route, headers={'Host': s['domain']})
        response = connection.getresponse()
        body = response.read()
        assert response.status == 200, (route, response.status)
        if route == '/api/health':
            assert json.loads(body) == {'status': 'ok'}
        else:
            assert b'<title>Cardboard Studio</title>' in body
    finally:
        connection.close()


def deploy(s, w):
    """Install only the stateless outer page, never the classic account server."""
    check(s)
    a, owner = w.account(s), w.owner()
    source = w.ROOT / 'sites' / s['domain']
    source = source / 'shell'
    lock = source / 'requirements.lock.txt'
    if not lock.is_file():
        raise RuntimeError('A reviewed Linux runtime dependency lock is required')
    names = {'__init__.py', 'main.py', 'index.html', 'maintenance.html', 'shell.css'}
    files = [source / n for n in sorted(names)]
    if source.is_symlink() or any(p.is_symlink() or not p.is_file() for p in [*files, lock]):
        raise RuntimeError('Unexpected Cardboard shell input')
    digest = hashlib.sha256()
    for p in files + [lock]:
        digest.update(p.relative_to(source).as_posix().encode())
        digest.update(p.read_bytes())
    rid = w.stamp() + '-' + digest.hexdigest()[:8]
    dest = w.BASE / s['domain'] / 'releases' / rid
    dest.mkdir(mode=0o750)
    os.chown(dest, owner.pw_uid, a.pw_gid)
    (dest / 'app').mkdir()
    for p in files:
        shutil.copy2(p, dest / 'app' / p.name)
    shutil.copy2(lock, dest / 'requirements.lock.txt')
    for p in [dest] + list(dest.rglob('*')):
        os.chown(p, owner.pw_uid, a.pw_gid)
    prefix = ['runuser', '-u', owner.pw_name, '--']
    w.run(prefix + ['python3', '-m', 'venv', str(dest / '.venv')])
    py = str(dest / '.venv/bin/python')
    w.run(prefix + [py, '-m', 'pip', 'install', '--disable-pip-version-check', '--only-binary=:all:', '-r', str(dest / 'requirements.lock.txt')])
    w.run(prefix + [py, '-m', 'pip', 'check'])
    for p in [dest] + list(dest.rglob('*')):
        if not p.is_symlink():
            executable = p.stat().st_mode & stat.S_IXUSR
            os.chown(p, 0, a.pw_gid)
            os.chmod(p, 0o750 if p.is_dir() or executable else 0o640)
    # The private loopback candidate has no account store or signing keys.
    with tempfile.TemporaryDirectory(prefix='candidate-', dir=w.BASE / s['domain']) as temporary:
        os.chown(temporary, a.pw_uid, a.pw_gid)
        with socket.socket() as probe:
            probe.bind(('127.0.0.1', 0))
            port = probe.getsockname()[1]
        log_path = w.STATE / 'cardboard-candidate.log'
        w.STATE.mkdir(exist_ok=True, mode=0o700)
        with log_path.open('w') as log:
            process = subprocess.Popen(['runuser', '-u', s['user'], '--', 'env',
                'PYTHONDONTWRITEBYTECODE=1',
                py, '-m', 'uvicorn', 'app.main:app', '--host', '127.0.0.1',
                '--port', str(port), '--no-access-log'], cwd=dest,
                stdout=log, stderr=log, start_new_session=True)
            try:
                for _ in range(60):
                    try:
                        request(s, port=port)
                        break
                    except (OSError, AssertionError):
                        if process.poll() is not None:
                            raise RuntimeError('Candidate stopped; see ' + str(log_path))
                        time.sleep(.25)
                else:
                    raise RuntimeError('Cardboard candidate failed its private health check')
                request(s, '/', port=port)
            finally:
                if process.poll() is None:
                    os.killpg(process.pid, signal.SIGTERM)
                process.wait(timeout=20)
    prior = w.release_state(s)
    w.point(s, rid)
    try:
        w.install_unit(s)
        w.run(['systemctl', 'restart', s['service']])
        w.healthy(s)
        w.run(['systemctl', 'enable', s['service']], stdout=subprocess.DEVNULL)
    except Exception:
        if prior['current']:
            w.point(s, prior['current'])
            w.run(['systemctl', 'restart', s['service']])
            w.healthy(s)
        else:
            w.run(['systemctl', 'stop', s['service']])
        raise
    w.record_release(s, rid, prior['current'])
    print('Deployed ' + s['domain'] + ': ' + rid, flush=True)


def smoke(s, fetch):
    check(s)
    d = s['domain']
    status, _, headers, _ = fetch(d, '/catalog?check=1', secure=False)
    assert status in (301, 302, 307, 308)
    assert headers['location'] == 'https://' + d + '/catalog?check=1'
    redirect_status = status
    status, body, headers, certificate = fetch(d)
    assert status == 200 and b'<title>Cardboard Studio</title>' in body
    assert "frame-src https://ksu.codes/cardboard.html" in headers['content-security-policy']
    assert "frame-ancestors 'none'" in headers['content-security-policy']
    assert "form-action 'none'" in headers['content-security-policy']
    assert headers['x-content-type-options'] == 'nosniff'
    assert headers['cross-origin-embedder-policy'] == 'require-corp'
    assert b'src="https://ksu.codes/cardboard.html"' in body and b'<form' not in body
    code, body, _, _ = fetch(d, '/shell.css')
    assert code == 200 and b'iframe' in body
    code, body, headers, _ = fetch(d, '/api/health')
    assert code == 200 and json.loads(body) == {'status': 'ok'}
    assert headers['cache-control'] == 'no-store'
    for route in ('/api/auth/me', '/api/catalog', '/api/projects', '/api/workshop'):
        code, _, _, _ = fetch(d, route)
        assert code == 404, route
    for route in ['/.env', '/.git/config', '/app/main.py', '/project-data/studio.sqlite3',
                  '/requirements.lock.txt', '/.venv/pyvenv.cfg', '/static/%2e%2e/%2e%2e/etc/passwd']:
        code, body, _, _ = fetch(d, route)
        assert code in (403, 404) and b'root:x:' not in body, route
    return {'result': 'PASS', 'http_redirect': redirect_status, 'https_get': 200,
            'certificate': certificate, 'checks': ['verified TLS', 'path-preserving redirect',
            'Cardboard shell and styles', 'application CSP', 'health',
            'legacy APIs retired', 'private source and data denied']}
