"""Consistent plans and assembly pack from a single accepted document."""
import io
import json
import zipfile
from .model import manifest
from .plans import plans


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
