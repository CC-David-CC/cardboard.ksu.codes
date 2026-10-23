"""Curated occupancy-only starter designs. Copies become private user projects."""
import math
from .model import normalize


def design(name, layers):
    return normalize({'name': name, 'tile_size_um': 12700, 'thickness_um': 3000,
                      'width_cells': 16, 'depth_cells': 20, 'layers': layers})


def house():
    layers = {}
    for z in range(59):
        cells = []
        for y in range(3,19):
            for x in range(1,16):
                if z < 2:
                    on = 2 <= x <= 14
                elif z < 36:
                    on = (x in (2,14) or y in (3,18)) and 2 <= x <= 14
                    if y == 18 and 7 <= x <= 9 and z < 24: on = False
                    if 15 <= z <= 25 and ((x in (2,14) and y in (7,8,13,14)) or (y == 3 and x in (5,6,10,11))): on = False
                else:
                    inset = (z-36)//3
                    on = 1+inset <= x <= 15-inset
                if on: cells.append([x,y])
        if cells: layers[str(z)] = cells
    return design('Little gable house', layers)


def arch():
    # Three floating islands, a stair of isolated stepping stones and two clouds.
    layers = {}
    def put(z, cells):
        layers[str(z)] = [list(c) for c in sorted(set(cells))]
    for z in range(3):
        put(z, [(x,y) for x in range(1,15) for y in range(3,18)
                if (x-8)**2/49+(y-10)**2/64 <= 1])
    for z, cx, cy, r in [(18,4,6,3),(39,11,12,3),(61,5,15,2)]:
        island=[(x,y) for x in range(16) for y in range(20)
                if abs(x-cx)+abs(y-cy)<=r+1 and abs(x-cx)<=r and abs(y-cy)<=r]
        for dz in range(3): put(z+dz,island)
    for i in range(6):
        put(7+i*5, [(6+i,6+i),(7+i,6+i),(6+i,7+i),(7+i,7+i)])
    for z,cx,cy in [(77,4,5),(87,11,9)]:
        put(z,[(x,y) for x in range(cx-2,cx+3) for y in range(cy-1,cy+2)
               if abs(x-cx)+abs(y-cy)<4])
    return design('Sky Islands playground', layers)


def future():
    # A sequence of displaced courtyard plates and suspended wall fragments.
    layers = {}
    for tier,z in enumerate([0,14,28,42,56,70,84]):
        left=1+(tier%3); right=14-(tier%2)
        front=2+(tier%2); back=18-(tier%3)
        plate=[(x,y) for x in range(left,right+1) for y in range(front,back+1)
               if not (6<=x<=9 and 7<=y<=12)]
        # A separate satellite plane on alternating levels creates corner islands.
        if tier%2: plate=[(x,y) for x,y in plate if not (x>=12 and y>=15)]
        for dz in range(2): layers[str(z+dz)]=[list(c) for c in plate]
    for z in range(2,70):
        cells=[]
        if z<28: cells += [(2,y) for y in range(4,10)]
        if 28<=z<56: cells += [(x,16) for x in range(4,10)]
        if 42<=z<70: cells += [(12,y) for y in range(8,14)]
        if cells:
            existing=layers.get(str(z),[])
            layers[str(z)]=[list(c) for c in sorted(set(map(tuple,existing))|set(cells))]
    return design('Suspended Courtyard / spatial thesis', layers)


EXAMPLES = [
    {'id':'gable-house', 'category':'THE FAMILIAR', 'description':'A pitched roof, a welcoming doorway and windows cut through layered walls.', 'document':house()},
    {'id':'wandering-arch', 'category':'FOR YOUNG MAKERS', 'description':'Hop between floating islands, climb an airborne stair and invent a story in the clouds. Empty layers are part of the design; plan your own hanging or assembly method.', 'document':arch()},
    {'id':'future-shock', 'category':'ADVANCED ARCHITECTURAL STUDY', 'description':'Displaced courtyard plates, a continuous void and suspended wall fragments. Study figure-ground, sectional rhythm and separated planes; develop your own physical connection strategy.', 'document':future()},
]
