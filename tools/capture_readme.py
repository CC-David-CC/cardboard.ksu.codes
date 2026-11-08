"""Capture the real app and a PDF using disposable local accounts and storage."""
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request

import fitz
from playwright.sync_api import sync_playwright, expect

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'docs/screenshots'
OUT.mkdir(parents=True, exist_ok=True)
DATA = ROOT / '.lab/data'
DATA.mkdir(parents=True, exist_ok=True)
with socket.socket() as probe:
    probe.bind(('127.0.0.1', 0))
    port = probe.getsockname()[1]
base = f'http://127.0.0.1:{port}'
with tempfile.TemporaryDirectory(prefix='readme-', dir=DATA) as data:
    with (Path(data) / 'server.log').open('w') as log:
        server = subprocess.Popen(
            [sys.executable, '-m', 'uvicorn', 'app.main:app', '--host', '127.0.0.1', '--port', str(port)],
            cwd=ROOT, env=dict(os.environ, CARDBOARD_DATA_DIR=data), stdout=log, stderr=log)
        try:
            for attempt in range(100):
                try:
                    urllib.request.urlopen(base + '/api/health', timeout=1)
                    break
                except Exception:
                    time.sleep(.2)
            with sync_playwright() as p:
                browser = p.chromium.launch(args=['--enable-webgl', '--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'])
                page = browser.new_page(viewport={'width': 1440, 'height': 1050}, device_scale_factor=1)
                errors = []
                external = []
                page.on('pageerror', lambda error: errors.append(str(error)))
                page.on('request', lambda request: external.append(request.url) if request.url.startswith('http') and not request.url.startswith(base + '/') else None)
                page.goto(base + '/', wait_until='networkidle')
                expect(page.locator('#example-gallery img[data-ready=true]')).to_have_count(3)
                page.screenshot(path=str(OUT / 'gallery.png'), full_page=True)
                response = page.request.post(base + '/api/auth/signup', data={'username': 'StudioDemo', 'password': 'screenshot-demo-only'})
                assert response.status == 201
                created = page.request.post(base + '/api/examples/gable-house/copy')
                assert created.status == 201
                project = created.json()
                pid = project['id']
                page.goto(base + '/projects/' + pid, wait_until='networkidle')
                expect(page.get_by_test_id('render-status')).to_contain_text('Ready')
                # Through-layer is the default: select the final level to show the full house.
                last_layer = max(int(z) for z in project['document']['layers'])
                page.get_by_test_id('layer-number').fill(str(last_layer))
                page.get_by_test_id('layer-number').press('Enter')
                page.wait_for_timeout(500)
                page.screenshot(path=str(OUT / 'workbench.png'), full_page=True)
                page.get_by_test_id('open-explorer').click()
                expect(page.locator('#explorer-render-status')).to_have_text('Ready')
                page.get_by_test_id('layers-all').click()
                page.get_by_test_id('view-iso').click()
                page.wait_for_timeout(400)
                page.get_by_test_id('explorer').screenshot(path=str(OUT / 'explorer.png'))
                page.get_by_test_id('layers-exploded').click()
                page.wait_for_timeout(400)
                page.get_by_test_id('explorer').screenshot(path=str(OUT / 'exploded.png'))
                for view in ['top', 'front', 'right']:
                    page.get_by_test_id('layers-all').click()
                    page.get_by_test_id('view-' + view).click()
                    page.wait_for_timeout(200)
                    page.get_by_test_id('viewer-canvas').screenshot(path=str(OUT / (view + '.png')))
                pdf_response = page.request.get(base + '/api/projects/' + pid + '/plans.pdf')
                assert pdf_response.status == 200
                pdf = fitz.open(stream=pdf_response.body(), filetype='pdf')
                selected = next(i for i, pg in enumerate(pdf) if 'CUT SHEET' in pg.get_text())
                pdf[selected].get_pixmap(matrix=fitz.Matrix(1.5, 1.5)).save(str(OUT / 'cut-sheet.png'))
                assert all(tuple(pg.rect)[2:] == (612.0, 792.0) for pg in pdf)
                assert not errors, errors
                assert not external, external
                browser.close()
                print(json.dumps({'screenshots': str(OUT), 'browser_errors': errors, 'external_requests': external, 'pdf_pages': len(pdf), 'data': 'disposable built-in example only'}))
        finally:
            server.terminate()
            server.wait(timeout=15)
