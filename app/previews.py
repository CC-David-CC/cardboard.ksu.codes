"""Deterministic cached isometric PNGs derived only from authoritative occupancy."""
import io
import math
import os
import tempfile
from PIL import Image, ImageDraw
from .model import tiles, digest


def render(doc):
    side=doc['tile_size_um']/1000
    thick=doc['thickness_um']/1000
    cells=set(tiles(doc))
    def project(x,y,z):
        return ((x-y)*math.sqrt(.5),(x+y)*math.sqrt(1/6)-z*math.sqrt(2/3))
    vertices=[]
    for x,y,z in cells:
        for dx,dy,dz in ((0,0,0),(1,0,0),(0,1,0),(1,1,0),(0,0,1),(1,0,1),(0,1,1),(1,1,1)):
            vertices.append(project((x+dx)*side,(y+dy)*side,(z+dz)*thick))
    if not vertices: vertices=[(0,0),(side,side)]
    lo=[min(p[i] for p in vertices) for i in (0,1)]
    hi=[max(p[i] for p in vertices) for i in (0,1)]
    scale=min(640/max(hi[0]-lo[0],1),400/max(hi[1]-lo[1],1))
    image=Image.new('RGB',(1440,960),'#e8ebe2');draw=ImageDraw.Draw(image)
    def point(x,y,z):
        u,v=project(x,y,z)
        return (round((360+(u-(lo[0]+hi[0])/2)*scale)*2),round((240+(v-(lo[1]+hi[1])/2)*scale)*2))
    # Painter order follows the viewing ray; neighbors remove interior side faces.
    for x,y,z in sorted(cells,key=lambda c:((c[0]+c[1])*side+(c[2]+.5)*thick,c[2],c[1],c[0])):
        x0,y0,z0=x*side,y*side,z*thick;x1,y1,z1=x0+side,y0+side,z0+thick
        if (x+1,y,z) not in cells:
            draw.polygon([point(x1,y0,z0),point(x1,y1,z0),point(x1,y1,z1),point(x1,y0,z1)],fill='#b88d51')
        if (x,y+1,z) not in cells:
            draw.polygon([point(x0,y1,z0),point(x1,y1,z0),point(x1,y1,z1),point(x0,y1,z1)],fill='#987344')
        if (x,y,z+1) not in cells:
            draw.polygon([point(x0,y0,z1),point(x1,y0,z1),point(x1,y1,z1),point(x0,y1,z1)],fill='#ffce87')
    out=io.BytesIO();image.resize((720,480),Image.Resampling.LANCZOS).save(out,format='PNG')
    return out.getvalue()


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
