"""Five pairs of original WebOS teaching models in ordinary grid coordinates.

The building is made once. Its second version adds contour plates beneath the
same occupied layers. An opened copy is a normal six-field Cardboard document.
Neither the study identifier nor the teaching notes belong to a private save.
"""
from .model import normalize


def slab(left, top, right, bottom):
    return {(x, y) for y in range(top, bottom + 1) for x in range(left, right + 1)}


def outline(left, top, right, bottom):
    return slab(left, top, right, bottom) - slab(left + 1, top + 1, right - 1, bottom - 1)


def cottage():
    yield slab(5, 5, 17, 18)
    walls = outline(6, 6, 16, 17)
    for z in range(1, 10):
        layer = walls.copy()
        if z <= 6:
            layer -= slab(10, 17, 12, 17)
        if 4 <= z <= 7:
            for x in (7, 14):
                layer -= slab(x, 17, x + 1, 17)
            for y in (8, 13):
                layer -= slab(16, y, 16, y + 2)
        yield layer
    for inset in range(7):
        yield slab(5 + inset, 5, 17 - inset, 18)


def knoll():
    # Clip the corners of successively smaller squares to round the hill.
    for step in range(5):
        yield {(x, y) for x, y in slab(step, step, 23 - step, 23 - step)
               if abs(2*x - 23) + abs(2*y - 23) <= 34 - 2*step}


def hall():
    yield slab(4, 4, 19, 18)
    yield slab(5, 5, 18, 17)
    posts = set().union(*(slab(x, 16, x + 1, 17) for x in (5, 9, 13, 17)))
    for z in range(2, 10):
        layer = outline(6, 6, 17, 13) | posts
        if z < 8:
            layer -= slab(10, 13, 13, 13)
        yield layer
    yield slab(4, 4, 19, 18)
    yield slab(5, 5, 18, 17)
    for inset in (0, 2, 4, 6):
        yield slab(4 + inset, 4, 19 - inset, 18)


def approach():
    for z in range(5):
        # A central run of broad steps projects beyond the two shoulders.
        yield slab(z, z, 23 - z, 22 - z) | slab(9, 18, 14, 23 - z)


def courtyard():
    floor = slab(4, 4, 19, 19)
    yield floor
    perimeter = outline(4, 4, 19, 19)
    garden = outline(8, 8, 15, 15)
    for z in range(1, 9):
        walls = perimeter | garden
        if z <= 6:
            walls -= slab(10, 15, 12, 19)
            walls -= slab(15, 10, 15, 12)
        if 4 <= z <= 6:
            for y in (6, 10, 14):
                walls -= slab(19, y, 19, y + 1)
            walls -= slab(6, 19, 7, 19)
            walls -= slab(15, 19, 16, 19)
        yield walls
    yield floor - slab(9, 9, 14, 14)
    yield perimeter | garden | outline(4, 4, 8, 8)
    yield outline(4, 4, 8, 8)
    yield outline(4, 4, 8, 8)
    yield slab(4, 4, 8, 8)


def promontory():
    # A diagonal shoreline pulls away from the corner of the courtyard.
    for step in range(4):
        yield {(x, y) for x, y in slab(0, 0, 23, 23)
               if x + y <= 44 - step*2 and x <= 23 - step and y <= 23 - step}


def pavilion():
    yield slab(5, 8, 18, 15) | slab(6, 16, 10, 19)
    yield slab(5, 8, 18, 15) | slab(6, 16, 10, 18)
    yield slab(3, 6, 20, 17)
    for z in range(3, 10):
        layer = slab(4, 7, 4, 16) | slab(19, 7, 19, 16) | slab(5, 7, 18, 7)
        layer |= outline(9, 9, 13, 13)
        if z <= 8:
            layer -= slab(10, 13, 11, 13)
        if 5 <= z <= 8:
            layer -= slab(19, 9, 19, 14)
        yield layer
    yield slab(2, 5, 21, 18) - slab(10, 10, 12, 12)


def bluff():
    # A long lateral slope with the building close to the downhill edge.
    for step in range(6):
        yield {(x, y) for x, y in slab(0, 0, 23 - step, 23)
               if x - y <= 20 - 2*step and x + y <= 44 - 2*step}


def gallery():
    yield slab(4, 4, 19, 19)
    for z in range(1, 6):
        walls = outline(5, 5, 18, 18)
        if z <= 4:
            walls -= slab(7, 18, 10, 18)
        if z in (3, 4):
            walls -= slab(18, 9, 18, 14)
        yield walls
    yield slab(3, 4, 19, 19)
    for z in range(7, 12):
        walls = outline(4, 5, 16, 14)
        if z in (9, 10):
            walls -= slab(6, 14, 13, 14)
        yield walls
    yield slab(3, 4, 17, 15)
    for z in range(13, 17):
        wall = outline(8, 5, 15, 10)
        if z == 15:
            wall -= slab(15, 6, 15, 9)
        yield wall
    yield slab(7, 4, 16, 11)


def ravine():
    yield slab(0, 0, 23, 23)
    for z in range(1, 5):
        # Two banks. The plate above bridges the open centre.
        yield slab(0, 0, 23, 10 - z) | slab(0, 12 + z, 23, 23)


PAIRS = (
    ('cottage', 'Vernacular', 'Gable Cottage', 'Hilltop Cottage', cottage, knoll,
     'Follow the narrowing roof plates up to the ridge. Compare them with the rounded contours below the cottage.'),
    ('hall', 'Classical', 'Column Hall', 'Hillside Hall', hall, approach,
     'Count the four porch columns. Trace the steps up the slope to see how they line up with the entrance.'),
    ('court', 'Mediterranean', 'Garden Court', 'Coastal Court', courtyard, promontory,
     'Look down into the open courtyard. Compare its square edges with the diagonal edge of the headland.'),
    ('pavilion', 'Modernist', 'Ribbon Pavilion', 'Bluff Pavilion', pavilion, bluff,
     'Find the long window and the projecting roof. Which edge of the floor extends beyond the slope?'),
    ('gallery', 'Brutalist', 'Stepped Gallery', 'Ravine Gallery', gallery, ravine,
     'Follow the setbacks from one roof terrace to the next. Look under the lowest floor to see how it spans the gap.'),
)


def document(name, levels):
    return normalize(dict(name=name, width_cells=24, depth_cells=24, tile_size_um=6350, thickness_um=4500,
                          layers={str(z): [list(cell) for cell in cells] for z, cells in enumerate(levels)}))


def architecture():
    for key, style, simple, setting, shape, site, lesson in PAIRS:
        building = list(shape())
        for name, ground in ((simple, []), (setting, list(site()))):
            yield dict(id=key + ('-site' if ground else '-building'),
                       style=style, description=lesson, site_layers=len(ground),
                       document=document(name, ground + building))

