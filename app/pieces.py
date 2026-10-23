"""Cut pieces derived from edge-connected grid occupancy; never persisted as state.

All topology uses integer grid vertices. Shared cell edges disappear. A corner
touch has no material width, so it does not join otherwise disconnected pieces.
"""
from collections import defaultdict


def area2(ring):
    return sum(a[0]*b[1]-b[0]*a[1] for a,b in zip(ring, ring[1:]+ring[:1]))


def components(cells):
    remaining = set(map(tuple, cells))
    result = []
    while remaining:
        seed = min(remaining, key=lambda p: (p[1], p[0]))
        remaining.remove(seed)
        found, stack = {seed}, [seed]
        while stack:
            x,y = stack.pop()
            for p in ((x-1,y),(x+1,y),(x,y-1),(x,y+1)):
                if p in remaining:
                    remaining.remove(p); found.add(p); stack.append(p)
        result.append(sorted(found, key=lambda p: (p[1],p[0])))
    return result


def contours(cells):
    occupied = set(map(tuple, cells))
    edges = set()
    for x,y in occupied:
        for neighbor,a,b in (
            ((x,y-1),(x,y),(x+1,y)),
            ((x+1,y),(x+1,y),(x+1,y+1)),
            ((x,y+1),(x+1,y+1),(x,y+1)),
            ((x-1,y),(x,y+1),(x,y)),
        ):
            if neighbor not in occupied: edges.add((a,b))
    outgoing = defaultdict(set)
    for a,b in edges: outgoing[a].add(b)
    directions = {(1,0):0,(0,1):1,(-1,0):2,(0,-1):3}
    loops = []
    while edges:
        a,b = min(edges, key=lambda e: (e[0][1],e[0][0],e[1][1],e[1][0]))
        start, ring = a, [a]
        while True:
            edges.remove((a,b)); outgoing[a].remove(b)
            if b == start: break
            ring.append(b)
            incoming = directions[(b[0]-a[0], b[1]-a[1])]
            # At a diagonal empty-space contact, keep exterior and hole loops
            # separate by taking the left branch. No diagonal material bridge.
            rank = {3:0,0:1,1:2,2:3}
            c = min(outgoing[b], key=lambda p: rank[(directions[(p[0]-b[0],p[1]-b[1])]-incoming)%4])
            a,b = b,c
        simple = []
        for i,p in enumerate(ring):
            prev,nxt = ring[i-1],ring[(i+1)%len(ring)]
            if (p[0]-prev[0])*(nxt[1]-p[1]) != (p[1]-prev[1])*(nxt[0]-p[0]): simple.append(p)
        offset = min(range(len(simple)),key=lambda i:(simple[i][1],simple[i][0]))
        loops.append(simple[offset:]+simple[:offset])
    return sorted(loops,key=lambda r:(-area2(r),r))


def pieces(doc):
    result=[]
    for key,cells in sorted(doc['layers'].items(),key=lambda p:int(p[0])):
        for i,component in enumerate(components(cells),1):
            rings=contours(component)
            xs=[x for x,y in component]; ys=[y for x,y in component]
            result.append({'id':f'L{key}-P{i}','layer':int(key),
                           'cell_count':len(component),
                           'bounds_cells':[min(xs),min(ys),max(xs)+1,max(ys)+1],
                           'contours':[[list(p) for p in ring] for ring in rings],
                           'hole_count':sum(area2(r)<0 for r in rings)})
    return result


def layer_templates(doc, inventory=None):
    """Exact XY matches share paper, while every physical Z remains accounted for.

    Do not rotate, translate, or combine islands to make patterns match. This is
    only a derived print index; occupancy remains the authoritative design.
    """
    inventory = pieces(doc) if inventory is None else inventory
    by_layer = defaultdict(list)
    for piece in inventory:
        by_layer[piece['layer']].append(piece)
    groups = {}
    for z, cells in sorted(doc['layers'].items(), key=lambda item: int(item[0])):
        key = tuple(sorted(map(tuple, cells), key=lambda p: (p[1], p[0])))
        groups.setdefault(key, []).append(int(z))
    result = []
    for i, (pattern, levels) in enumerate(groups.items(), 1):
        xs, ys = zip(*pattern)
        result.append({
            'id': f'T{i:02}', 'layers': levels, 'copies': len(levels),
            'representative_layer': levels[0], 'cell_count_per_copy': len(pattern),
            'pieces_per_copy': len(by_layer[levels[0]]),
            'bounds_cells': [min(xs), min(ys), max(xs)+1, max(ys)+1],
            'physical_piece_ids': [p['id'] for z in levels for p in by_layer[z]],
        })
    return result
