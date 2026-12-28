import * as THREE from './vendor/three.module.js';
import {CanvasPreview} from './canvas-preview.js';

// Keep graphics availability separate from the document and save queue.
// One surface per viewer, reused across edits, angle changes and cutaways.
export class PreviewRenderer {
  constructor(canvas,status,redraw) {
    this.canvas=canvas;
    this.status=status;
    this.events=new AbortController();
    const options={signal:this.events.signal};
    const settings={alpha:true,antialias:true,preserveDrawingBuffer:true};
    let context;
    try {
      // Check the actual drawing surface. A separate capability probe can
      // succeed even if the browser will not allocate the second viewer.
      context=canvas.getContext('webgl2',settings);
      if (context && !context.isContextLost()) {
        this.gl=new THREE.WebGLRenderer({canvas,context,...settings});
        this.gl.setPixelRatio(Math.min(devicePixelRatio,2));
        this.gl.setClearColor(0xe8ebe2);
        this.gl.outputColorSpace=THREE.SRGBColorSpace;
      }
    } catch {
      // Privacy policies can throw instead of returning a null context.
      this.gl?.dispose();
      this.gl=null;
    }
    if (!this.gl) {
      this.software(!!context);
      return;
    }
    this.mode('webgl2');
    canvas.addEventListener('webglcontextlost',event=>{
      event.preventDefault();
      this.software(true);
      redraw();
    },options);
    canvas.addEventListener('webglcontextrestored',()=>{
      // Three.js has rebuilt its buffers by the time this listener runs.
      if (!this.gl || this.gl.getContext().isContextLost()) return;
      this.removeOverlay();
      this.cpu=null;
      this.mode('webgl2');
      if (this.w) this.resize(this.w,this.h);
      redraw();
    },options);
  }

  mode(value) {
    this.backend=this.canvas.dataset.renderer=value;
    this.status.dataset.renderer=value;
    this.status.title=value==='canvas2d'
      ? 'WebGL 2 is unavailable. This preview uses the CPU. Your design and exports are unchanged.'
      : value==='none' ? 'Preview unavailable. You can still edit, save and fabricate.' : '';
  }

  removeOverlay() {
    this.overlay?.remove();
    this.overlay=null;
  }

  software(needsOverlay) {
    if (this.cpu || this.backend==='none') return;
    try {
      // An existing WebGL canvas cannot switch context types. The temporary
      // canvas shares its bounds. Input and camera controls stay on the original.
      if (needsOverlay) {
        this.overlay=document.createElement('canvas');
        this.overlay.className='preview-recovery';
        this.overlay.setAttribute('aria-hidden','true');
        this.canvas.after(this.overlay);
      }
      this.cpu=new CanvasPreview(this.overlay || this.canvas);
      this.mode('canvas2d');
      if (this.w) this.cpu.resize(this.w,this.h);
    } catch {
      this.unavailable();
    }
  }

  unavailable() {
    this.removeOverlay();
    this.cpu=null;
    this.mode('none');
    this.status.textContent='Preview off';
    this.overlay=document.createElement('div');
    this.overlay.className='preview-unavailable';
    this.overlay.setAttribute('role','status');
    this.overlay.textContent='Preview unavailable. You can still draw on the grid, save and export your project.';
    this.canvas.after(this.overlay);
  }

  resize(width,height) {
    this.w=width;
    this.h=height;
    if (this.backend==='webgl2') {
      try {
        this.gl.setSize(width,height,false);
      } catch {
        this.software(true);
      }
    } else if (this.cpu) {
      try { this.cpu.resize(width,height); }
      catch { this.unavailable(); }
    }
  }

  render(scene,views,label='Ready') {
    if (this.backend==='webgl2') {
      const gl=this.gl;
      try {
        if (gl.getContext().isContextLost()) this.software(true);
        else {
          if (views.length>1) {
            gl.setScissorTest(false);
            gl.setViewport(0,0,this.w,this.h);
            gl.clear();
            gl.setScissorTest(true);
          }
          for (const {x,y,w,h,camera} of views) {
            gl.setViewport(x,y,w,h);
            if (views.length>1) gl.setScissor(x,y,w,h);
            gl.render(scene,camera);
          }
          if (views.length>1) gl.setScissorTest(false);
          this.status.textContent=label;
          return;
        }
      } catch {
        this.software(true);
      }
    }
    if (this.cpu) {
      try {
        this.cpu.draw(scene,views);
        this.status.textContent='CPU preview';
      } catch {
        this.unavailable();
      }
    }
  }

  dispose() {
    this.events.abort();
    this.removeOverlay();
    this.cpu=null;
    delete this.canvas.dataset.renderer;
    delete this.status.dataset.renderer;
    this.status.title='';
    this.gl?.dispose();
    if (this.gl && !this.gl.getContext().isContextLost()) this.gl.forceContextLoss();
  }
}
