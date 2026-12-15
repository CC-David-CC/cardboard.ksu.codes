import * as THREE from './vendor/three.module.js';
import {modelGeometry,disposeModel} from './geometry.js';

/** One context, one physical mesh group, three simultaneous orthographic views. */
export class TiledViewer {
  constructor(onPick,onExpand,emptyStatus='Ready'){
    this.emptyStatus=emptyStatus;
    this.canvas=document.querySelector('#tiled-canvas');this.host=this.canvas.parentElement;
    this.renderer=new THREE.WebGLRenderer({canvas:this.canvas,antialias:true,preserveDrawingBuffer:true});
    this.renderer.setPixelRatio(Math.min(devicePixelRatio,2));this.renderer.setClearColor(0xe8ebe2);
    this.renderer.outputColorSpace=THREE.SRGBColorSpace;
    this.scene=new THREE.Scene();this.scene.add(new THREE.HemisphereLight(0xfff9e9,0x68715d,2.7));
    const light=new THREE.DirectionalLight(0xffffff,3.2);light.position.set(-200,500,-100);this.scene.add(light);
    this.version=0;
    this.observer=new ResizeObserver(()=>this.draw());
    this.observer.observe(this.host);
    for(const button of this.host.querySelectorAll('[data-tile-view]'))button.onclick=()=>onExpand(button.dataset.tileView);
    this.canvas.onclick=e=>{
      if(!this.views)return;
      const rect=this.canvas.getBoundingClientRect(),x=e.clientX-rect.left,y=rect.height-(e.clientY-rect.top);
      const view=this.views.find(v=>x>=v.x&&x<=v.x+v.w&&y>=v.y&&y<=v.y+v.h);
      if(!view)return;
      const ray=new THREE.Raycaster();ray.setFromCamera(new THREE.Vector2((x-view.x)/view.w*2-1,(y-view.y)/view.h*2-1),view.camera);
      const hit=ray.intersectObjects(this.built.meshes)[0];if(hit)onPick(hit.object.userData.faceCells[hit.faceIndex]);
    };
  }
  dispose(){
    this.observer.disconnect();
    this.canvas.onclick=null;
    for(const button of this.host.querySelectorAll('[data-tile-view]'))button.onclick=null;
    if(this.built)disposeModel(this.built.group);
    this.built=this.views=null;
    this.renderer.dispose();
    this.renderer.forceContextLoss();
  }
  update(doc,layer,mode,selection,visibility='through'){
    if(this.built){this.scene.remove(this.built.group);disposeModel(this.built.group);}
    this.built=modelGeometry(doc,layer,visibility,selection);this.scene.add(this.built.group);
    this.canvas.dataset.pieceCount=String(this.built.meshes.length);
    document.querySelector('#empty-tiles').hidden=this.built.cells.length>0;this.draw();
  }
  draw(){
    if(!this.built)return;
    const {width:w,height:h}=this.host.getBoundingClientRect();if(w<2||h<90)return;
    if(this.width!==w||this.height!==h){
      this.renderer.setSize(w,h,false);this.width=w;this.height=h;
    }
    this.renderer.setScissorTest(false);
    this.renderer.setViewport(0,0,w,h);this.renderer.clear();this.renderer.setScissorTest(true);
    const bottom=Math.floor(h*.42),left=Math.floor(w/2);
    this.views=[{name:'iso',x:0,y:bottom,w,h:h-bottom-36,vector:[1,1,1]},
      {name:'front',x:0,y:0,w:left,h:bottom-36,vector:[0,0,-1]},
      {name:'right',x:left,y:0,w:w-left,h:bottom-36,vector:[1,0,0]}];
    const box=this.built.box,center=box.getCenter(new THREE.Vector3());
    for(const view of this.views){
      const camera=new THREE.OrthographicCamera(-1,1,1,-1,.01,5000);
      camera.position.copy(center).add(new THREE.Vector3(...view.vector).normalize().multiplyScalar(1500));camera.lookAt(center);
      const inverse=camera.quaternion.clone().invert();let ex=1,ey=1;
      for(const x of [box.min.x,box.max.x])for(const y of [box.min.y,box.max.y])for(const z of [box.min.z,box.max.z]){
        const p=new THREE.Vector3(x,y,z).sub(center).applyQuaternion(inverse);ex=Math.max(ex,Math.abs(p.x));ey=Math.max(ey,Math.abs(p.y));
      }
      const aspect=view.w/view.h,half=Math.max(ey,ex/aspect)*1.18;
      camera.left=-half*aspect;camera.right=half*aspect;camera.top=half;camera.bottom=-half;camera.updateProjectionMatrix();view.camera=camera;
      this.renderer.setViewport(view.x,view.y,view.w,view.h);this.renderer.setScissor(view.x,view.y,view.w,view.h);this.renderer.render(this.scene,camera);
    }
    this.renderer.setScissorTest(false);this.canvas.dataset.renderVersion=String(++this.version);
    this.host.dataset.views='iso front right';document.querySelector('#render-status').textContent=this.built.cells.length?'Ready':this.emptyStatus;
  }
}
