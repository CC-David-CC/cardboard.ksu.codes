"""Real-time Linux Chromium proof of autosave timing against an isolated database."""
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
OUT = Path(os.environ.get('CARDBOARD_AUTOSAVE_EVIDENCE_DIR', ROOT / '.lab/reports/autosave'))


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    (ROOT / '.lab/data').mkdir(parents=True, exist_ok=True)
    with socket.socket() as sock:
        sock.bind(('127.0.0.1', 0))
        port = sock.getsockname()[1]
    base = f'http://127.0.0.1:{port}'
    facts = {'status': 'FAIL', 'real_time_seconds': True, 'put_seconds': []}
    try:
        with tempfile.TemporaryDirectory(dir=ROOT / '.lab/data', prefix='autosave-') as data:
            env = dict(os.environ, CARDBOARD_DATA_DIR=data)
            with (OUT / 'server.log').open('w') as log:
                server = subprocess.Popen([sys.executable, '-m', 'uvicorn', 'app.main:app', '--host',
                                           '127.0.0.1', '--port', str(port)], cwd=ROOT, env=env,
                                          stdout=log, stderr=log)
                try:
                    for _ in range(120):
                        try:
                            with urllib.request.urlopen(base + '/api/health', timeout=1):
                                break
                        except Exception:
                            time.sleep(.25)
                    with sync_playwright() as playwright:
                        browser = playwright.chromium.launch(args=['--enable-webgl', '--use-gl=angle',
                            '--use-angle=swiftshader', '--enable-unsafe-swiftshader'])
                        page = browser.new_page(viewport={'width': 1440, 'height': 1100})
                        page.set_default_timeout(45000)
                        expect.set_options(timeout=45000)
                        errors = []
                        page.on('pageerror', lambda error: errors.append(str(error)))
                        assert page.request.post(base + '/api/auth/signup', data={
                            'username': 'AutosaveProof', 'password': 'isolated-proof-password'}).status == 201
                        document = {'name': 'Autosave timing study', 'tile_size_um': 12700,
                            'thickness_um': 3000, 'width_cells': 16, 'depth_cells': 20, 'layers': {}}
                        created = page.request.post(base + '/api/projects', data=document)
                        assert created.status == 201
                        pid = created.json()['id']
                        endpoint = base + '/api/projects/' + pid
                        page.goto(base + '/projects/' + pid)
                        expect(page.get_by_test_id('render-status')).to_have_text('Ready')
                        status = page.get_by_test_id('save-status')
                        countdown = page.get_by_test_id('save-countdown')
                        expect(countdown).to_be_hidden()
                        pending = []
                        started = time.monotonic()

                        def route_save(route):
                            if route.request.method != 'PUT':
                                route.continue_()
                                return
                            facts['put_seconds'].append(round(time.monotonic() - started, 3))
                            if len(facts['put_seconds']) == 1:
                                pending.append((route, route.fetch()))
                            else:
                                route.continue_()

                        page.route(endpoint, route_save)
                        page.get_by_test_id('cell-0-0').click()
                        expect(status).to_have_text('Unsaved changes')
                        expect(countdown).to_have_text('Autosave in 30s')
                        page.screenshot(path=str(OUT / '01-countdown.png'), full_page=True)
                        page.wait_for_timeout(25000)
                        assert not facts['put_seconds'], 'Saved before the 30-second interval'
                        cell = page.get_by_test_id('cell-1-0').bounding_box()
                        page.mouse.move(cell['x'] + cell['width']/2, cell['y'] + cell['height']/2)
                        page.mouse.down()
                        page.wait_for_timeout(7000)
                        assert not facts['put_seconds'], 'Saved during an active drawing stroke'
                        expect(countdown).to_have_text('Waiting for editing to pause…')
                        page.screenshot(path=str(OUT / '02-waiting-for-pause.png'), full_page=True)
                        released = time.monotonic()
                        page.mouse.up()
                        page.wait_for_timeout(1000)
                        assert not facts['put_seconds'], 'Did not debounce after the stroke ended'
                        expect(status).to_have_text('Saving…')
                        assert time.monotonic() - released >= 2
                        page.screenshot(path=str(OUT / '03-saving.png'), full_page=True)
                        # Edit while the first response is held; the next save must wait 30s.
                        page.get_by_test_id('cell-2-0').click()
                        pending[0][0].fulfill(response=pending[0][1])
                        expect(status).to_have_text('Unsaved changes')
                        expect(countdown).to_have_text('Autosave in 30s')
                        page.wait_for_timeout(28000)
                        assert len(facts['put_seconds']) == 1, 'In-flight edit bypassed throttle'
                        expect(status).to_have_text('Saved')
                        assert len(facts['put_seconds']) == 2
                        assert facts['put_seconds'][1] - facts['put_seconds'][0] >= 30
                        assert page.request.get(endpoint).json()['document']['layers']['0'] == [[0, 0], [1, 0], [2, 0]]
                        expect(countdown).to_have_text('Next save check in 30s')
                        page.screenshot(path=str(OUT / '04-saved-countdown.png'), full_page=True)
                        expect(countdown).to_be_hidden(timeout=35000)
                        expect(status).to_have_text('Saved')
                        page.wait_for_timeout(2000)
                        assert len(facts['put_seconds']) == 2, 'Clean document was saved again'
                        page.screenshot(path=str(OUT / '05-saved-idle.png'), full_page=True)
                        page.get_by_test_id('cell-3-0').click()
                        expect(countdown).to_have_text('Autosave in 30s')
                        page.get_by_test_id('cell-3-0').focus()
                        page.keyboard.press('Control+s')
                        expect(status).to_have_text('Saved')
                        assert len(facts['put_seconds']) == 3
                        assert page.request.get(endpoint).json()['document']['layers']['0'][-1] == [3, 0]
                        assert not errors, errors
                        facts.update(status='PASS', active_stroke_deferred=True, idle_debounce_seconds=2,
                            inflight_edit_throttled_and_preserved=True, clean_timer_stops=True,
                            new_edit_restarts_countdown=True, explicit_save_flushes=True, browser_errors=errors)
                        browser.close()
                finally:
                    server.terminate()
                    server.wait(timeout=20)
    finally:
        (OUT / 'receipt.json').write_text(json.dumps(facts, indent=2) + '\n')
    print(json.dumps(facts))


if __name__ == '__main__':
    main()
