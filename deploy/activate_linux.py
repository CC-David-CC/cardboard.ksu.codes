"""Scoped initial production activation using box-webhost's controller and lock.

Explicitly authorized operator action. Run as root on box-webhost only after
prepare_hosting.py and a successful Linux tools/verify.py. Does not edit DNS.
"""
import argparse
from contextlib import closing
import fcntl
import hashlib
import importlib
import json
import os
from pathlib import Path
import shutil
import socket
import sqlite3
import ssl
import subprocess
import sys
import time
from types import SimpleNamespace

HOST = Path('/home/dflanag3/webhost-sites')
DOMAIN = 'cardboard.ksu.codes'
DATA = Path('/var/lib/cardboard-studio')


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def activate(candidate, verification, expected_commit):
    if os.geteuid() != 0 or socket.gethostname() != 'box-webhost':
        raise RuntimeError('Run as root on box-webhost only')
    sys.path.insert(0, str(HOST / 'ops'))
    import common
    import webctl as w
    preparation = json.loads((candidate / 'preparation.json').read_text())
    receipt = json.loads((verification / 'receipt.json').read_text())
    if receipt['status'] != 'PASS' or receipt['tests'] != dict(tests=44, failures=0, errors=0, skipped=0):
        raise RuntimeError('A complete passing Linux acceptance receipt is required')
    if receipt['production_tests'].get('failures') or receipt['production_tests'].get('errors') or receipt['production_tests'].get('skipped'):
        raise RuntimeError('Production tests must pass without skips')
    source = HOST / 'sites' / DOMAIN
    git = ['runuser', '-u', 'dflanag3', '--', 'git', '-C', str(source)]
    commit = subprocess.check_output(git + ['rev-parse', 'HEAD'], text=True).strip()
    if commit != expected_commit:
        raise RuntimeError('Checkout commit differs from reviewed activation input')
    if subprocess.check_output(git + ['status', '--porcelain'], text=True).strip():
        raise RuntimeError('Preserve and reconcile dirty source before deployment')
    inventory = json.loads((verification / 'source-inventory.json').read_text())
    for name, expected in inventory.items():
        if name.startswith('app/') and sha(source / name) != expected:
            raise RuntimeError('Application differs from the Linux-verified bytes: ' + name)
    with (HOST / '.controller.lock').open('a') as controller_lock:
        fcntl.flock(controller_lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if w.current_mode() != 'production':
            raise RuntimeError('Expected existing production mode')
        if sha(HOST / 'sites.toml') != preparation['manifest_sha256']:
            raise RuntimeError('Hosting manifest changed; prepare again against current inputs')
        for name, expected in preparation['baseline'].items():
            if sha(HOST / 'ops' / name) != expected:
                raise RuntimeError('Hosting controller changed; prepare again: ' + name)
        for name, expected in preparation['proposed'].items():
            if sha(candidate / name) != expected:
                raise RuntimeError('Proposed hosting file changed: ' + name)
        previous = w.load()
        if any(s['domain'] == DOMAIN for s in previous['sites']):
            raise RuntimeError('Initial activation refuses an existing site entry')
        active = Path('/etc/caddy/Caddyfile')
        if active.read_text() != common.caddy(previous, 'production'):
            raise RuntimeError('Active Caddy differs from its generator; reconcile first')
        with socket.socket() as probe:
            probe.bind(('127.0.0.1', preparation['profile']['port']))
        before_caddy = active.read_bytes()
        before_manifest = (HOST / 'sites.toml').read_bytes()
        originals = {name: (HOST / 'ops' / name).read_bytes() for name in preparation['baseline']}
        backups = {str(p): str(w.snapshot(p)) for p in [active, HOST / 'sites.toml'] + [HOST / 'ops' / n for n in originals]}
        report = {'domain': DOMAIN, 'commit': commit, 'linux_verification': str(verification),
                  'status': 'FAIL', 'backups': backups}
        owner = w.owner()
        service = preparation['profile']['service']
        started = False
        try:
            for name in preparation['proposed']:
                w.write(HOST / 'ops' / name, (candidate / name).read_bytes(), 0o644,
                        owner.pw_uid, owner.pw_gid)
            importlib.invalidate_caches()
            importlib.reload(common)
            importlib.reload(w)
            site = dict(preparation['profile'])
            account = w.account(site)
            if DATA.is_symlink():
                raise RuntimeError('Persistent data path must not be a symlink')
            DATA.mkdir(mode=0o700, exist_ok=True)
            os.chown(DATA, account.pw_uid, account.pw_gid)
            os.chmod(DATA, 0o700)
            database = DATA / 'studio.sqlite3'
            incoming = Path('/home/dflanag3/.local/share/cardboard-transfer/studio.sqlite3')
            if not database.exists():
                with closing(sqlite3.connect(incoming.as_uri() + '?mode=ro', uri=True)) as src, closing(sqlite3.connect(database)) as dst:
                    src.backup(dst)
                    assert dst.execute('PRAGMA integrity_check').fetchone()[0] == 'ok'
                os.chown(database, account.pw_uid, account.pw_gid)
                os.chmod(database, 0o600)
            with closing(sqlite3.connect(database.as_uri() + '?mode=ro', uri=True)) as db:
                assert db.execute('PRAGMA integrity_check').fetchone()[0] == 'ok'
                report['preserved_accounts'] = db.execute('SELECT count(*) FROM users').fetchone()[0]
                report['preserved_projects'] = db.execute('SELECT count(*) FROM projects').fetchone()[0]
            report['database_backup'] = str(w.snapshot(database))
            data = json.loads(json.dumps(previous))
            site['enabled'] = False
            data['sites'].append(site)
            common.validate(data)
            w.save_manifest(data)
            w.deploy(site)
            started = True
            site['enabled'] = True
            w.gates(data, SimpleNamespace(owner_confirmed=True, stable_lan_confirmed=True,
                    public_ip_confirmed=True, firewall_verified=True))
            w.caddy_apply(data, 'production')
            w.save_manifest(data)
            # Certificate issuance is asynchronous; verify chain and exact hostname.
            context = ssl.create_default_context()
            for _ in range(60):
                try:
                    with socket.create_connection(('127.0.0.1', 443), timeout=3) as tcp:
                        with context.wrap_socket(tcp, server_hostname=DOMAIN) as tls:
                            report['certificate'] = tls.getpeercert()
                    break
                except (OSError, ssl.SSLError):
                    time.sleep(2)
            else:
                raise RuntimeError('New hostname did not acquire a trusted certificate')
            smoke_report = HOST / 'reports/private' / ('cardboard-all-sites-' + w.stamp() + '.json')
            w.run(['python3', HOST / 'ops/production-smoke.py', '--address', '127.0.0.1',
                   '--scope', 'server-loopback-after-cardboard-activation', '--output', smoke_report])
            report.update(status='PASS', release=w.release_state(site), all_sites_smoke=str(smoke_report),
                          data_directory=str(DATA), backend='127.0.0.1:' + str(site['port']))
        except Exception as error:
            report['error'] = str(error)
            # Retain the transferred database; roll back routing and operator source.
            w.write(active, before_caddy, 0o640, 0, __import__('pwd').getpwnam('caddy').pw_gid)
            w.run(['systemctl', 'reload', 'caddy'])
            w.write(HOST / 'sites.toml', before_manifest, 0o644, owner.pw_uid, owner.pw_gid)
            for name, raw in originals.items():
                w.write(HOST / 'ops' / name, raw, 0o644, owner.pw_uid, owner.pw_gid)
            if started:
                subprocess.run(['systemctl', 'disable', '--now', service], check=False)
            raise
        finally:
            path = HOST / 'reports/private' / ('cardboard-activation-' + w.stamp() + '.json')
            w.write(path, json.dumps(report, indent=2) + '\n', 0o640, owner.pw_uid, owner.pw_gid, False)
            print('Activation report:', path, flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--candidate', type=Path, required=True)
    parser.add_argument('--verification', type=Path, required=True)
    parser.add_argument('--commit', required=True)
    args = parser.parse_args()
    activate(args.candidate.resolve(), args.verification.resolve(), args.commit)
