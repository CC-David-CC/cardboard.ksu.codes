"""SQLite transactions, private projects, immutable approvals and local accounts."""
from contextlib import contextmanager
import hashlib
import json
from pathlib import Path
import re
import secrets
import sqlite3
import time
import uuid
from argon2 import PasswordHasher
from argon2.exceptions import VerificationError, InvalidHashError
from fastapi import HTTPException
from .model import digest, normalize

HASHER = PasswordHasher()
DUMMY_HASH = HASHER.hash(secrets.token_urlsafe(32))
SESSION_SECONDS = 7 * 24 * 3600

class Store:
    def __init__(self, directory):
        self.directory = Path(directory)
        self.directory.mkdir(parents=True, exist_ok=True)
        self.database = self.directory / 'studio.sqlite3'
        with self.connection() as db:
            db.execute('PRAGMA journal_mode=WAL')
            db.executescript('''
                CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY, username TEXT NOT NULL,
                    username_key TEXT NOT NULL UNIQUE, password_hash TEXT NOT NULL, created_at REAL NOT NULL);
                CREATE TABLE IF NOT EXISTS sessions(token_hash TEXT PRIMARY KEY,
                    user_id INTEGER NOT NULL REFERENCES users(id), expires_at REAL NOT NULL);
                CREATE INDEX IF NOT EXISTS session_expiry ON sessions(expires_at);
                CREATE TABLE IF NOT EXISTS projects(id TEXT PRIMARY KEY, owner_id INTEGER REFERENCES users(id),
                    revision INTEGER NOT NULL, document TEXT NOT NULL, approved_revision INTEGER,
                    approved_sha256 TEXT, updated_at REAL NOT NULL);
                CREATE INDEX IF NOT EXISTS project_owner ON projects(owner_id, updated_at DESC);
                CREATE TABLE IF NOT EXISTS hidden_projects(project_id TEXT PRIMARY KEY REFERENCES projects(id));
                CREATE TABLE IF NOT EXISTS approvals(project_id TEXT NOT NULL REFERENCES projects(id),
                    revision INTEGER NOT NULL, document TEXT NOT NULL, PRIMARY KEY(project_id, revision));
                CREATE TABLE IF NOT EXISTS login_attempts(key TEXT NOT NULL, attempted_at REAL NOT NULL);
                CREATE INDEX IF NOT EXISTS attempt_key ON login_attempts(key, attempted_at);
            ''')

    @contextmanager
    def connection(self, write=False):
        db = sqlite3.connect(self.database, timeout=10, isolation_level=None)
        db.row_factory = sqlite3.Row
        db.execute('PRAGMA foreign_keys=ON')
        db.execute('PRAGMA busy_timeout=10000')
        try:
            if write: db.execute('BEGIN IMMEDIATE')
            yield db
            if write: db.commit()
        except BaseException:
            if write: db.rollback()
            raise
        finally: db.close()

    @staticmethod
    def credentials(username, password):
        if not isinstance(username, str) or not re.fullmatch(r'[A-Za-z0-9_-]{3,32}', username):
            raise HTTPException(422, 'Username: use 3-32 letters, numbers, underscores or dashes.')
        if not isinstance(password, str) or not 8 <= len(password) <= 128:
            raise HTTPException(422, 'Password: use 8-128 characters.')
        return username.casefold()

    @staticmethod
    def token_hash(token): return hashlib.sha256(token.encode()).hexdigest()

    def register(self, username, password):
        key = self.credentials(username, password)
        hashed = HASHER.hash(password)
        try:
            with self.connection(write=True) as db:
                cursor = db.execute('INSERT INTO users(username,username_key,password_hash,created_at) VALUES(?,?,?,?)',
                                    (username, key, hashed, time.time()))
                return {'id': cursor.lastrowid, 'username': username}
        except sqlite3.IntegrityError:
            raise HTTPException(409, 'That username is already taken.')

    def login(self, username, password, address):
        key = self.credentials(username, password)
        keys = ['user:' + key, 'address:' + address]
        with self.connection(write=True) as db:
            db.execute('DELETE FROM login_attempts WHERE attempted_at < ?', (time.time()-900,))
            for k in keys:
                count = db.execute('SELECT count(*) FROM login_attempts WHERE key=?', (k,)).fetchone()[0]
                if count >= (10 if k.startswith('user:') else 100):
                    raise HTTPException(429, 'Too many login attempts. Try again in 15 minutes.')
            db.executemany('INSERT INTO login_attempts VALUES(?,?)', [(k,time.time()) for k in keys])
            row = db.execute('SELECT * FROM users WHERE username_key=?', (key,)).fetchone()
        try: HASHER.verify(row['password_hash'] if row else DUMMY_HASH, password)
        except (VerificationError, InvalidHashError):
            raise HTTPException(401, 'Incorrect username or password.')
        if not row: raise HTTPException(401, 'Incorrect username or password.')
        with self.connection(write=True) as db:
            db.execute('DELETE FROM login_attempts WHERE key=?', ('user:' + key,))
        return {'id': row['id'], 'username': row['username']}

    def session(self, user_id, previous=None):
        token = secrets.token_urlsafe(32)
        with self.connection(write=True) as db:
            db.execute('DELETE FROM sessions WHERE expires_at < ?', (time.time(),))
            if previous: db.execute('DELETE FROM sessions WHERE token_hash=?', (self.token_hash(previous),))
            db.execute('INSERT INTO sessions VALUES(?,?,?)', (self.token_hash(token), user_id, time.time()+SESSION_SECONDS))
        return token

    def user(self, token):
        if not token or len(token) > 128: return None
        with self.connection() as db:
            row = db.execute('SELECT users.id,username FROM sessions JOIN users ON users.id=sessions.user_id WHERE token_hash=? AND expires_at>?',
                             (self.token_hash(token), time.time())).fetchone()
        return dict(row) if row else None

    def logout(self, token):
        if token:
            with self.connection(write=True) as db:
                db.execute('DELETE FROM sessions WHERE token_hash=?', (self.token_hash(token),))

    def _read(self, db, id, owner_id=None):
        if not re.fullmatch('[0-9a-f]{32}', id): raise HTTPException(404, 'Unknown project')
        row = db.execute('SELECT * FROM projects WHERE id=?', (id,)).fetchone()
        if not row or (owner_id is not None and row['owner_id'] != owner_id):
            raise HTTPException(404, 'Unknown project')
        return {'id': row['id'], 'revision': row['revision'], 'document': json.loads(row['document']),
                'approved_revision': row['approved_revision'], 'approved_sha256': row['approved_sha256'],
                'snapshots': {str(r['revision']): json.loads(r['document']) for r in db.execute(
                    'SELECT revision,document FROM approvals WHERE project_id=?', (id,))}}

    def read(self, id, owner_id=None):
        with self.connection() as db:
            db.execute('BEGIN')
            return self._read(db, id, owner_id)

    @staticmethod
    def envelope(p): return {k: v for k, v in p.items() if k != 'snapshots'}

    def list(self, owner_id):
        with self.connection() as db:
            return [{'id': r['id'], 'revision': r['revision'], 'document': json.loads(r['document']),
                     'approved_revision': r['approved_revision'], 'updated_at': r['updated_at']}
                    for r in db.execute('SELECT * FROM projects WHERE owner_id=? AND id NOT IN (SELECT project_id FROM hidden_projects) ORDER BY updated_at DESC,id', (owner_id,))]

    def hide(self, id, owner_id):
        with self.connection(write=True) as db:
            self._read(db, id, owner_id)
            db.execute('INSERT OR IGNORE INTO hidden_projects VALUES(?)', (id,))

    def catalog(self, offset=0, limit=12):
        with self.connection() as db:
            return [{'id': r['id'], 'username': r['username'], 'revision': r['revision'],
                     'document': json.loads(r['document']), 'updated_at': r['updated_at'],
                     'approved_revision': r['approved_revision'], 'kind': 'project'}
                    for r in db.execute('SELECT projects.*,users.username FROM projects JOIN users ON users.id=projects.owner_id ORDER BY updated_at DESC,projects.id LIMIT ? OFFSET ?', (limit, offset))]

    def catalog_count(self):
        with self.connection() as db:
            return db.execute('SELECT count(*) FROM projects JOIN users ON users.id=projects.owner_id').fetchone()[0]

    def create(self, doc, owner_id=None):
        p = {'id': uuid.uuid4().hex, 'revision': 1, 'document': normalize(doc),
             'approved_revision': None, 'approved_sha256': None}
        with self.connection(write=True) as db:
            db.execute('INSERT INTO projects VALUES(?,?,?,?,?,?,?)',
                       (p['id'], owner_id, 1, json.dumps(p['document']), None, None, time.time()))
        return p

    def update(self, id, expected, doc=None, approve=False, owner_id=None):
        normalized = normalize(doc) if not approve else None
        with self.connection(write=True) as db:
            p = self._read(db, id, owner_id)
            if type(expected) is not int: raise HTTPException(422, 'expected_revision must be an integer')
            if expected != p['revision']:
                raise HTTPException(409, f"Expected revision {expected}; actual revision {p['revision']}. Reload before saving.")
            if approve:
                db.execute('INSERT OR IGNORE INTO approvals VALUES(?,?,?)', (id, p['revision'], json.dumps(p['document'])))
                p['approved_revision'] = p['revision']
                p['approved_sha256'] = digest(p['document'])
            else:
                p['document'] = normalized
                p['revision'] += 1
            db.execute('UPDATE projects SET revision=?,document=?,approved_revision=?,approved_sha256=?,updated_at=? WHERE id=?',
                       (p['revision'], json.dumps(p['document']), p['approved_revision'], p['approved_sha256'], time.time(), id))
        return self.envelope(p)

    def selected(self, id, version, owner_id=None):
        p = self.read(id, owner_id)
        if version == 'draft': return p['document'], p['revision']
        if version != 'approved': raise HTTPException(422, 'Version must be draft or approved')
        if p['approved_revision'] is None: raise HTTPException(409, 'Approve a saved revision first')
        return p['snapshots'][str(p['approved_revision'])], p['approved_revision']
