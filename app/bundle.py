"""Consistent plans and assembly pack from a single accepted document."""
import io
import json
import zipfile
import zlib
from .model import manifest
from .plans import plans


def project_bytes(data, limit):
    """Read only the model from a Cardboard kit. Never extract any files."""
    if not data or len(data) > limit:
        raise ValueError('Invalid project size')
    if not data.startswith(b'PK'):
        return data
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as kit:
            sources = [entry for entry in kit.infolist() if entry.orig_filename == 'project.json']
            if len(sources) != 1:
                raise ValueError('Expected one project.json')
            source = sources[0]
            if (not 0 < source.file_size <= limit or source.flag_bits & 1 or
                    source.compress_type not in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED)):
                raise ValueError('Unsupported project entry')
            with kit.open(source) as stream:
                raw = stream.read(limit + 1)
            if len(raw) != source.file_size:
                raise ValueError('Incomplete project')
            return raw
    except (zipfile.BadZipFile, NotImplementedError, EOFError, OSError, RuntimeError, zlib.error):
        raise ValueError('Damaged Cardboard kit') from None


def bundle(doc, rev, version, *, laser=None):
    out = io.BytesIO()
    content = {
        'project.json': json.dumps(doc, ensure_ascii=False, indent=2).encode(),
        'manifest.json': json.dumps(manifest(doc, rev), indent=2).encode(),
        'plans.pdf': plans(doc, rev, laser=laser),
        'README.txt': f'Cardboard Studio - {doc["name"]}\nRevision {rev} ({version})\nPrint cut sheets at 100% / Actual Size; disable Fit to Page.\nMeasure the 1-inch calibration square. Identical layers share one template: print the listed number of copies for its listed levels. Print each oversized poster section that many times. Assembly pages are NOT TO SCALE.\nPreserve air gaps. Edge-connected cells on each layer form one cardboard piece. Cut only exterior and hole outlines. Large pieces use joined paper sections, never smaller cardboard squares. Unsupported pieces require human fixtures/connections.\nStructural stability is not assessed. No kerf compensation.\n'.encode(),
    }
    if laser is not None:
        from .fabrication import add_sheets
        add_sheets(content, laser)
    with zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED) as z:
        for name, data in content.items():
            info = zipfile.ZipInfo(name, date_time=(2026, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            z.writestr(info, data)
    return out.getvalue()
