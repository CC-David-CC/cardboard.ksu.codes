"""Black-box fixtures: tests never import production code."""
import json
import os
from pathlib import Path

import httpx
import pytest
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
FIXTURES = ROOT / "acceptance" / "fixtures"

@pytest.fixture(scope="session")
def base_url():
    base = os.environ.get("CARDBOARD_BASE_URL")
    assert base and base.startswith("http://127.0.0.1:"), "Use tools/verify.py for isolated local server"
    return base.rstrip("/")

@pytest.fixture(scope="session")
def evidence_dir():
    p = Path(os.environ["CARDBOARD_EVIDENCE_DIR"])
    p.mkdir(parents=True, exist_ok=True)
    (p / "screenshots").mkdir(exist_ok=True)
    (p / "pdf-pages").mkdir(exist_ok=True)
    return p

@pytest.fixture(scope="session")
def api(base_url):
    with httpx.Client(base_url=base_url, timeout=30.0, follow_redirects=False) as client:
        r=client.post('/api/auth/signup',json={'username':'acceptance','password':'acceptance-test-only-password'})
        assert r.status_code==201,r.text
        yield client

@pytest.fixture
def fixture_data():
    def load(name):
        return json.loads((FIXTURES / name).read_text(encoding="utf-8"))
    return load

@pytest.fixture
def create_project(api):
    def make(doc):
        r = api.post("/api/projects", json=doc)
        assert r.status_code == 201, (r.status_code, r.text)
        v = r.json()
        assert isinstance(v.get("id"),str) and v.get("revision")==1
        return v
    return make

@pytest.fixture(scope="session")
def browser():
    with sync_playwright() as playwright:
        b = playwright.chromium.launch(headless=True, args=[
            "--enable-webgl", "--use-gl=angle", "--use-angle=swiftshader",
            "--enable-unsafe-swiftshader", "--window-size=1365,900",
        ])
        yield b
        b.close()

@pytest.fixture
def page(browser,api,base_url):
    context = browser.new_context(viewport={"width": 1365,"height":900}, device_scale_factor=1, accept_downloads=True)
    context.add_cookies([{'name':c.name,'value':c.value,'url':base_url,'httpOnly':True,'sameSite':'Lax'} for c in api.cookies.jar])
    p = context.new_page()
    p.set_default_timeout(12000)
    yield p
    context.close()
