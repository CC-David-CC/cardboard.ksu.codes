import * as THREE from './vendor/three.module.js';
import {modelGeometry,disposeModel} from './geometry.js';

// A single renderer serves the whole gallery; cards keep PNG snapshots of the
// same physical meshes used by the editor, rather than allocating WebGL contexts.
export async function thumbnails(items){
  const renderer=new THREE.WebGLRenderer({antialias:true,preserveDrawingBuffer:true});
  renderer.setSize(720,480);renderer.setClearColor(0xe8ebe2);
  renderer.outputColorSpace=THREE.SRGBColorSpace;
  const scene=new THREE.Scene();
  scene.add(new THREE.HemisphereLight(0xfff9e9,0x68715d,2.7));
  const light=new THREE.DirectionalLight(0xffffff,3.2);light.position.set(-200,500,-100);scene.add(light);
  try{
    for(const {image,document:doc} of items){
      await new Promise(requestAnimationFrame);
      const top=Math.max(0,...Object.keys(doc.layers).map(Number));
      const {group,box}=modelGeometry(doc,top,'all');scene.add(group);
      const center=box.getCenter(new THREE.Vector3());
      const camera=new THREE.OrthographicCamera(-1,1,1,-1,.01,5000);
      camera.position.copy(center).add(new THREE.Vector3(1,1,1).normalize().multiplyScalar(1500));camera.lookAt(center);
      const inverse=camera.quaternion.clone().invert();let ex=1,ey=1;
      for(const x of [box.min.x,box.max.x])for(const y of [box.min.y,box.max.y])for(const z of [box.min.z,box.max.z]){
        const point=new THREE.Vector3(x,y,z).sub(center).applyQuaternion(inverse);ex=Math.max(ex,Math.abs(point.x));ey=Math.max(ey,Math.abs(point.y));
      }
      const half=Math.max(ey,ex/1.5)*1.09;
      camera.left=-half*1.5;camera.right=half*1.5;camera.top=half;camera.bottom=-half;camera.updateProjectionMatrix();
      renderer.render(scene,camera);image.src=renderer.domElement.toDataURL('image/png');
      image.dataset.ready='true';scene.remove(group);disposeModel(group);
    }
  }finally{renderer.dispose();renderer.forceContextLoss();}
}
