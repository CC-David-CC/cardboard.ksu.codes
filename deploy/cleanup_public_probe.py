"""Remove only the explicitly recorded disposable public-check account."""
import json
from contextlib import closing
import os
from pathlib import Path
import pwd
import re
import socket
import sqlite3
import sys

if os.geteuid() != 0 or socket.gethostname() != 'box-webhost':
    raise RuntimeError('Run as root on box-webhost only')
report_path = Path(sys.argv[1]).resolve()
report = json.loads(report_path.read_text())
account = report['cleanup_account']
if type(account['id']) is not int or not re.fullmatch('deploy_[0-9a-f]{16}', account['username']):
    raise RuntimeError('Not an exact disposable public-check account')
runtime = pwd.getpwnam('site-cardboard-ksu-codes')
original_gid = os.getegid()
try:
    # Online maintenance must create WAL/SHM files as the service user.
    os.setegid(runtime.pw_gid)
    os.seteuid(runtime.pw_uid)
    with closing(sqlite3.connect('/var/lib/cardboard-studio/studio.sqlite3', timeout=10)) as db:
        with db:
            db.execute('PRAGMA foreign_keys=ON')
            db.execute('BEGIN IMMEDIATE')
            row = db.execute('SELECT username FROM users WHERE id=?', (account['id'],)).fetchone()
            if row is not None:
                if row[0] != account['username']:
                    raise RuntimeError('Account identity mismatch; refusing cleanup')
                ids = [p[0] for p in db.execute('SELECT id FROM projects WHERE owner_id=?', (account['id'],))]
                for pid in ids:
                    db.execute('DELETE FROM approvals WHERE project_id=?', (pid,))
                    db.execute('DELETE FROM hidden_projects WHERE project_id=?', (pid,))
                db.execute('DELETE FROM projects WHERE owner_id=?', (account['id'],))
                db.execute('DELETE FROM sessions WHERE user_id=?', (account['id'],))
                db.execute('DELETE FROM login_attempts WHERE key=?', ('user:' + account['username'],))
                db.execute('DELETE FROM users WHERE id=?', (account['id'],))
finally:
    os.seteuid(0)
    os.setegid(original_gid)
report['disposable_account_removed'] = True
report_path.write_text(json.dumps(report, indent=2) + '\n')
print('Exact disposable public-check account removed; original users/projects preserved.')
