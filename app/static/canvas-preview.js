// Depth-tested rendering for the flat faces and line segments in a Cardboard
// scene. Use the same Three.js mesh buffers and camera matrices as WebGL, so
// cutaways, holes, floating pieces and ray picking keep one physical model.
import {Matrix4, Vector4} from './vendor/three.module.js';

const clamp = (n, min, max) => Math.min(max, Math.max(min, n));
const background = new Uint32Array(new Uint8Array([232,235,226,255]).buffer)[0];
const maxPixels = 1440000;

// Clip before the perspective divide. In fly mode a surface can cross the
// eye and cover the whole viewport even when no vertex is on the screen.
function clip(vertices, side) {
  const result=[];
  let a=vertices.at(-1), da=a.w+side*a.z;
  for (const b of vertices) {
    const db=b.w+side*b.z;
    if ((da<0)!==(db<0)) result.push(a.clone().lerp(b,da/(da-db)));
    if (db>=0) result.push(b);
    a=b; da=db;
  }
  return result;
}

function project(p, rect, perspective) {
  p.x=rect.x+(1+p.x/p.w)*rect.w/2;
  p.y=rect.y+(1-p.y/p.w)*rect.h/2;
  // Reciprocal distance is linear across a perspective triangle. Use it
  // directly to preserve differences between thin, almost coplanar layers.
  p.z=perspective ? 1/p.w : -p.z;
}

function fill(target, a,b,c, color, shade) {
  const dx=b.x-a.x, dy=b.y-a.y, ux=c.x-a.x, uy=c.y-a.y;
  const area=dx*uy-dy*ux;
  if (area>=-1e-9) return; // Y points down. Back faces wind clockwise.
  const {rect,width,pixels,depth}=target;
  const left=Math.max(rect.x,Math.ceil(Math.min(a.x,b.x,c.x)-.5));
  const right=Math.min(rect.x+rect.w-1,Math.floor(Math.max(a.x,b.x,c.x)-.5));
  const top=Math.max(rect.y,Math.ceil(Math.min(a.y,b.y,c.y)-.5));
  const bottom=Math.min(rect.y+rect.h-1,Math.floor(Math.max(a.y,b.y,c.y)-.5));
  if (right<left || bottom<top) return;
  const r=(color>>16)*shade, g=((color>>8)&255)*shade, blue=(color&255)*shade;
  const sx=uy/area, sy=-ux/area, tx=-dy/area, ty=dx/area;
  for (let y=top;y<=bottom;y++) {
    let s=(left+.5-a.x)*sx+(y+.5-a.y)*sy;
    let t=(left+.5-a.x)*tx+(y+.5-a.y)*ty;
    for (let i=y*width+left,end=y*width+right;i<=end;i++,s+=sx,t+=tx) {
      if (s< -1e-7 || t< -1e-7 || s+t>1.0000001) continue;
      const z=a.z+s*(b.z-a.z)+t*(c.z-a.z);
      if (z<=depth[i]) continue;
      depth[i]=z;
      pixels[4*i]=r;
      pixels[4*i+1]=g;
      pixels[4*i+2]=blue;
    }
  }
}

function faces(target, mesh, transform, perspective) {
  const {position,normal,color}=mesh.geometry.attributes;
  const base=mesh.material.color.getHex();
  const a=new Vector4(), b=new Vector4(), c=new Vector4();
  for (let i=0;i<position.count;i+=3) {
    // Geometry is axis-aligned and flat-shaded. The mesh carries the
    // additional depth shading for reveals and openings.
    const light=.86+.22*normal.getY(i)-.075*normal.getX(i)-.04*normal.getZ(i);
    const shade=light*Math.sqrt(color.getX(i));
    a.set(position.getX(i),position.getY(i),position.getZ(i),1).applyMatrix4(transform);
    b.set(position.getX(i+1),position.getY(i+1),position.getZ(i+1),1).applyMatrix4(transform);
    c.set(position.getX(i+2),position.getY(i+2),position.getZ(i+2),1).applyMatrix4(transform);
    if (Math.abs(a.z)>a.w || Math.abs(b.z)>b.w || Math.abs(c.z)>c.w) {
      if (a.z< -a.w && b.z< -b.w && c.z< -c.w) continue;
      let poly=clip([a,b,c],1);
      if (poly.length<3) continue;
      poly=clip(poly,-1);
      for (const p of poly) project(p,target.rect,perspective);
      for (let j=2;j<poly.length;j++) fill(target,poly[0],poly[j-1],poly[j],base,shade);
    } else {
      project(a,target.rect,perspective);
      project(b,target.rect,perspective);
      project(c,target.rect,perspective);
      fill(target,a,b,c,base,shade);
    }
  }
}

// Clip all six planes before stepping a segment. This also bounds the work
// for very long edges passing near the camera.
function segment(target, a,b, rgb, opacity, perspective) {
  for (const axis of ['x','y','z']) {
    for (const sign of [-1,1]) {
      const u=a.w+sign*a[axis], v=b.w+sign*b[axis];
      if (u<0 && v<0) return;
      if (u<0) a.lerp(b,u/(u-v));
      else if (v<0) b.lerp(a,v/(v-u));
    }
  }
  const {rect,width,pixels,depth}=target;
  project(a,rect,perspective);
  project(b,rect,perspective);
  const dx=b.x-a.x, dy=b.y-a.y;
  const steps=Math.max(1,Math.ceil(Math.max(Math.abs(dx),Math.abs(dy))));
  const dz=(b.z-a.z)/steps;
  const r=rgb>>16, g=(rgb>>8)&255, blue=rgb&255;
  for (let j=0;j<=steps;j++) {
    const x=Math.floor(a.x+dx*j/steps), y=Math.floor(a.y+dy*j/steps);
    if (x<rect.x || x>=rect.x+rect.w || y<rect.y || y>=rect.y+rect.h) continue;
    const i=y*width+x, z=a.z+j*dz;
    if (z+Math.abs(dz)*.6+Math.abs(z)*1e-6<depth[i]) continue;
    depth[i]=Math.max(z,depth[i]);
    pixels[4*i]+=opacity*(r-pixels[4*i]);
    pixels[4*i+1]+=opacity*(g-pixels[4*i+1]);
    pixels[4*i+2]+=opacity*(blue-pixels[4*i+2]);
  }
}

function lines(target, obj, transform, perspective) {
  const {position,color}=obj.geometry.attributes;
  const material=obj.material, a=new Vector4(), b=new Vector4();
  for (let i=0;i<position.count;i+=2) {
    a.set(position.getX(i),position.getY(i),position.getZ(i),1).applyMatrix4(transform);
    b.set(position.getX(i+1),position.getY(i+1),position.getZ(i+1),1).applyMatrix4(transform);
    const rgb=color ? material.color.clone().fromBufferAttribute(color,i).getHex() : material.color.getHex();
    segment(target,a,b,rgb,material.opacity,perspective);
  }
}

export class CanvasPreview {
  constructor(canvas) {
    this.canvas=canvas;
    this.ctx=canvas.getContext('2d',{alpha:false});
    if (!this.ctx) throw Error('Canvas drawing unavailable');
  }

  resize(w,h) {
    const scale=Math.min(2,Math.sqrt(maxPixels/(w*h)),4096/w,4096/h);
    this.width=this.canvas.width=Math.max(1,Math.floor(w*scale));
    this.height=this.canvas.height=Math.max(1,Math.floor(h*scale));
    this.scaleX=this.width/w;
    this.scaleY=this.height/h;
    this.image=this.ctx.createImageData(this.width,this.height);
    this.pixels=this.image.data;
    this.clearPixels=new Uint32Array(this.pixels.buffer);
    this.depth=new Float32Array(this.width*this.height);
  }

  draw(scene,views) {
    this.clearPixels.fill(background);
    this.depth.fill(-Infinity);
    scene.updateMatrixWorld();
    const pv=new Matrix4(), transform=new Matrix4();
    for (const {x,y,w,h,camera} of views) {
      const left=Math.round(x*this.scaleX);
      const bottom=Math.round(y*this.scaleY);
      const top=Math.round((y+h)*this.scaleY);
      this.rect={x:left,y:this.height-top,w:Math.round((x+w)*this.scaleX)-left,h:top-bottom};
      if (this.rect.w<=0 || this.rect.h<=0) continue;
      camera.updateMatrixWorld();
      pv.multiplyMatrices(camera.projectionMatrix,camera.matrixWorldInverse);
      scene.traverseVisible(obj=>{
        if (!obj.isMesh && !obj.isLineSegments) return;
        transform.multiplyMatrices(pv,obj.matrixWorld);
        const render=obj.isMesh ? faces : lines;
        render(this,obj,transform,camera.isPerspectiveCamera);
      });
    }
    this.ctx.putImageData(this.image,0,0);
  }
}
