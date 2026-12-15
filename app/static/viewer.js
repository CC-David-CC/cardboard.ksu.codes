import * as THREE from './vendor/three.module.js';
import { OrbitControls } from './vendor/OrbitControls.js';
import {modelGeometry,disposeModel} from './geometry.js';

/** Physical (X,Y,Z) maps to Three (x,z,y); lengths are displayed in millimeters.
 * Each connected layer shape is a continuous mesh. Interior faces and grid
 * seams are omitted; triangles retain their builder-cell mapping for picking. */
export class Viewer {
  constructor(onPick) {
    this.canvas = document.querySelector('#viewer-canvas');
    this.status = document.querySelector('#explorer-render-status');
    this.renderer = new THREE.WebGLRenderer({canvas:this.canvas, antialias:true, preserveDrawingBuffer:true});
    this.renderer.setPixelRatio(Math.min(devicePixelRatio,2));
    this.renderer.setClearColor(0xe8ebe2);
    this.renderer.outputColorSpace = THREE.SRGBColorSpace;
    this.scene = new THREE.Scene();
    this.scene.add(new THREE.HemisphereLight(0xfff9e9,0x68715d,2.7));
    const light = new THREE.DirectionalLight(0xffffff,3.2);
    light.position.set(-200,500,-100); this.scene.add(light);
    this.camera = new THREE.PerspectiveCamera(38,1,.01,20000);
    this.controls = new OrbitControls(this.camera,this.canvas);
    this.controls.touches.ONE=THREE.TOUCH.ROTATE;this.controls.touches.TWO=THREE.TOUCH.DOLLY_PAN;
    this.controls.enableDamping = true; this.controls.dampingFactor = .14;
    this.controls.addEventListener('change',()=>this.dirty=true);
    this.mode='through';this.view='iso';this.navigation='fly';this.version=0;this.keys=new Set();
    this.controls.enabled=false;
    this.center=new THREE.Vector3(); this.radius=250; this.dirty=true;
    this.observer=new ResizeObserver(()=>this.resize());
    this.observer.observe(this.canvas.parentElement);
    this.events=new AbortController();
    this.canvas.addEventListener('keydown',e=>{
      if(!e.ctrlKey && !e.metaKey && !e.altKey && this.navigation==='fly' && /^(w|a|s|d|q|e|z|c|ArrowUp|ArrowDown|ArrowLeft|ArrowRight)$/i.test(e.key)){
        this.keys.add(e.key.toLowerCase());e.preventDefault();
      }
    });
    window.addEventListener('keyup',e=>this.keys.delete(e.key.toLowerCase()),{signal:this.events.signal});
    window.addEventListener('blur',()=>this.keys.clear(),{signal:this.events.signal});
    this.canvas.addEventListener('blur',()=>this.keys.clear());
    this.touches=new Map();this.touchGesture=false;
    this.canvas.style.touchAction='none';
    this.canvas.addEventListener('pointerdown',e=>{
      this.canvas.focus();
      if(e.pointerType==='touch'){
        this.touches.set(e.pointerId,{x:e.clientX,y:e.clientY});
        if(this.touches.size>1){this.touchGesture=true;this.down=null;this.drag=null;}
        else{this.touchGesture=false;this.down={x:e.clientX,y:e.clientY};this.drag={x:e.clientX,y:e.clientY};}
        if(this.navigation==='fly')this.canvas.setPointerCapture(e.pointerId);
      }else{this.down={x:e.clientX,y:e.clientY};this.drag={x:e.clientX,y:e.clientY};}
    });
    this.canvas.addEventListener('wheel',()=>this.moved=true,{passive:true});
    this.canvas.addEventListener('pointermove',e=>{
      if(e.buttons)this.moved=true;
      if(e.pointerType==='touch'){
        if(!this.touches.has(e.pointerId))return;
        const before=[...this.touches.values()];
        this.touches.set(e.pointerId,{x:e.clientX,y:e.clientY});
        const after=[...this.touches.values()];
        if(this.navigation==='fly'&&after.length===2){
          const midpoint=p=>({x:(p[0].x+p[1].x)/2,y:(p[0].y+p[1].y)/2});
          const distance=p=>Math.hypot(p[0].x-p[1].x,p[0].y-p[1].y);
          const old=midpoint(before),next=midpoint(after),height=Math.max(1,this.canvas.clientHeight);
          const depth=Math.max(this.radius*.1,this.camera.position.distanceTo(this.controls.target));
          const scale=2*depth*Math.tan(THREE.MathUtils.degToRad(this.camera.fov/2))/height;
          const shift=new THREE.Vector3(-(next.x-old.x)*scale,(next.y-old.y)*scale,0).applyQuaternion(this.camera.quaternion);
          this.camera.position.add(shift);this.controls.target.add(shift);
          const oldDistance=distance(before),newDistance=distance(after);
          if(oldDistance>1&&newDistance>1){
            const step=THREE.MathUtils.clamp(depth*(1-oldDistance/newDistance),-this.radius,this.radius);
            this.camera.translateZ(-step);
          }
          this.dirty=true;return;
        }
        if(this.touchGesture||after.length!==1)return;
      }
      if((e.buttons||e.pointerType==='touch') && this.navigation==='fly' && this.drag){
        const dx=e.clientX-this.drag.x,dy=e.clientY-this.drag.y;
        const angles=new THREE.Euler().setFromQuaternion(this.camera.quaternion,'YXZ');
        angles.y-=dx*.004;angles.x=Math.max(-1.55,Math.min(1.55,angles.x-dy*.004));
        this.camera.quaternion.setFromEuler(angles);this.dirty=true;
        this.drag={x:e.clientX,y:e.clientY};
      }
    });
    const release=(e,cancelled=false)=>{
      if(!cancelled&&!this.touchGesture&&this.down && Math.hypot(e.clientX-this.down.x,e.clientY-this.down.y)<5 && this.meshes){
        const box=this.canvas.getBoundingClientRect();
        const ray=new THREE.Raycaster();ray.setFromCamera(new THREE.Vector2((e.clientX-box.left)/box.width*2-1,-(e.clientY-box.top)/box.height*2+1),this.camera);
        const hit=ray.intersectObjects(this.meshes)[0];if(hit)onPick(hit.object.userData.faceCells[hit.faceIndex]);
      }
      this.touches.delete(e.pointerId);this.down=null;this.drag=null;
      if(!this.touches.size)this.touchGesture=false;
    };
    this.canvas.addEventListener('pointerup',e=>release(e));
    this.canvas.addEventListener('pointercancel',e=>release(e,true));
    this.canvas.addEventListener('lostpointercapture',e=>release(e,true));
    this.lastTime=performance.now();this.frameId=requestAnimationFrame(t=>this.frame(t));
  }
  dispose(){
    this.disposed=true;
    cancelAnimationFrame(this.frameId);
    this.events.abort();
    this.observer.disconnect();
    this.controls.dispose();
    if(this.group)disposeModel(this.group);
    this.renderer.dispose();
    this.renderer.forceContextLoss();
    this.doc=this.meshes=this.group=null;
  }
  resize(){
    const {width,height}=this.canvas.parentElement.getBoundingClientRect();
    if(width<=0||height<=0)return;
    if(this.sleeping && !this.disposed) {
      this.sleeping=false;this.lastTime=performance.now();
      this.frameId=requestAnimationFrame(t=>this.frame(t));
    }
    if(width===this.width && height===this.height)return;
    this.width=width;this.height=height;
    const narrower=width/height<this.camera.aspect;
    this.renderer.setSize(width,height,false);this.camera.aspect=width/height;
    if(narrower && this.doc && !this.moved)this.preset(this.view);
    if(this.camera.isOrthographicCamera){
      const halfHeight=(this.camera.top-this.camera.bottom)/2;
      this.camera.left=-halfHeight*this.camera.aspect;this.camera.right=halfHeight*this.camera.aspect;
    }
    this.camera.updateProjectionMatrix();this.dirty=true;
  }
  update(doc,layer,mode=this.mode,selection=null,keepCamera=false){
    this.doc=doc;this.layer=layer;this.mode=mode;
    if(this.group){this.scene.remove(this.group);disposeModel(this.group);}
    const built=modelGeometry(doc,layer,mode,selection);
    this.group=built.group;this.scene.add(this.group);
    this.cells=built.cells;this.meshes=built.meshes;
    const {box,side,w,d}=built;
    this.canvas.dataset.pieceCount=String(this.meshes.length);
    // Ground lattice is a guide, not physical geometry or a supporting part.
    const guides=[];
    for(let x=0;x<=doc.width_cells;x++)guides.push(x*side,-.3,0,x*side,-.3,d);
    for(let y=0;y<=doc.depth_cells;y++)guides.push(0,-.3,y*side,w,-.3,y*side);
    const grid=new THREE.BufferGeometry();grid.setAttribute('position',new THREE.Float32BufferAttribute(guides,3));
    this.group.add(new THREE.LineSegments(grid,new THREE.LineBasicMaterial({color:0xc1cbb7})));
    this.group.add(new THREE.AxesHelper(Math.min(w,d)*.15));
    this.bounds=box;box.getCenter(this.center);this.radius=Math.max(box.getSize(new THREE.Vector3()).length()/2,side*2);
    if(!keepCamera)this.controls.target.copy(this.center);
    document.querySelector('#empty-view').hidden=this.cells.length>0;
    if(!keepCamera)this.preset(this.view);
    this.dirty=true;
  }
  preset(view){
    this.moved=false;
    const vectors={iso:[1,.9,1],front:[0,0,-1],back:[0,0,1],left:[-1,0,0],right:[1,0,0],top:[0,1,0],bottom:[0,-1,0]};
    this.view=vectors[view]?view:'iso';
    // Directional inspection is truly orthographic: a high floating tile must
    // project onto the same XY grid coordinate as a tile near the ground.
    const perspective=this.view==='iso'||this.navigation==='fly';
    if(perspective!==!!this.camera.isPerspectiveCamera){
      const aspect=this.camera.aspect;
      this.camera=perspective?new THREE.PerspectiveCamera(38,aspect,.01,20000):new THREE.OrthographicCamera(-1,1,1,-1,.01,20000);
      this.camera.aspect=aspect;this.controls.object=this.camera;
    }
    const direction=new THREE.Vector3(...vectors[this.view]).normalize();
    const fov=38*Math.PI/180,fit=Math.min(fov,2*Math.atan(Math.tan(fov/2)*this.camera.aspect));
    const distance=this.radius/Math.sin(fit/2)*1.08;
    this.camera.zoom=1;
    this.camera.up.set(0,1,0);
    if(this.view==='top')this.camera.up.set(0,0,-1);
    if(this.view==='bottom')this.camera.up.set(0,0,1);
    this.camera.position.copy(this.center).addScaledVector(direction,distance);
    this.camera.near=perspective && this.navigation==='orbit'
      ?Math.max(.01,this.radius/1000):Math.max(.0001,this.doc?this.doc.thickness_um/1000/100:0.01);
    this.camera.far=distance+this.radius*20;
    this.camera.updateProjectionMatrix();this.camera.lookAt(this.center);
    if(!perspective && this.bounds){
      const inverse=this.camera.quaternion.clone().invert();let extentX=1,extentY=1;
      for(const x of [this.bounds.min.x,this.bounds.max.x])for(const y of [this.bounds.min.y,this.bounds.max.y])for(const z of [this.bounds.min.z,this.bounds.max.z]){
        const p=new THREE.Vector3(x,y,z).sub(this.center).applyQuaternion(inverse);
        extentX=Math.max(extentX,Math.abs(p.x));extentY=Math.max(extentY,Math.abs(p.y));
      }
      const halfHeight=Math.max(extentY,extentX/this.camera.aspect)*1.15;
      this.camera.top=halfHeight;this.camera.bottom=-halfHeight;
      this.camera.left=-halfHeight*this.camera.aspect;this.camera.right=halfHeight*this.camera.aspect;
      this.camera.updateProjectionMatrix();
    }
    this.controls.target.copy(this.center);this.controls.update();
    document.querySelector('#viewer-camera').dataset.view=this.view;
    document.querySelectorAll('[data-view-button]').forEach(b=>{
      b.dataset.current=String(b.dataset.viewButton===this.view);
      b.setAttribute('aria-pressed',b.dataset.viewButton===this.view);
    });
    this.dirty=true;
  }
  setNavigation(mode){
    this.navigation=mode;this.controls.enabled=mode==='orbit';this.keys.clear();this.touches.clear();this.down=null;this.drag=null;this.touchGesture=false;
    this.preset(this.view);
    for(const name of ['orbit','fly'])document.querySelector('#mode-'+name).setAttribute('aria-pressed',name===mode);
    this.canvas.setAttribute('aria-label',mode==='fly'?'Fly through the model: WASD move, Q/E rise and descend, Z/C turn, drag to look.':'Interactive 3D cardboard model: drag to orbit, right-drag to pan, scroll to zoom.');
    document.querySelector('#camera-help').textContent=mode==='fly'?'Click canvas, then WASD to move \u00b7 Q/E down/up \u00b7 Z/C turn \u00b7 Drag to look \u00b7 Two fingers pan / pinch to move':'Drag to orbit \u00b7 Right-drag to pan \u00b7 Scroll to zoom \u00b7 Two fingers pan / pinch to zoom';
  }
  frame(time){
    if(this.disposed)return;
    const dt=Math.min((time-this.lastTime)/1000,.05);this.lastTime=time;
    if(!this.canvas.clientWidth){this.keys.clear();this.sleeping=true;return;}
    if(this.navigation==='orbit')this.controls.update();
    else if(this.keys.size){
      this.moved=true;
      const speed=this.radius*1.3*dt;
      const k=this.keys;
      this.camera.translateZ(((k.has('s')?1:0)-(k.has('w')?1:0))*speed);
      this.camera.translateX(((k.has('d')?1:0)-(k.has('a')?1:0))*speed);
      this.camera.position.y+=((k.has('e')?1:0)-(k.has('q')?1:0))*speed;
      if(k.has('z')||k.has('c'))this.camera.rotateOnWorldAxis(new THREE.Vector3(0,1,0),((k.has('z')?1:0)-(k.has('c')?1:0))*dt);
      if(k.has('arrowleft')||k.has('arrowright'))this.camera.rotateY(((k.has('arrowleft')?1:0)-(k.has('arrowright')?1:0))*dt);
      if(k.has('arrowup')||k.has('arrowdown'))this.camera.rotateX(((k.has('arrowup')?1:0)-(k.has('arrowdown')?1:0))*dt);
      this.dirty=true;
    }
    if(this.dirty && this.doc){
      this.renderer.render(this.scene,this.camera);
      this.canvas.dataset.renderVersion=String(++this.version);this.status.textContent='Ready';this.dirty=false;
    }
    this.frameId=requestAnimationFrame(t=>this.frame(t));
  }
}
