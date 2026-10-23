"""Build a portable source/data/evidence ZIP with a consistent SQLite snapshot."""
import datetime as dt
from contextlib import closing
import hashlib
import json
from pathlib import Path
import socket
import sqlite3
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[1]


def main():
    with socket.socket() as probe:
        probe.settimeout(1)
        if probe.connect_ex(('127.0.0.1', 8000)) == 0:
            raise SystemExit('Stop the local server before packaging the handoff.')
    output = ROOT/'.handoff'
    output.mkdir(exist_ok=True)
    stamp = dt.datetime.now(dt.timezone.utc).strftime('%Y%m%dT%H%M%SZ')
    archive = output/f'cardboard-studio-linux-{stamp}.zip'
    records = {}
    ignored = {'.handoff', '.venv', 'venv', '__pycache__', '.pytest_cache'}
    with tempfile.TemporaryDirectory(prefix='snapshot-', dir=output) as temporary:
        snapshot = Path(temporary)/'studio.sqlite3'
        database = ROOT/'project-data/studio.sqlite3'
        if not database.is_file():
            raise SystemExit('Missing project-data/studio.sqlite3; check the configured data directory.')
        with closing(sqlite3.connect(database.as_uri()+'?mode=ro', uri=True)) as source:
            with closing(sqlite3.connect(snapshot)) as destination:
                source.backup(destination)
                assert destination.execute('PRAGMA integrity_check').fetchone()[0] == 'ok'
        with zipfile.ZipFile(archive, 'x', compression=zipfile.ZIP_DEFLATED, compresslevel=6) as bundle:
            for path in sorted(ROOT.rglob('*')):
                relative = path.relative_to(ROOT)
                if not path.is_file() or any(p in ignored for p in relative.parts):
                    continue
                if relative.parts[:2] == ('.lab', 'data'):
                    continue
                if relative.as_posix() in {'TRANSFER_MANIFEST.json', 'project-data/studio.sqlite3-wal', 'project-data/studio.sqlite3-shm'}:
                    continue
                content = snapshot if relative.as_posix() == 'project-data/studio.sqlite3' else path
                data = content.read_bytes()
                records[relative.as_posix()] = {'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest()}
                bundle.writestr('cardboard-studio/'+relative.as_posix(), data)
            manifest = {'created_utc': stamp, 'database': 'consistent SQLite backup', 'files': records}
            bundle.writestr('cardboard-studio/TRANSFER_MANIFEST.json', json.dumps(manifest, indent=2)+'\n')
    with zipfile.ZipFile(archive) as bundle:
        assert bundle.testzip() is None
        for name, expected in records.items():
            assert hashlib.sha256(bundle.read('cardboard-studio/'+name)).hexdigest() == expected['sha256']
    checksum = hashlib.sha256(archive.read_bytes()).hexdigest()
    archive.with_suffix('.zip.sha256').write_text(f'{checksum}  {archive.name}\n', encoding='utf-8')
    print(f'PASS: {len(records)} files, consistent database, all ZIP CRCs and member SHA-256 checks verified.')
    print(archive)
    print(f'{archive.stat().st_size:,} bytes | SHA-256 {checksum}')


if __name__ == '__main__':
    main()
