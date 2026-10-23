from contextlib import asynccontextmanager
import io
import json
import os
import sqlite3
from pathlib import Path
import zipfile

from fastapi import FastAPI, HTTPException, Request, Depends, Query
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles

from .model import manifest, digest
from .plans import plans
from .store import Store, SESSION_SECONDS
from .examples import EXAMPLES
from .previews import cached as cached_preview

@asynccontextmanager
async def lifespan(application):
    application.state.store = Store(application.state.data_directory)
    yield


def create_app(directory=None):
    application = FastAPI(title='Cardboard Studio', version='0.2.0', docs_url=None, redoc_url=None, lifespan=lifespan)
    application.state.data_directory = Path(directory) if directory else DATA
    application.include_router(router)
    application.middleware('http')(local_writes)
    application.add_exception_handler(ValueError, invalid)
    application.mount('/static', StaticFiles(directory=ROOT / 'static'), name='static')
    return application


from fastapi import APIRouter
router = APIRouter()
ROOT = Path(__file__).resolve().parent
DATA = Path(os.environ.get('CARDBOARD_DATA_DIR', ROOT.parent / 'project-data')).resolve()
def database(request: Request):
    return request.app.state.store


def current_user(request: Request, store=Depends(database)):
    user = store.user(request.cookies.get('studio_session'))
    if not user:
        raise HTTPException(401, 'Log in to open your projects.')
    return user


def signed_in(request, response, store, user):
    token = store.session(user['id'], request.cookies.get('studio_session'))
    response.set_cookie('studio_session', token, max_age=SESSION_SECONDS, httponly=True,
                        secure=request.url.scheme == 'https', samesite='lax', path='/')
    return user


@router.get('/api/auth/me')
def me(request: Request, store=Depends(database)):
    return {'user': store.user(request.cookies.get('studio_session'))}


@router.post('/api/auth/signup', status_code=201)
def signup(body: dict, request: Request, response: Response, store=Depends(database)):
    if set(body) != {'username','password'}:
        raise HTTPException(422, 'Expected username and password')
    return signed_in(request, response, store, store.register(body['username'],body['password']))


@router.post('/api/auth/login')
def login(body: dict, request: Request, response: Response, store=Depends(database)):
    if set(body) != {'username','password'}:
        raise HTTPException(422, 'Expected username and password')
    user = store.login(body['username'], body['password'], request.client.host if request.client else 'local')
    return signed_in(request, response, store, user)


@router.post('/api/auth/logout')
def logout(request: Request, response: Response, store=Depends(database)):
    store.logout(request.cookies.get('studio_session'))
    response.delete_cookie('studio_session', path='/', httponly=True, samesite='lax')
    return {'status': 'logged out'}


@router.get('/api/examples')
def examples():
    return EXAMPLES


@router.post('/api/examples/{id}/copy', status_code=201)
def copy_example(id: str, user=Depends(current_user), store=Depends(database)):
    example = next((e for e in EXAMPLES if e['id']==id), None)
    if not example: raise HTTPException(404, 'Unknown example')
    return store.create(example['document'], user['id'])


@router.get('/api/projects')
def library(user=Depends(current_user), store=Depends(database)):
    return store.list(user['id'])


@router.get('/api/catalog')
def catalog(page: int = Query(1, ge=1), page_size: int = Query(12, ge=1, le=48), store=Depends(database)):
    starters = [dict(e, username='Cardboard Studio', kind='example') for e in EXAMPLES]
    items = store.catalog((page - 1) * page_size, page_size)
    return {'starters': starters, 'items': items, 'total': store.catalog_count(), 'page': page, 'page_size': page_size}


@router.get('/api/catalog/{id}/preview.png')
def project_preview(id: str, request: Request, store=Depends(database)):
    project = store.read(id)
    tag = '"' + digest(project['document']) + '"'
    if request.headers.get('if-none-match') == tag:
        return Response(status_code=304, headers={'ETag': tag})
    return FileResponse(cached_preview(store.directory, project['document']), media_type='image/png', headers={'ETag': tag})


@router.post('/api/catalog/{id}/copy', status_code=201)
def copy_catalog(id: str, user=Depends(current_user), store=Depends(database)):
    return store.create(store.read(id)['document'], user['id'])


@router.delete('/api/projects/{id}')
def hide_project(id: str, user=Depends(current_user), store=Depends(database)):
    store.hide(id, user['id'])
    return {'status': 'removed from My projects'}


async def local_writes(request: Request, call_next):
    if request.method in ('POST', 'PUT', 'DELETE', 'PATCH'):
        origin = request.headers.get('origin')
        if origin and origin != str(request.base_url).rstrip('/'):
            return JSONResponse({'detail': 'Foreign Origin writes are forbidden'}, status_code=403)
    response = await call_next(request)
    if request.url.path.startswith('/api/'):
        response.headers['Cache-Control'] = 'public, max-age=0, must-revalidate' if request.url.path.endswith('/preview.png') else 'no-store'
    response.headers['X-Content-Type-Options'] = 'nosniff'
    response.headers['Referrer-Policy'] = 'same-origin'
    response.headers['Content-Security-Policy'] = "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; connect-src 'self'; object-src 'none'; frame-ancestors 'none'"
    return response


async def invalid(request, exc):
    return JSONResponse({'detail': str(exc)}, status_code=422)


@router.get('/api/health')
def health(store=Depends(database)):
    try:
        # An empty write transaction checks SQLite/WAL permissions without
        # changing accounts or projects, then releases the lock immediately.
        with store.connection(write=True):
            pass
    except sqlite3.Error as error:
        raise HTTPException(503, 'Project storage is not writable') from error
    return {'status': 'ok'}


@router.post('/api/projects', status_code=201)
def create(doc: dict, user=Depends(current_user), store=Depends(database)):
    return store.create(doc, user['id'])


@router.get('/api/projects/{id}')
def get(id: str, user=Depends(current_user), store=Depends(database)):
    return store.envelope(store.read(id, user['id']))


@router.put('/api/projects/{id}')
def update(id: str, body: dict, user=Depends(current_user), store=Depends(database)):
    if set(body) != {'expected_revision', 'document'}:
        raise HTTPException(422, 'Expected expected_revision and document')
    project = store.update(id, body['expected_revision'], body['document'], owner_id=user['id'])
    cached_preview(store.directory, project['document'])
    return project


@router.post('/api/projects/{id}/approve')
def approve(id: str, body: dict, user=Depends(current_user), store=Depends(database)):
    if set(body) != {'expected_revision'}:
        raise HTTPException(422, 'Expected expected_revision')
    return store.update(id, body['expected_revision'], approve=True, owner_id=user['id'])


@router.get('/api/projects/{id}/manifest.json')
def get_manifest(id: str, version: str = 'draft', user=Depends(current_user), store=Depends(database)):
    doc, rev = store.selected(id, version, user['id'])
    return manifest(doc, rev)


@router.get('/api/projects/{id}/plans.pdf')
def get_pdf(id: str, version: str = 'draft', user=Depends(current_user), store=Depends(database)):
    doc, rev = store.selected(id, version, user['id'])
    return Response(plans(doc, rev), media_type='application/pdf', headers={'Content-Disposition': f'attachment; filename="plans-r{rev}.pdf"'})


@router.get('/api/projects/{id}/bundle.zip')
def bundle(id: str, version: str = 'draft', user=Depends(current_user), store=Depends(database)):
    doc, rev = store.selected(id, version, user['id'])
    out = io.BytesIO()
    content = {
        'project.json': json.dumps(doc, ensure_ascii=False, indent=2).encode(),
        'manifest.json': json.dumps(manifest(doc, rev), indent=2).encode(),
        'plans.pdf': plans(doc, rev),
        'README.txt': f'Cardboard Studio - {doc["name"]}\nRevision {rev} ({version})\nPrint cut sheets at 100% / Actual Size; disable Fit to Page.\nMeasure the 1-inch calibration square. Identical layers share one template: print the listed number of copies for its listed levels. Print each oversized poster section that many times. Assembly pages are NOT TO SCALE.\nPreserve air gaps. Edge-connected cells on each layer form one cardboard piece. Cut only exterior and hole outlines. Large pieces use joined paper sections, never smaller cardboard squares. Unsupported pieces require human fixtures/connections.\nStructural stability is not assessed. No kerf compensation.\n'.encode(),
    }
    with zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED) as z:
        for name, data in content.items():
            info = zipfile.ZipInfo(name, date_time=(2026, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            z.writestr(info, data)
    return Response(out.getvalue(), media_type='application/zip', headers={'Content-Disposition': f'attachment; filename="bundle-r{rev}.zip"'})


@router.get('/signup')
@router.get('/login')
@router.get('/new')
@router.get('/my-projects')
@router.get('/catalog')
@router.get('/')
@router.get('/projects/{id}')
def index():
    return FileResponse(ROOT / 'static' / 'index.html')


app = create_app()
