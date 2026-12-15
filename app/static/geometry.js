import * as THREE from './vendor/three.module.js';
import {layerPieces} from './pieces.js';

// Row zero faces the front camera. Keep the whole board as the reference
// frame so that a disconnected piece does not jump as its neighbours change.
export function modelGeometry(doc,layer,mode='all',selection=null) {
  const group=new THREE.Group(), meshes=[], cellsOut=[];
  const side=doc.tile_size_um/1000, thick=doc.thickness_um/1000;
  const w=doc.width_cells*side, d=doc.depth_cells*side;
  const box=new THREE.Box3(new THREE.Vector3(0,0,0),new THREE.Vector3(w,0,d));
  const indices=Object.keys(doc.layers).map(Number).filter(z=>
    mode==='single'?z===layer:mode==='through'?z<=layer:true);
  const occupied=new Map();
  const key=(x,y)=>y*64+x;
  // The visible stack's footprint gives stable depth shading across doors
  // and windows. A missing cell on one level must not paint a bright copy
  // of that opening on the opposite wall.
  const spans=n=>Array.from({length:n},()=>[Infinity,-Infinity]);
  const rows=spans(doc.depth_cells), columns=spans(doc.width_cells);
  const extend=(span,n)=>{span[0]=Math.min(span[0],n);span[1]=Math.max(span[1],n);};
  for(const z of indices){
    const level=new Set();
    for(const [x,y] of doc.layers[z]){
      level.add(key(x,y));
      extend(rows[y],x);
      extend(columns[x],y);
    }
    occupied.set(z,level);
  }
  const edges=[];
  const trace=(a,b)=>edges.push(...a,...b);
  const exploded=mode==='exploded';

  for(const [order,z] of indices.entries()) {
    const bottom=z*thick+(exploded?order*side*1.5:0), top=bottom+thick;
    box.max.y=Math.max(box.max.y,top);
    const above=!exploded && occupied.get(z+1), below=!exploded && occupied.get(z-1);
    for(const cells of layerPieces(doc.layers[z])) {
      const members=new Set(cells.map(([x,y])=>key(x,y)));
      const positions=[], colors=[], faceCells=[];
      function shade(x,y,dx,dy) {
        const [low,high]=dx?rows[y]:columns[x], coordinate=dx?x:y;
        const depth=dx+dy>0?high-coordinate:coordinate-low;
        return Math.max(.32,1-depth*.15);
      }
      function quad(a,b,c,d,cell,light=1) {
        positions.push(...a,...b,...c,...a,...c,...d);
        faceCells.push(cell,cell);
        for(let i=0;i<6;i++) colors.push(light,light,light);
      }
      for(const [x,y] of cells) {
        const cell={x,y,z}, id=key(x,y);
        cellsOut.push(cell);
        const x0=x*side,x1=(x+1)*side,y0=y*side,y1=(y+1)*side;
        const a=[x0,bottom,y0],b=[x1,bottom,y0],c=[x1,bottom,y1],d=[x0,bottom,y1];
        const A=[x0,top,y0],B=[x1,top,y0],C=[x1,top,y1],D=[x0,top,y1];
        // Faces hidden between touching layers reappear on cutaway and explosion.
        if(!above || !above.has(id)) quad(A,D,C,B,cell);
        if(!below || !below.has(id)) quad(a,b,c,d,cell);
        const left=!members.has(id-1), right=!members.has(id+1);
        const front=!members.has(id-64), back=!members.has(id+64);
        const wall=(p,q,Q,P,dx,dy)=>{
          quad(p,q,Q,P,cell,shade(x,y,dx,dy));
          trace(P,Q);
          if(!below || !below.has(id) || below.has(key(x+dx,y+dy))) trace(p,q);
        };
        if(left) wall(a,d,D,A,-1,0);
        if(right) wall(c,b,B,C,1,0);
        if(front) wall(b,a,A,B,0,-1);
        if(back) wall(d,c,C,D,0,1);
        // Only silhouette corners get vertical edges. A long wall has no cell seams.
        if(left && (front || members.has(id-65))) trace(a,A);
        if(left && (back || members.has(id+63))) trace(d,D);
        if(right && (front || members.has(id-63))) trace(b,B);
        if(right && (back || members.has(id+65))) trace(c,C);
      }
      const selected=selection && z===selection.z && members.has(key(selection.x,selection.y));
      const geo=new THREE.BufferGeometry();
      geo.setAttribute('position',new THREE.Float32BufferAttribute(positions,3));
      geo.setAttribute('color',new THREE.Float32BufferAttribute(colors,3));
      geo.computeVertexNormals();
      const material=new THREE.MeshLambertMaterial({
        color:selected?0x35917e:z===layer?0xe3ae60:0xcda370,vertexColors:true,
        polygonOffset:true,polygonOffsetFactor:1,polygonOffsetUnits:1,
      });
      const mesh=new THREE.Mesh(geo,material);
      mesh.userData.faceCells=faceCells;
      meshes.push(mesh);
      group.add(mesh);
    }
  }
  const lines=new THREE.BufferGeometry();
  lines.setAttribute('position',new THREE.Float32BufferAttribute(edges,3));
  group.add(new THREE.LineSegments(lines,new THREE.LineBasicMaterial({
    color:0x684b30,transparent:true,opacity:.57,depthWrite:false,
  })));
  return {group,cells:cellsOut,meshes,box,side,w,d};
}

export function disposeModel(group) {
  group.traverse(o=>{
    o.geometry?.dispose();
    for(const m of [].concat(o.material||[])) m.dispose();
  });
}
