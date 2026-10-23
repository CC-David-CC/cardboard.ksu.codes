"""Verify the actual HTTPS application with a disposable account and real browser.

The private operator must remove the exact account recorded in public-check.json
using deploy/cleanup_public_probe.py after the check, including on failure.
"""
import io
import json
import os
from pathlib import Path
import re
import secrets
from urllib.parse import urlsplit
import zipfile

import fitz
from playwright.sync_api import sync_playwright, expect

BASE = 'https://cardboard.ksu.codes'
ROOT = Path(__file__).resolve().parents[1]
OUT = Path(os.environ.get('CARDBOARD_PUBLIC_EVIDENCE_DIR', ROOT / '.lab/reports/linux-public-launch'))


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    report = {'status': 'FAIL', 'url': BASE, 'platform': 'Linux', 'checks': []}
    username = 'deploy_' + secrets.token_hex(8)
    password = secrets.token_urlsafe(28)
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True, args=['--enable-webgl', '--use-gl=angle',
                '--use-angle=swiftshader', '--enable-unsafe-swiftshader'])
            page = browser.new_page(viewport={'width': 1440, 'height': 1100}, accept_downloads=True)
            page.set_default_timeout(60000)
            expect.set_options(timeout=60000)
            errors, external = [], []
            page.on('pageerror', lambda e: errors.append(str(e)))
            page.on('request', lambda r: external.append(r.url) if r.url.startswith('http')
                and urlsplit(r.url).netloc != urlsplit(BASE).netloc else None)
            page.goto(BASE + '/')
            expect(page.locator('#example-gallery img[data-ready=true]')).to_have_count(3)
            expect(page.locator('#home-creations')).to_have_attribute('aria-busy', 'false')
            page.screenshot(path=str(OUT / 'public-home.png'), full_page=True)
            page.goto(BASE + '/signup')
            page.get_by_test_id('auth-username').fill(username)
            page.get_by_test_id('auth-password').fill(password)
            report['cleanup_account'] = {'id': None, 'username': username}
            (OUT / 'public-check.json').write_text(json.dumps(report, indent=2))
            with page.expect_response('**/api/auth/signup') as created:
                page.get_by_test_id('auth-submit').click()
            response = created.value
            assert response.status == 201
            expect(page).to_have_url(BASE + '/my-projects')
            account = page.request.get(BASE + '/api/auth/me').json()['user']
            report['cleanup_account'] = {'id': account['id'], 'username': username}
            (OUT / 'public-check.json').write_text(json.dumps(report, indent=2))
            session = next(c for c in page.context.cookies() if c['name'] == 'studio_session')
            assert session['secure'] and session['httpOnly'] and session['sameSite'] == 'Lax'
            report['session_cookie'] = {'secure': True, 'httpOnly': True, 'sameSite': 'Lax'}
            page.goto(BASE + '/new')
            page.get_by_test_id('new-project-name').fill('Deployment verification')
            page.get_by_test_id('create-project').click()
            expect(page.get_by_test_id('render-status')).to_have_text('Ready')
            pid = re.search(r'/projects/([0-9a-f]{32})', page.url).group(1)
            page.get_by_test_id('cell-0-0').click()
            expect(page.get_by_test_id('save-status')).to_have_text('Saved')
            page.reload()
            expect(page.get_by_test_id('cell-0-0')).to_have_attribute('aria-pressed', 'true')
            expect(page.get_by_test_id('render-status')).to_have_text('Ready')
            page.get_by_test_id('approve').click()
            expect(page.get_by_test_id('approval-status')).to_contain_text('Approved')
            page.screenshot(path=str(OUT / 'public-approved-editor.png'), full_page=True)
            project = page.request.get(BASE + '/api/projects/' + pid).json()
            report['approved_sha256'] = project['approved_sha256']
            pdf = page.request.get(BASE + '/api/projects/' + pid + '/plans.pdf?version=approved')
            assert pdf.status == 200 and pdf.body().startswith(b'%PDF')
            (OUT / 'public-plans.pdf').write_bytes(pdf.body())
            document = fitz.open(stream=pdf.body(), filetype='pdf')
            assert any('ACTUAL SIZE' in page.get_text() for page in document)
            for index, pdf_page in enumerate(document):
                pdf_page.get_pixmap(matrix=fitz.Matrix(1, 1)).save(str(OUT / f'public-pdf-{index+1}.png'))
            bundle = page.request.get(BASE + '/api/projects/' + pid + '/bundle.zip?version=approved')
            assert bundle.status == 200
            with zipfile.ZipFile(io.BytesIO(bundle.body())) as archive:
                assert set(archive.namelist()) == {'project.json', 'manifest.json', 'plans.pdf', 'README.txt'}
            (OUT / 'public-approved-bundle.zip').write_bytes(bundle.body())
            blocked = page.request.post(BASE + '/api/projects', headers={'Origin': 'https://unrelated.invalid'}, data=project['document'])
            assert blocked.status == 403
            assert page.request.post(BASE + '/api/auth/logout').status == 200
            assert page.request.get(BASE + '/api/projects').status == 401
            page.goto(BASE + '/catalog')
            expect(page.locator('#catalog-gallery')).to_have_attribute('aria-busy', 'false')
            expect(page.locator('#catalog-gallery')).to_contain_text('by ' + username)
            page.screenshot(path=str(OUT / 'public-catalog.png'), full_page=True)
            assert not errors, errors
            assert not external, external
            report.update(status='PASS', checks=['trusted public HTTPS', 'signup', 'Secure HttpOnly session',
                'save and reload through proxy', 'immutable approval', 'actual PDF and ZIP downloads',
                'foreign-origin write denied', 'logout revocation', 'public attribution'],
                browser_errors=errors, external_requests=external, pdf_pages=len(document))
            browser.close()
    finally:
        (OUT / 'public-check.json').write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
