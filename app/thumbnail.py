"""An isometric PNG derived from the supplied design, entirely in memory."""
import io
import math
from PIL import Image, ImageDraw
from .model import tiles


def render(doc):
    side=doc['tile_size_um']/1000
    thick=doc['thickness_um']/1000
    cells=set(tiles(doc))
    def project(x,y,z):
        return ((x-y)*math.sqrt(.5),(x+y)*math.sqrt(1/6)-z*math.sqrt(2/3))
    # All cells share one projected bounding box translated by their origin.
    # Accumulate extrema without storing eight extra vertices per tile.
    lo=[math.inf,math.inf]
    hi=[-math.inf,-math.inf]
    for x,y,z in cells:
        u,v=project(x*side,y*side,z*thick)
        lo[0]=min(lo[0],u)
        hi[0]=max(hi[0],u)
        lo[1]=min(lo[1],v)
        hi[1]=max(hi[1],v)
    if cells:
        lo[0]-=side*math.sqrt(.5)
        hi[0]+=side*math.sqrt(.5)
        lo[1]-=thick*math.sqrt(2/3)
        hi[1]+=2*side*math.sqrt(1/6)
    else:
        lo,hi=[0,0],[side,side]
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
