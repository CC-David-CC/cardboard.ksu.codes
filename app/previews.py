"""Standalone preview cache."""
import os
import tempfile
from .model import digest
from .thumbnail import render


def cached(directory,doc):
    folder=directory/'previews';folder.mkdir(exist_ok=True)
    target=folder/(digest(doc)+'.png')
    if not target.exists():
        data=render(doc)
        fd,name=tempfile.mkstemp(dir=folder,suffix='.tmp')
        try:
            with os.fdopen(fd,'wb') as f: f.write(data)
            os.replace(name,target)
        finally:
            if os.path.exists(name): os.unlink(name)
    return target
