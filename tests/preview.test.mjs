import test from 'node:test';
import assert from 'node:assert/strict';
import * as THREE from '../app/static/vendor/three.module.js';
import {CanvasPreview} from '../app/static/canvas-preview.js';
import {modelGeometry} from '../app/static/geometry.js';
import {PreviewRenderer} from '../app/static/preview-renderer.js';

function buffer() {
  const context={
    createImageData(w,h) {return {data:new Uint8ClampedArray(4*w*h)};},
    putImageData(image) {this.last=image;}
  };
  return {dataset:{},getContext(type){return type==='2d'?context:null;}};
}
function cameraFromAbove() {
  const c=new THREE.OrthographicCamera(-20,20,20,-20,.1,200);
  c.position.set(15,80,15);
  c.up.set(0,0,-1);
  c.lookAt(15,0,15);
  return c;
}
function scene(layers,mode='all',selection=null) {
  const model={width_cells:3,depth_cells:3,tile_size_um:10000,thickness_um:3000,layers};
  const {group}=modelGeometry(model,0,mode,selection);
  return new THREE.Scene().add(group);
}
const frame=[[0,0],[1,0],[2,0],[0,1],[2,1],[0,2],[1,2],[2,2]];
const view={x:0,y:0,w:100,h:100,camera:cameraFromAbove()};
const background=[232,235,226,255];
function paint(model,camera=view.camera) {
  const renderer=new CanvasPreview(buffer());
  renderer.resize(100,100);
  renderer.draw(model,[{...view,camera}]);
  return renderer;
}
function rgba(renderer,x,y) {
  const i=4*(y*renderer.width+x);
  return [...renderer.pixels.subarray(i,i+4)];
}

test('the real mesh retains the opening, the outer margins and a continuous top',()=>{
  const model=scene({0:frame}), result=paint(model);
  const top=rgba(result,50,50);
  assert.notDeepEqual(top,background);
  for (let i=0;i<200;i++) {
    if (i<24 || i>176) assert.deepEqual(rgba(result,i,50),background);
    if (i>26 && i<174) assert.deepEqual(rgba(result,i,50),top);
    if (i>76 && i<124) assert.deepEqual(rgba(result,i,100),background);
  }
});

test('depth beats draw order, the selected top is green and a cutaway reveals the hole again',()=>{
  const layers={0:frame,3:[[0,0],[1,0],[1,1]]};
  const model=scene(layers,'all',{x:0,y:0,z:3});
  const before=paint(model);
  model.children[0].children.reverse();
  const after=paint(model);
  for (const p of [before,after]) {
    for (const at of [50,100]) {
      const [r,g]=rgba(p,at,at);
      assert.ok(g>r);
    }
  }
  for (const mode of ['single','through']) {
    assert.deepEqual(rgba(paint(scene(layers,mode)),100,100),background);
  }
});

test('a raised piece leaves true air below it, including on the exploded view',()=>{
  const camera=new THREE.OrthographicCamera(-20,20,20,-20,.1,200);
  camera.position.set(15,10,-60);
  camera.lookAt(15,10,15);
  const part=[[1,1]];
  const stacked=paint(scene({0:part,1:part}),camera);
  const raised=paint(scene({0:part,1:part},'exploded'),camera);
  assert.notDeepEqual(rgba(stacked,100,128),background);
  assert.deepEqual(rgba(raised,100,128),background);
  assert.notDeepEqual(rgba(raised,100,53),background);
  assert.notDeepEqual(rgba(raised,100,143),background);
});

test('perspective clipping rejects a model behind the eye and keeps the near-plane intersection',()=>{
  const camera=new THREE.PerspectiveCamera(75,1,2,150);
  const model=scene({0:frame});
  camera.position.set(15,4,-2);
  camera.lookAt(15,4,-20);
  assert.ok(paint(model,camera).depth.every(v=>v===-Infinity));
  camera.lookAt(15,0,10);
  const result=paint(model,camera);
  assert.ok(result.depth.some(Number.isFinite));
  assert.ok(result.depth.every(v=>v===-Infinity || (v>0 && v<=.50001)));
});

test('the depth buffer respects bottom-left viewports, clear and allocation limits',()=>{
  const renderer=new CanvasPreview(buffer());
  renderer.resize(100,200);
  renderer.draw(scene({0:frame}),[view]);
  assert.deepEqual(rgba(renderer,50,50),background);
  assert.notDeepEqual(rgba(renderer,50,250),background);
  renderer.draw(scene({}),[view]);
  assert.deepEqual(rgba(renderer,50,250),background);
  renderer.resize(7680,4320);
  assert.ok(renderer.width*renderer.height<=1440000);
  renderer.resize(10000,50);
  assert.ok(renderer.width<=4096);
});

test('both null and thrown WebGL denials use the same drawing surface without a probe canvas',()=>{
  for (const throws of [true,false]) {
    const canvas=buffer(),get=canvas.getContext;
    const status={dataset:{}},calls=[];
    canvas.getContext=type=>{
      calls.push(type);
      if(throws && type==='webgl2') throw new Error('Access denied');
      return get(type);
    };
    const renderer=new PreviewRenderer(canvas,status,()=>assert.fail('Unexpected redraw'));
    renderer.resize(100,100);
    renderer.render(scene({0:frame}),[view]);
    assert.deepEqual(calls,['webgl2','2d']);
    assert.equal(status.textContent,'CPU preview');
    assert.equal(canvas.dataset.renderer,'canvas2d');
    renderer.dispose();
    assert.equal(canvas.dataset.renderer,undefined);
    assert.equal(status.dataset.renderer,undefined);
  }
});
