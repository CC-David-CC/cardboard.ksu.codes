"""Prepare a narrow managed-hosting adapter without editing live configuration.

Run on Linux: python deploy/prepare_hosting.py HOSTING_ROOT OUTPUT_DIRECTORY
The resulting files still require the controller lock, backup and activation gates.
"""
import hashlib
import importlib.util
import json
from pathlib import Path
import sys
import tomllib


def replace_once(source, old, new):
    if source.count(old) != 1:
        raise RuntimeError('Hosting controller changed; review patch context: ' + old[:90])
    return source.replace(old, new, 1)


def prepare(host, output):
    output.mkdir(parents=True, exist_ok=False)
    originals = {name: (host / 'ops' / name).read_bytes()
                 for name in ['common.py', 'webctl.py', 'production-smoke.py']}
    common = originals['common.py'].decode()
    common = replace_once(common, "    seen = {k: set()", "    seen = {k: set()")
    common = replace_once(common, "        for k in seen:\n", "        if 'cardboard_studio' in s and (type(s['cardboard_studio']) is not bool or s['domain'] != 'cardboard.ksu.codes'):\n            raise ValueError('cardboard_studio must be a boolean on its exact hostname')\n        for k in seen:\n")
    common = replace_once(common, "        lines.append('')\n    return '\\n'.join(lines)", "        if 'cardboard_studio' in s: lines.append('cardboard_studio = '+str(s['cardboard_studio']).lower())\n        lines.append('')\n    return '\\n'.join(lines)")
    common = replace_once(common, 'def unit(s):\n', "def unit(s):\n    if s.get('cardboard_studio'):\n        from cardboard_hosting import unit as cardboard_unit\n        return cardboard_unit(s)\n")
    common = replace_once(common, "        upstream = [f", "        if s.get('cardboard_studio'):\n            from cardboard_hosting import caddy_lines\n            lines += caddy_lines(s)\n        upstream = [f")
    webctl = originals['webctl.py'].decode()
    webctl = replace_once(webctl, "def request(s,path='/healthz',port=None):\n", "def request(s,path='/healthz',port=None):\n    if s.get('cardboard_studio'):\n        from cardboard_hosting import request as cardboard_request\n        return cardboard_request(s,path,port)\n")
    webctl = replace_once(webctl, 'def deploy(s):\n', "def deploy(s):\n    if s.get('cardboard_studio'):\n        from cardboard_hosting import deploy as cardboard_deploy\n        return cardboard_deploy(s,sys.modules[__name__])\n")
    smoke = originals['production-smoke.py'].decode()
    smoke = replace_once(smoke, "    try:\n        path='/static/style.css?acceptance=1'", "    try:\n        if s.get('cardboard_studio'):\n            from cardboard_hosting import smoke as cardboard_smoke\n            out['sites'][d]=cardboard_smoke(s,fetch)\n            print(d,'PASS',flush=True)\n            continue\n        path='/static/style.css?acceptance=1'")
    proposed = {'common.py': common, 'webctl.py': webctl, 'production-smoke.py': smoke,
                'cardboard_hosting.py': Path(__file__).with_name('cardboard_hosting.py').read_text()}
    for name, source in proposed.items():
        compile(source, name, 'exec')
        (output / name).write_text(source)
    def module(name, path):
        spec = importlib.util.spec_from_file_location(name, path)
        result = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(result)
        return result
    before = module('before_common', host / 'ops/common.py')
    after = module('common', output / 'common.py')
    sys.modules['common'] = after
    sys.path.insert(0, str(output))
    data = tomllib.loads((host / 'sites.toml').read_text())
    for mode in ['prepare', 'production']:
        assert before.caddy(data, mode) == after.caddy(data, mode)
    for site in data['sites']:
        assert before.unit(site) == after.unit(site)
    assert before.dump(data) == after.dump(data)
    site = dict(domain='cardboard.ksu.codes', slug='cardboard-ksu-codes',
        port=8019, service='web-cardboard-ksu-codes.service', user='site-cardboard-ksu-codes',
        workers=1, enabled=True, theme='Cardboard Studio', description='Layered cardboard design workshop',
        accent='#244b43', cardboard_studio=True)
    from copy import deepcopy
    added = deepcopy(data)
    added['sites'].append(site)
    after.validate(added)
    assert tomllib.loads(after.dump(added)) == added
    assert 'StateDirectory=cardboard-studio' in after.unit(site)
    assert 'ReadWritePaths=/var/lib/cardboard-studio' in after.unit(site)
    assert 'form-action' in after.caddy(added, 'production')
    bad = deepcopy(added)
    bad['sites'][-1]['domain'] = 'wrong.example.com'
    try:
        after.validate(bad)
    except ValueError:
        pass
    else:
        raise AssertionError('Hosting profile accepted another hostname')
    result = {'status': 'PASS', 'existing_sites_unchanged': len(data['sites']),
        'baseline': {name: hashlib.sha256(raw).hexdigest() for name, raw in originals.items()},
        'manifest_sha256': hashlib.sha256((host / 'sites.toml').read_bytes()).hexdigest(),
        'proposed': {name: hashlib.sha256((output / name).read_bytes()).hexdigest() for name in proposed},
        'profile': site}
    (output / 'preparation.json').write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    prepare(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve())
