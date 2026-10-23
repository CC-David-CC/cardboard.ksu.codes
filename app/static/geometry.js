import * as THREE from './vendor/three.module.js';
import {layerPieces} from './pieces.js';
export function modelGeometry(doc,layer,mode='all',selection=null){
    const group=new THREE.Group();
    const side=doc.tile_size_um/1000,thick=doc.thickness_um/1000;
    const w=doc.width_cells*side,d=doc.depth_cells*side;
    // Empty Z keys are absent. Exploded view adds display space only; never persisted.
    const indices=Object.keys(doc.layers).map(Number).sort((a,b)=>a-b);
    const cellsOut=[],meshes=[];
    const box=new THREE.Box3();
    box.expandByPoint(new THREE.Vector3(0,0,0));box.expandByPoint(new THREE.Vector3(w,0,d));
    for(const z of indices){
      if(mode==='single' && z!==layer || mode==='through' && z>layer)continue;
      for(const [x,y] of doc.layers[z])cellsOut.push({x,y,z});
      const bottom=z*thick+(mode==='exploded'?indices.indexOf(z)*side*1.5:0),top=bottom+thick;
      for(const cells of layerPieces(doc.layers[z])){
        const occupied=new Set(cells.map(c=>c.join(','))),positions=[],faceCells=[];
        const quad=(a,b,c,d,cell)=>{
          positions.push(...a,...b,...c,...a,...c,...d);faceCells.push(cell,cell);
        };
        for(const [x,y] of cells){
          const cell={x,y,z},x0=x*side,x1=(x+1)*side,y0=y*side,y1=(y+1)*side;
          quad([x0,top,y0],[x0,top,y1],[x1,top,y1],[x1,top,y0],cell);
          quad([x0,bottom,y0],[x1,bottom,y0],[x1,bottom,y1],[x0,bottom,y1],cell);
          if(!occupied.has(`${x-1},${y}`))quad([x0,bottom,y0],[x0,bottom,y1],[x0,top,y1],[x0,top,y0],cell);
          if(!occupied.has(`${x+1},${y}`))quad([x1,bottom,y0],[x1,top,y0],[x1,top,y1],[x1,bottom,y1],cell);
          if(!occupied.has(`${x},${y-1}`))quad([x0,bottom,y0],[x0,top,y0],[x1,top,y0],[x1,bottom,y0],cell);
          if(!occupied.has(`${x},${y+1}`))quad([x0,bottom,y1],[x1,bottom,y1],[x1,top,y1],[x0,top,y1],cell);
          box.expandByPoint(new THREE.Vector3(x0,bottom,y0));box.expandByPoint(new THREE.Vector3(x1,top,y1));
        }
        const selected=selection && z===selection.z && occupied.has(`${selection.x},${selection.y}`);
        const geo=new THREE.BufferGeometry();geo.setAttribute('position',new THREE.Float32BufferAttribute(positions,3));geo.computeVertexNormals();
        const mesh=new THREE.Mesh(geo,new THREE.MeshStandardMaterial({color:selected?0x368779:z===layer?0xd8ab64:0xc29a65,roughness:.87}));
        mesh.userData.faceCells=faceCells;meshes.push(mesh);group.add(mesh);
        group.add(new THREE.LineSegments(new THREE.EdgesGeometry(geo,1),new THREE.LineBasicMaterial({color:0x735c3c,transparent:true,opacity:.7})));
      }
    }

    return {group,cells:cellsOut,meshes,box,side,w,d};
}
export function disposeModel(group){group.traverse(o=>{o.geometry?.dispose();for(const m of [].concat(o.material||[]))m.dispose();});}
