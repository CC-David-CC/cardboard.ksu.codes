"""Font-independent assembly marks, derived solely from the accepted cells.

Coordinates are integer micrometres. One run of consecutive occupied cells
provides a guaranteed clear strip, even on hollow or deeply concave parts.
"""
from .pieces import components

# A small single-stroke alphabet on a 4 x 8 grid. Each pair is one vertex.
# Open strokes stay editable without installed fonts or filled glyphs.
GLYPHS = {
    "L": ("00 08 48",),
    "P": ("08 00 30 41 43 34 04",),
    "-": ("04 44",),
    "0": ("10 30 41 47 38 18 07 01 10",),
    "1": ("02 20 28", "08 48"),
    "2": ("01 10 30 41 43 07 08 48",),
    "3": ("00 30 41 43 34 14", "34 45 47 38 08"),
    "4": ("36 06 05 30 38", "36 46"),
    "5": ("40 00 04 34 45 47 38 18 07",),
    "6": ("40 20 02 07 18 38 47 45 34 04",),
    "7": ("00 40 16 18",),
    "8": ("14 03 01 10 30 41 43 34 14 05 07 18 38 47 45 34",),
    "9": ("08 28 46 41 30 10 01 03 14 44",),
}
STROKE_UM = 150
INSET = 650
MAX_UNIT = 450  # 3.6 mm capitals


def strips(cells, blocked):
    """Yield horizontal and vertical strips split at any selected score."""
    for vertical in (False, True):
        dx, dy = int(not vertical), int(vertical)
        for x, y in sorted(cells, key=lambda p: (p[1], p[0])):
            if (x-dx, y-dy) in cells and (x, y, vertical) not in blocked:
                continue
            n = 1
            while ((x+n*dx, y+n*dy) in cells
                   and (x+n*dx, y+n*dy, vertical) not in blocked):
                n += 1
            yield x, y, n, vertical


def mark(name, cells, above, scores, side):
    # A vertical score separates horizontally adjacent cells and vice versa.
    blocked = {(x, y, x != a) for (x, y), (a, _) in scores}
    choices = [(name,), tuple(name.split("-"))]
    best = None
    for covered, region in ((True, cells & above), (False, cells)):
        if not region:
            continue
        for x, y, n, vertical in strips(region, blocked):
            for rows in choices:
                width = 6 * max(map(len, rows)) - 2
                height = 8 if len(rows) == 1 else 19
                unit = min(MAX_UNIT, (n*side-2*INSET)//width, (side-2*INSET)//height)
                # Prefer marks hidden by the next level if normal-size type
                # fits. Break ties in favour of a single, horizontal line.
                rank = (min(unit, 320), covered, unit, len(rows) == 1, not vertical, n)
                if best is None or rank > best[0]:
                    best = rank, x, y, n, vertical, rows, unit, height, covered
    _, x, y, n, vertical, rows, unit, height, covered = best
    cx = x * side + (side if vertical else n*side)//2
    cy = y * side + (n*side if vertical else side)//2

    def put(u, v):
        return [cx-v, cy+u] if vertical else [cx+u, cy+v]

    paths = []
    for i, row in enumerate(rows):
        left = -(6*len(row)-2)*unit//2
        top = (22*i-height)*unit//2
        for j, character in enumerate(row):
            for stroke in GLYPHS[character]:
                paths.append([put(left+(6*j+int(u))*unit, top+int(v)*unit)
                              for u, v in stroke.split()])
    return dict(text=name, rows=list(rows), height_um=8*unit, vertical=vertical,
                covered=covered, paths=paths)


def assembly_marks(doc, scores):
    """Keys follow the same row-major component ordering as the cut inventory."""
    for key, layer in doc['layers'].items():
        above = set(map(tuple, doc['layers'].get(str(int(key)+1), [])))
        for i, cells in enumerate(components(layer), 1):
            name = f'L{key}-P{i}'
            yield name, mark(name, set(cells), above, scores.get(name, ()), doc['tile_size_um'])
