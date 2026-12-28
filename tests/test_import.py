"""Check kit extraction without touching a project store or a filesystem path."""
from io import BytesIO
from zipfile import ZIP_BZIP2, ZIP_DEFLATED, ZIP_STORED, ZipFile

import pytest

from app.bundle import project_bytes


def archive(*entries, method=ZIP_DEFLATED):
    buffer = BytesIO()
    with ZipFile(buffer, 'w', method) as z:
        for name, value in entries:
            z.writestr(name, value)
    return buffer.getvalue()


@pytest.mark.parametrize('method', [ZIP_DEFLATED, ZIP_STORED])
def test_only_design_is_read(method):
    doc = b'{"name":"Bridge"}'
    assert project_bytes(doc, 512) == doc
    kit = archive(('project.json', doc), ('../other', b'x'), ('plans.pdf', b'ignored'), method=method)
    assert project_bytes(kit, 1024) == doc


@pytest.mark.parametrize('data', [
    b'', b'PK', archive(('manifest.json', b'{}')), archive(('nested/project.json', b'{}')),
    archive(('project.json', b'')), archive(('project.json', b'A' * 5000)),
    archive(('project.json', b'{}'), method=ZIP_BZIP2), b'{} ' * 1500,
    archive(('project.json', b'{}'), method=ZIP_STORED).replace(b'{}', b'[]'),
])
def test_incomplete_unsupported_damaged_or_oversized(data):
    with pytest.raises(ValueError):
        project_bytes(data, 1024)


def test_ambiguous_source():
    with pytest.warns(UserWarning, match='Duplicate name'):
        kit = archive(('project.json', b'{}'), ('project.json', b'[]'))
    with pytest.raises(ValueError):
        project_bytes(kit, 1024)
