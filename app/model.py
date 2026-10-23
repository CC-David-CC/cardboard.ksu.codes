"""Canonical physical model. Measurements and bounds never use floating point."""
import hashlib
import json
import re

from .pieces import pieces, layer_templates

LIMIT = 304800
FIELDS = {'name', 'tile_size_um', 'thickness_um', 'width_cells', 'depth_cells', 'layers'}


def normalize(doc):
    if not isinstance(doc, dict) or set(doc) != FIELDS:
        raise ValueError('Document must contain exactly the six documented fields')
    if not isinstance(doc['name'], str) or not 1 <= len(doc['name'].strip()) <= 100:
        raise ValueError('Name must contain 1 to 100 characters')
    if any(ord(c) < 32 for c in doc['name']) or '<' in doc['name'] or '>' in doc['name']:
        raise ValueError('Name must be plain text')
    for k in ('tile_size_um', 'thickness_um', 'width_cells', 'depth_cells'):
        if type(doc[k]) is not int or doc[k] <= 0:
            raise ValueError(f'{k} must be a positive integer')
    size, thick = doc['tile_size_um'], doc['thickness_um']
    if not 6350 <= size <= LIMIT:
        raise ValueError('Tile side must be between 6350 and 304800 micrometers')
    if size * doc['width_cells'] > LIMIT or size * doc['depth_cells'] > LIMIT:
        raise ValueError('Footprint exceeds the 12-inch envelope')
    if not isinstance(doc['layers'], dict):
        raise ValueError('Layers must be an object')
    layers = {}
    for z, cells in doc['layers'].items():
        if not isinstance(z, str) or not re.fullmatch(r'0|[1-9][0-9]*', z) or len(z) > 6:
            raise ValueError('Layer keys must be canonical nonnegative integer strings')
        if (int(z) + 1) * thick > LIMIT:
            raise ValueError(f'Layer {z} exceeds the 12-inch height limit')
        if not isinstance(cells, list):
            raise ValueError('Cells must be arrays')
        seen = set()
        for cell in cells:
            if not isinstance(cell, list) or len(cell) != 2 or any(type(v) is not int for v in cell):
                raise ValueError('Each cell must be a pair of integers; booleans are invalid')
            x, y = cell
            if not (0 <= x < doc['width_cells'] and 0 <= y < doc['depth_cells']):
                raise ValueError('Cell is outside the footprint')
            if (x, y) in seen:
                raise ValueError('Duplicate cell')
            seen.add((x, y))
        if seen:
            layers[z] = [list(c) for c in sorted(seen, key=lambda c: (c[1], c[0]))]
    return {**doc, 'name': doc['name'].strip(), 'layers': dict(sorted(layers.items(), key=lambda p: int(p[0])))}


def canonical(doc):
    return json.dumps(doc, sort_keys=True, ensure_ascii=False, separators=(',', ':')).encode('utf-8')


def digest(doc):
    return hashlib.sha256(canonical(doc)).hexdigest()


def tiles(doc):
    """One traversal for manifest, cut inventory and assembly drawings."""
    for z, cells in doc['layers'].items():
        for x, y in cells:
            yield x, y, int(z)


def manifest(doc, revision):
    cut_pieces = pieces(doc)
    templates = layer_templates(doc, cut_pieces)
    by_layer_pieces = {z: sum(p['layer']==int(z) for p in cut_pieces) for z in doc['layers']}
    return {
        'source_revision': revision, 'source_sha256': digest(doc),
        'total_tiles': sum(1 for _ in tiles(doc)),
        'bounding_height_um': (max(map(int, doc['layers'])) + 1) * doc['thickness_um'] if doc['layers'] else 0,
        'footprint_width_um': doc['width_cells'] * doc['tile_size_um'],
        'footprint_depth_um': doc['depth_cells'] * doc['tile_size_um'],
        'tile_size_um': doc['tile_size_um'], 'thickness_um': doc['thickness_um'],
        'by_layer': {z: len(c) for z, c in doc['layers'].items()},
        'fabrication': 'connected-layer-pieces-v1',
        'total_pieces': len(cut_pieces), 'by_layer_pieces': by_layer_pieces,
        'pieces': cut_pieces,
        'cut_template_format': 'identical-layer-patterns-v1',
        'total_cut_templates': len(templates), 'cut_templates': templates,
    }
