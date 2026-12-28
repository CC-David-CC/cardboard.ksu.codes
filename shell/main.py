"""Stateless Cardboard entry point. Only WebOS handles identity and saved work."""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PAGE = (ROOT / ('maintenance.html' if os.environ.get('CARDBOARD_MAINTENANCE') == '1' else 'index.html')).read_bytes()
STYLE = (ROOT / 'shell.css').read_bytes()
HEADERS = [
    (b'cache-control', b'no-store'),
    (b'x-content-type-options', b'nosniff'),
    (b'cross-origin-opener-policy', b'same-origin'),
    (b'cross-origin-embedder-policy', b'require-corp'),
    (b'referrer-policy', b'no-referrer'),
    (b'permissions-policy', b'cross-origin-isolated=(self "https://ksu.codes"), fullscreen=(self "https://ksu.codes")'),
]


async def app(scope, receive, send):
    if scope['type'] == 'lifespan':
        while True:
            event = await receive()
            if event['type'] == 'lifespan.startup':
                await send({'type': 'lifespan.startup.complete'})
            if event['type'] == 'lifespan.shutdown':
                await send({'type': 'lifespan.shutdown.complete'})
                return
    if scope['type'] != 'http':
        return
    path, method = scope['path'], scope['method']
    status, kind, data = 404, b'text/plain', b'Not found'
    if method in ('GET', 'HEAD'):
        if path in ('/', '/index.html', '/workshop', '/workshop/', '/login', '/signup', '/my-projects', '/new', '/catalog'):
            status, kind, data = 200, b'text/html', PAGE
        elif path == '/shell.css':
            status, kind, data = 200, b'text/css', STYLE
        elif path in ('/api/health', '/healthz'):
            status, kind, data = 200, b'application/json', b'{"status":"ok"}'
    headers = [*HEADERS, (b'content-type', kind + b'; charset=utf-8'),
               (b'content-length', str(len(data)).encode('ascii'))]
    await send({'type': 'http.response.start', 'status': status, 'headers': headers})
    await send({'type': 'http.response.body', 'body': b'' if method == 'HEAD' else data})
