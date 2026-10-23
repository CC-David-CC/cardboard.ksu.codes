"""Check an extracted transfer snapshot before starting or editing the app."""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main():
    path = ROOT/'TRANSFER_MANIFEST.json'
    if not path.is_file():
        raise SystemExit('No transfer manifest. Extract a tools/create_handoff.py archive first.')
    records = json.loads(path.read_text(encoding='utf-8'))['files']
    bad = []
    for name, expected in records.items():
        target = (ROOT/name).resolve()
        if not target.is_relative_to(ROOT.resolve()) or not target.is_file():
            bad.append(name)
            continue
        if target.stat().st_size != expected['bytes'] or hashlib.sha256(target.read_bytes()).hexdigest() != expected['sha256']:
            bad.append(name)
    if bad:
        raise SystemExit('Transfer mismatch: '+', '.join(bad))
    print(f'PASS: {len(records)} transferred files match their sizes and SHA-256 hashes.')


if __name__ == '__main__':
    main()
