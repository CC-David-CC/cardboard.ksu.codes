"""Explicit maintenance command: bake public example PNGs with real Chromium.

Run a local server first, then python tools/build_example_previews.py.
This is never run by the server or by ordinary home-page visitors.
"""
import argparse
import base64
import hashlib
import json
from pathlib import Path
from urllib.parse import urlparse

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base-url', default='http://127.0.0.1:8000')
    args = parser.parse_args()
    base = args.base_url.rstrip('/')
    if urlparse(base).hostname not in ('127.0.0.1', 'localhost'):
        parser.error('Use a local Cardboard Studio server.')
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True, args=[
            '--enable-webgl', '--use-gl=angle', '--use-angle=swiftshader',
            '--enable-unsafe-swiftshader',
        ])
        page = browser.new_page()
        page.goto(base+'/api/health')
        results = page.evaluate("""async () => {
            const {thumbnails} = await import('/static/gallery.js');
            const examples = await (await fetch('/api/examples')).json();
            const items = examples.map(e => ({image:new Image(720,480),document:e.document}));
            await thumbnails(items);
            return examples.map((e,i) => ({id:e.id,document:e.document,png:items[i].image.src}));
        }""")
        browser.close()
    output = ROOT/'app/static/previews'
    output.mkdir(parents=True, exist_ok=True)
    index = {}
    for result in results:
        identifier = result['id']
        if not identifier or any(c not in 'abcdefghijklmnopqrstuvwxyz-' for c in identifier):
            raise ValueError('Invalid public example identifier')
        data = base64.b64decode(result['png'].split(',', 1)[1], validate=True)
        assert data.startswith(b'\x89PNG\r\n\x1a\n')
        (output/(identifier+'.png')).write_bytes(data)
        canonical = json.dumps(result['document'], sort_keys=True, ensure_ascii=False, separators=(',', ':')).encode()
        index[identifier] = {'document_sha256': hashlib.sha256(canonical).hexdigest(),
                             'png_sha256': hashlib.sha256(data).hexdigest(),
                             'width': 720, 'height': 480}
        print(f'{identifier}.png: {len(data):,} bytes')
    (output/'index.json').write_text(json.dumps(index, indent=2)+'\n', encoding='utf-8')


if __name__ == '__main__':
    main()
