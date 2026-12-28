"""Owner-only WebOS project operations. All authority stays in the signed gateway."""
import base64
from functools import lru_cache
import hashlib
import json
import os
from pathlib import Path
import tempfile
from uuid import UUID

from webos_storage.http import MAX_FILE_BYTES, ReadResponse
from webos_storage.policy import Denied, exact

# The package contains only the offline model, geometry and rendering modules.
if not (Path(__file__).parent / 'app').is_dir():
    __path__.append(str(Path(__file__).resolve().parents[1]))

from .app import fabrication, model
from .app.bundle import bundle, project_bytes
from .app.examples import EXAMPLES
from .app.plans import plans
from .app.thumbnail import render
from .app.studies import architecture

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


def identity(request, *, optional=False):
    project = identifier(request['project'])
    expected = request['expectedRevision']
    if not (optional and expected is None) and not (
            isinstance(expected, str) and 1 <= len(expected) <= 128 and expected.isprintable()):
        raise Denied('Invalid revision')
    return project, expected


def unique(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError('Duplicate field')
    return obj


def encoded(data):
    return base64.b64encode(data).decode('ascii')


def send(data, token):
    if len(data) > MAX_FILE_BYTES:
        raise ValueError('This download exceeds the WebOS size limit.')
    # Hand off ownership of the descriptor. Gateway closes it on disconnect too.
    with tempfile.TemporaryFile() as stream:
        stream.write(data)
        stream.seek(0)
        return ReadResponse(os.dup(stream.fileno()), len(data), hashlib.sha256(data).hexdigest(),
                            binary=True, revision=token)


@lru_cache(maxsize=1)
def studies():
    # Only immutable application assets are cached across accounts.
    def illustrated(items):
        return [dict(item, preview=encoded(render(item['document']))) for item in items]

    return {'architecture': illustrated(architecture()), 'studies': illustrated(EXAMPLES)}


def edition(db, project, expected, version):
    if version not in ('draft', 'approved', 'history'):
        raise Denied('Unknown edition')
    ordinal, token, approved, raw = db.execute(
        'SELECT * FROM webos_cardboard.edition(%s,%s,%s)', (project, expected, version)).fetchone()
    doc = model.normalize(json.loads(bytes(raw)))
    if token != expected or (approved and model.digest(doc) != approved):
        raise Denied('Edition could not be verified')
    return doc, ordinal


def save(store, principal, request):
    project, expected = identity(request, optional=True)
    data = request['data']
    if not isinstance(data, str) or not 0 < len(data) <= 4 * ((MAX_BYTES + 2) // 3):
        raise Denied('Expected a bounded project')
    try:
        raw = base64.b64decode(data, validate=True)
        doc = model.normalize(json.loads(raw.decode('utf-8'), object_pairs_hook=unique))
        fabrication.check_editable(doc)
        body = model.canonical(doc)
    except (ValueError, RecursionError):
        raise Denied('Invalid Cardboard project') from None
    if request['title'] != doc['name'] or len(raw) > MAX_BYTES or len(body) > MAX_BYTES:
        raise Denied('Invalid Cardboard size or name')
    with store.mutation(principal) as db:
        row = db.execute('SELECT * FROM webos_cardboard.save_project(%s,%s,%s,%s)',
                         (project, doc['name'], expected, body)).fetchone()
    return receipt(row)


def review(db, project, expected):
    current, approved, token, digest = db.execute('SELECT * FROM webos_cardboard.review(%s,%s)',
                                                  (project, expected)).fetchone()
    return dict(ordinal=current, approved=approved, approvedRevision=token, approvedDigest=digest)


def dispatch(store, principal, request):
    if request.get('resource') != RESOURCE or principal.kind != 'registered':
        raise Denied('Sign in to open Cardboard Studio')
    op = request.get('operation')
    fields = ('resource', 'operation')
    if op == 'studies':
        exact(request, fields)
        with store.tree(principal) as db:
            db.execute('SELECT webos_cardboard.admit()')
        return studies()

    if op == 'project-import':
        exact(request, (*fields, 'data'))
        with store.tree(principal) as db:
            db.execute('SELECT webos_cardboard.admit()')
        # Validate a proposed copy with the same limits as Save. No project
        # identity, prior approval, rendered file or archive path is trusted.
        data = request['data']
        if not isinstance(data, str) or not 0 < len(data) <= 4 * ((MAX_BYTES + 2) // 3):
            raise Denied('Expected a bounded import')
        try:
            raw = project_bytes(base64.b64decode(data, validate=True), MAX_BYTES)
            doc = model.normalize(json.loads(raw.decode('utf-8-sig'), object_pairs_hook=unique))
            fabrication.check_editable(doc)
            if len(model.canonical(doc)) > MAX_BYTES:
                raise ValueError('Import too large')
        except (ValueError, RecursionError, OverflowError):
            return {'document': None}
        return {'document': doc}

    if op in ('project-list', 'archived-list'):
        exact(request, (*fields, 'after'))
        after = request['after']
        query = ('SELECT * FROM webos_cardboard.list_projects(%s)' if op == 'project-list'
                 else 'SELECT * FROM webos_cardboard.list_archived(%s)')
        with store.tree(principal) as db:
            rows = db.execute(query, (None if after is None else identifier(after),)).fetchall()
        return {'projects': [receipt(row) for row in rows[:64]],
                'next': str(rows[63][0]) if len(rows) > 64 else None}

    fields += ('project', 'expectedRevision')
    if op == 'project-open':
        exact(request, fields)
        with store.tree(principal) as db:
            row = db.execute('SELECT * FROM webos_cardboard.open_project(%s,%s)',
                             identity(request, optional=True)).fetchone()
        return {**receipt(row), 'data': encoded(row[5])}
    if op == 'project-save':
        exact(request, (*fields, 'title', 'data'))
        return save(store, principal, request)
    if op in ('project-archive', 'project-restore'):
        exact(request, fields)
        with store.mutation(principal) as db:
            db.execute('SELECT webos_cardboard.set_archived(%s,%s,%s)',
                       (*identity(request), op == 'project-archive'))
        return {'archived': op == 'project-archive'}
    if op == 'project-history':
        exact(request, fields)
        with store.tree(principal) as db:
            rows = db.execute('SELECT * FROM webos_cardboard.history(%s,%s)',
                              identity(request, optional=True)).fetchall()
        return {'editions': [dict(ordinal=n, acceptedRevision=token, approvedDigest=digest,
                                   date=when.isoformat(), title=name)
                             for n, token, digest, when, name in rows[:64]],
                'next': rows[63][1] if len(rows) > 64 else None}
    if op == 'project-review':
        exact(request, fields)
        with store.tree(principal) as db:
            return review(db, *identity(request))
    if op == 'project-approve':
        exact(request, fields)
        project, expected = identity(request)
        with store.mutation(principal) as db:
            doc, _ = edition(db, project, expected, 'draft')
            db.execute('SELECT webos_cardboard.approve(%s,%s,%s)', (project, expected, model.digest(doc)))
            return review(db, project, expected)

    fields += ('version',)
    labels = request.get('labels', True)
    if 'labels' in request and (op == 'project-layout' or
                                (op == 'project-export' and request.get('format') in ('pdf', 'ai', 'zip'))):
        if type(labels) is not bool:
            raise Denied('Expected a boolean assembly label choice')
        fields += ('labels',)
    if op == 'project-layout':
        fields += ('bed', 'scores')
    elif op == 'project-export':
        fields += ('format',)
        if request.get('format') in ('ai', 'zip') or (
                request.get('format') == 'pdf' and ('bed' in request or 'scores' in request)):
            fields += ('bed', 'scores')
        if request.get('format') == 'ai':
            fields += ('sheet',)
    elif op != 'project-preview':
        raise Denied('Unknown Cardboard operation')
    exact(request, fields)
    project, expected = identity(request)
    if 'scores' in fields and not isinstance(request['scores'], list):
        raise Denied('Expected an explicit list of score lines')
    version = request['version']
    # Read once, then release the transaction before expensive rendering.
    with store.tree(principal) as db:
        doc, ordinal = edition(db, project, expected, version)
    fabrication.check_capacity(doc)
    if op == 'project-preview':
        return send(render(doc), expected)
    if op == 'project-layout' or request['format'] in ('ai', 'pdf', 'zip'):
        job = fabrication.layout(doc, ordinal, request.get('bed', '24x36'), request.get('scores', []),
                                 labels=labels)
        if op == 'project-layout':
            return job

    fmt = request['format']
    if fmt == 'manifest':
        data = json.dumps(model.manifest(doc, ordinal), indent=2).encode()
    elif fmt == 'pdf':
        data = plans(doc, ordinal, laser=job)
    elif fmt in ('ai', 'zip'):
        if fmt == 'ai':
            number = request['sheet']
            if type(number) is not int or not 1 <= number <= len(job['sheets']):
                raise Denied('Choose an occupied sheet')
            data = fabrication.illustrator(job['sheets'][number - 1], labels=labels)
        else:
            data = bundle(doc, ordinal, version, laser=job)
    else:
        raise Denied('Unknown download format')
    return send(data, expected)
