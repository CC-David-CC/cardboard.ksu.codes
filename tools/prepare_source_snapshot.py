"""Prepare a source-only transfer while Git/SSH access is unavailable."""
from pathlib import Path
import hashlib,json,zipfile
ROOT=Path(__file__).resolve().parents[1]
out=ROOT/'.handoff/cardboard.ksu.codes-source.zip';out.parent.mkdir(exist_ok=True)
files=[]
for folder in ['app','acceptance','tests','docs','tools','.lab/contract-history','.lab/reports/catalog-update','.lab/reports/20261023T025854Z']:
    for p in (ROOT/folder).rglob('*'):
        if p.is_file() and '__pycache__' not in p.parts and p.suffix not in ('.pyc','.log'):
            files.append(p)
files.extend(p for p in ROOT.iterdir() if p.is_file() and p.suffix in ('.md','.txt','.ini'))
files.append(ROOT/'.gitignore')
manifest={str(p.relative_to(ROOT)).replace(chr(92),'/'):hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(set(files))}
with zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED) as z:
    for name in manifest:z.write(ROOT/name,name)
    z.writestr('SOURCE_MANIFEST.json',json.dumps(manifest,indent=2))
print(str(out));print('SHA256',hashlib.sha256(out.read_bytes()).hexdigest());print(len(manifest),'files; accounts, sessions, SQLite and runtime caches excluded')
