"""Owner-only WebOS project operations. All authority stays in the signed gateway."""
import base64
import json
from pathlib import Path
import re
from uuid import UUID

from webos_storage.policy import Denied, exact

# The package contains only the offline model, geometry and rendering modules.
if not (Path(__file__).parent / 'app').is_dir():
    __path__.append(str(Path(__file__).resolve().parents[1]))

from .app import model

MAX_BYTES = 32 * 1024 * 1024
RESOURCE = 'cardboard-studio'


def identifier(value):
    try:
        if isinstance(value, str) and str(UUID(value)) == value:
            return value
    except ValueError:
        pass
    raise Denied('Invalid project ID')


def receipt(row):
    project, title, revision, digest, size = row[:5]
    return dict(id=str(project), title=title, acceptedRevision=revision, sha256=digest, bytes=size)


def identity(request):
    project = identifier(request['project'])
    expected = request['expectedRevision']
    if expected is not None and (not isinstance(expected, str) or
                                 not re.fullmatch(re.escape(project) + r'\.[1-9][0-9]{0,18}', expected)):
        raise Denied('Invalid revision')
    return project, expected


def unique(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError('Duplicate field')
    return obj


def dispatch(store, principal, request):
    if request.get('resource') != RESOURCE or principal.kind != 'registered':
        raise Denied('Sign in to open Cardboard Studio')
    op = request.get('operation')
    fields = ('resource', 'operation')
    if op == 'project-list':
        exact(request, (*fields, 'after'))
        after = request['after']
        with store.tree(principal) as db:
            rows = db.execute('SELECT * FROM webos_cardboard.list_projects(%s)',
                              (None if after is None else identifier(after),)).fetchall()
        return {'projects': [receipt(row) for row in rows[:64]],
                'next': str(rows[63][0]) if len(rows) > 64 else None}

    fields += ('project', 'expectedRevision')
    if op == 'project-open':
        exact(request, fields)
        with store.tree(principal) as db:
            row = db.execute('SELECT * FROM webos_cardboard.open_project(%s,%s)', identity(request)).fetchone()
        return {**receipt(row), 'data': base64.b64encode(row[5]).decode('ascii')}

    if op == 'project-save':
        exact(request, (*fields, 'title', 'data'))
        project, expected = identity(request)
        encoded = request['data']
        if not isinstance(encoded, str) or not 0 < len(encoded) <= 4 * ((MAX_BYTES + 2) // 3):
            raise Denied('Expected a bounded project')
        try:
            raw = base64.b64decode(encoded, validate=True)
            doc = model.normalize(json.loads(raw.decode('utf-8'), object_pairs_hook=unique))
            body = model.canonical(doc)
        except (ValueError, RecursionError):
            raise Denied('Invalid Cardboard project') from None
        if request['title'] != doc['name'] or len(raw) > MAX_BYTES or len(body) > MAX_BYTES:
            raise Denied('Invalid Cardboard size or name')
        with store.mutation(principal) as db:
            row = db.execute('SELECT * FROM webos_cardboard.save_project(%s,%s,%s,%s)',
                             (project, doc['name'], expected, body)).fetchone()
        return receipt(row)
    raise Denied('Unknown Cardboard operation')
