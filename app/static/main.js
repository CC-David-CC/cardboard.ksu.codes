import {layerPieces} from './pieces.js';
const $=id=>document.getElementById(id);
const clone=x=>structuredClone(x);
let project,doc,viewer,tiledViewer,dirty=false,layer=0,tool='paint',mode='through',selection=null,editGeneration=0,saving=false;
let savePromise=null,saveTicker=null,nextSaveAt=null,lastEditAt=0,saveBlocked=false,saveError='',strokeValue=true;
const SAVE_INTERVAL=30000,EDIT_IDLE=2000;
const viewOrder=['iso','top','front','right','back','left','bottom'];
const past=[],future=[];let dragging=false,strokeRemembered=false;
let messageTimer;
function message(text){$('message').textContent=text;$('message').hidden=false;clearTimeout(messageTimer);messageTimer=setTimeout(()=>$('message').hidden=true,9000);}
async function request(path,method='GET',body){
  const r=await fetch(path,{method,headers:{'Content-Type':'application/json'},...(body?{body:JSON.stringify(body)}:{})});
  const value=await r.json();if(!r.ok){const error=new Error(typeof value.detail==='string'?value.detail:JSON.stringify(value.detail));error.status=r.status;throw error;}return value;
}
const api=(path,method='GET',body)=>request('/api/projects'+path,method,body);
function safe(fn){return async(...args)=>{try{await fn(...args);}catch(e){message(e.message);}};}
function occupied(){return doc.layers[String(layer)]||[];}
function maxLayers(){return Math.floor(304800/doc.thickness_um);}
function quantity(n,word){return `${n} ${word}${n===1?'':'s'}`;}
function remember(){past.push(clone(doc));if(past.length>150)past.shift();future.length=0;}
function stopSaveClock(){clearInterval(saveTicker);saveTicker=null;nextSaveAt=null;}
function saveStatus(){
  $('save-status').textContent=saving?'Saving…':saveError?'Not saved — '+saveError:dirty?'Unsaved changes':'Saved';
  const countdown=$('save-countdown');
  countdown.hidden=saving||nextSaveAt===null;
  if(!countdown.hidden){
    const remaining=Math.max(nextSaveAt,dirty?lastEditAt+EDIT_IDLE:0)-performance.now();
    countdown.textContent=dirty&&dragging&&remaining<=0?'Waiting for editing to pause…':`${dirty?'Autosave':'Next save check'} in ${Math.max(0,Math.ceil(remaining/1000))}s`;
  }
}
function tickSave(){
  if(nextSaveAt===null)return;
  const now=performance.now();
  if(now>=nextSaveAt){
    if(!dirty){stopSaveClock();}
    else if(!dragging&&now-lastEditAt>=EDIT_IDLE){
      stopSaveClock();save({automatic:true}).catch(e=>message(e.message));return;
    }
  }
  saveStatus();
}
function queueSave(){
  if(saving||saveBlocked)return;
  if(nextSaveAt===null)nextSaveAt=performance.now()+SAVE_INTERVAL;
  if(saveTicker===null)saveTicker=setInterval(tickSave,250);
  saveStatus();
}
function editActivity(){lastEditAt=performance.now();if(project)saveStatus();}
function changed(){editGeneration++;dirty=true;editActivity();render();queueSave();}
function url(){const q=new URLSearchParams({view:viewer.view,layer:String(layer),mode,nav:viewer.navigation});q.set('explore',$('explorer').hidden?'off':'on');history.replaceState(null,'','?'+q);}
function openExplorer(view){
  $('explorer').hidden=false;viewer.resize();viewer.preset(view||viewer.view);url();
  $('explorer').scrollIntoView({behavior:'instant',block:'start'});viewer.canvas.focus({preventScroll:true});
}
function setLayer(value){
  const n=Number(value);layer=Number.isInteger(n)?Math.max(0,Math.min(maxLayers()-1,n)):0;
  $('layer-number').value=layer;selection=null;render();url();
}
function grid(){
  const container=$('grid-editor');
  if(container.childElementCount!==doc.width_cells*doc.depth_cells){
    container.replaceChildren();container.style.gridTemplateColumns=`repeat(${doc.width_cells},minmax(0,1fr))`;
    container.style.setProperty('--grid-ratio',`${doc.width_cells}/${doc.depth_cells}`);
    for(let y=0;y<doc.depth_cells;y++)for(let x=0;x<doc.width_cells;x++){
      const button=document.createElement('button');button.type='button';button.dataset.testid=`cell-${x}-${y}`;button.dataset.x=x;button.dataset.y=y;
      button.classList.toggle('major',x%4===0||y%4===0);button.setAttribute('role','gridcell');
      button.addEventListener('pointerdown',e=>{
        if(e.button!==0)return;dragging=true;strokeRemembered=false;
        strokeValue=tool!=='erase'&&!occupied().some(c=>c[0]===x&&c[1]===y);applyCell(x,y,strokeValue);
      });
      button.addEventListener('pointerenter',()=>{if(dragging)applyCell(x,y,strokeValue);});
      // Pointer clicks were handled on pointerdown. Keyboard/assistive clicks
      // have detail=0, and toggle exactly once here.
      button.addEventListener('click',e=>{if(e.detail===0){strokeRemembered=false;applyCell(x,y,tool!=='erase'&&!occupied().some(c=>c[0]===x&&c[1]===y));}});
      container.append(button);
    }
  }
  const filled=new Set(occupied().map(([x,y])=>`${x},${y}`));
  for(const b of container.children){const x=+b.dataset.x,y=+b.dataset.y,on=filled.has(`${x},${y}`);b.setAttribute('aria-pressed',on);b.setAttribute('aria-label',`Column ${x}, row ${y}, layer ${layer}: ${on?'occupied':'empty'}`);b.classList.toggle('selected',!!selection && selection.x===x && selection.y===y && selection.z===layer);}
}
function applyCell(x,y,value){
  const cells=occupied(),index=cells.findIndex(c=>c[0]===x && c[1]===y);
  if((index>=0)===value)return;
  if(!strokeRemembered){remember();strokeRemembered=true;}
  const next=clone(cells);if(value)next.push([x,y]);else next.splice(index,1);
  next.sort((a,b)=>a[1]-b[1]||a[0]-b[0]);
  if(next.length)doc.layers[layer]=next;else delete doc.layers[layer];
  selection={x,y,z:layer};changed();
}
function render(){
  grid();$('project-title').textContent=doc.name;
  $('selection-info').textContent=selection?`Selected: X ${selection.x}, Y ${selection.y}, layer ${selection.z}`:'Select a tile in 3D to locate it here.';
  const total=Object.values(doc.layers).reduce((n,c)=>n+c.length,0);
  const pieceTotal=Object.values(doc.layers).reduce((n,c)=>n+layerPieces(c).length,0);
  const indices=Object.keys(doc.layers).map(Number);
  const height=indices.length?(Math.max(...indices)+1)*doc.thickness_um:0;
  $('tile-total').textContent=total;
  $('piece-total').textContent=pieceTotal;
  $('footprint').textContent=`${doc.width_cells*doc.tile_size_um/25400} × ${doc.depth_cells*doc.tile_size_um/25400} in`;
  $('height').textContent=`${height/1000} mm`;
  $('remaining').textContent=`${(304800-height)/1000} mm`;
  $('material').textContent=`${doc.thickness_um/1000} mm / ${maxLayers()}`;
  $('layer-caption').textContent=`${quantity(layerPieces(occupied()).length,'piece')} · ${quantity(occupied().length,'cell')} · Z = ${layer*doc.thickness_um/1000} mm`;
  $('layer-number').max=maxLayers()-1;$('layer-number').value=layer;
  $('layer-previous').disabled=layer<=0;$('layer-next').disabled=layer>=maxLayers()-1;
  $('undo').disabled=!past.length;$('redo').disabled=!future.length;
  const approved=!dirty && project.approved_revision===project.revision;
  $('approval-status').textContent=approved?`Approved · revision ${project.revision}`:project.approved_revision?`Draft (approved r${project.approved_revision} preserved)`:'Draft · ready for review';
  $('review-summary').textContent=`${pieceTotal} cut pieces · ${total} builder cells · ${indices.length} layers · ${height/1000} mm high. ${dirty?'Autosave waits for a pause in editing, at most every 30 seconds.':`Saved revision ${project.revision}. Review the continuous shapes and draft PDF before approval.`}`;
  $('approval-digest').textContent=project.approved_sha256?`Approved r${project.approved_revision} SHA-256: ${project.approved_sha256}`:'';
  $('approve').textContent=dirty?'Approve current design':approved?`Approved r${project.revision}`:`Approve revision ${project.revision}`;
  $('approve').disabled=approved;
  $('download-draft-pdf').href=`/api/projects/${project.id}/plans.pdf?version=draft`;
  for(const [id,path] of [['download-approved-pdf','plans.pdf'],['download-approved-bundle','bundle.zip']]){
    $(id).hidden=!project.approved_revision;$(id).href=`/api/projects/${project.id}/${path}?version=approved`;
  }
  document.querySelectorAll('[data-layer-mode]').forEach(b=>b.setAttribute('aria-pressed',b.dataset.layerMode===mode));
  viewer.update(doc,layer,mode,selection);
  tiledViewer.update(doc,layer,mode,selection);
}
async function save({automatic=false}={}){
  if(savePromise){await savePromise;if(dirty&&!automatic)return save();return;}
  if(!dirty)return;
  stopSaveClock();saving=true;saveStatus();
  const generation=editGeneration;
  savePromise=(async()=>{
    try{
      project=await api('/'+project.id,'PUT',{expected_revision:project.revision,document:clone(doc)});
      if(generation===editGeneration){doc=clone(project.document);dirty=false;}
      else{dirty=true;}
      saveBlocked=false;saveError='';render();
    }catch(e){saveBlocked=e.status===409;saveError=e.message;throw e;}
  })();
  try{await savePromise;}finally{saving=false;savePromise=null;queueSave();saveStatus();}
  // Deliberate save/approve/navigation drains edits made during the request.
  // Background autosave always waits another full interval before trying again.
  if(dirty&&!saveBlocked&&!automatic)return save();
}
async function init(){
  const {user}=await request('/api/auth/me');
  setupAccount(user);
  const route=location.pathname;
  if(route==='/login'||route==='/signup'){initAuth(route==='/signup',user);return;}
  if(route==='/'){await home(user);return;}
  if(route==='/catalog'){await catalog();return;}
  if(!user){location.replace('/login?next='+encodeURIComponent(route+location.search));return;}
  if(route==='/my-projects'){await library();return;}
  const id=location.pathname.match(/^\/projects\/([0-9a-f]{32})$/)?.[1];
  if(!id){
    if(route!=='/new')throw new Error('Page not found.');
    $('landing').hidden=false;
    const form=$('new-form');
    let previousTile=+form.elements.tile.value;
    const size=e=>{
      const tile=+form.elements.tile.value,max=Math.floor(304800/tile);
      if(e?.target===form.elements.tile){for(const name of ['width','depth'])form.elements[name].value=Math.max(1,Math.floor(+form.elements[name].value*previousTile/tile));previousTile=tile;}
      for(const name of ['width','depth']){form.elements[name].max=max;if(+form.elements[name].value>max)form.elements[name].value=max;}
      $('new-size').textContent=`${+form.elements.width.value*tile/25400} × ${+form.elements.depth.value*tile/25400} inches · ${Math.floor(304800/Math.round(+form.elements.thickness.value*1000))} available layers`;
    };
    form.addEventListener('input',size);size();
    form.addEventListener('submit',safe(async e=>{
      e.preventDefault();const f=form.elements;
      const p=await api('','POST',{name:f.name.value,tile_size_um:+f.tile.value,thickness_um:Math.round(+f.thickness.value*1000),width_cells:+f.width.value,depth_cells:+f.depth.value,layers:{}});
      location.href='/projects/'+p.id;
    }));return;
  }
  project=await api('/'+id);doc=clone(project.document);$('editor').hidden=false;
  const [{Viewer},{TiledViewer}]=await Promise.all([import('./viewer.js'),import('./tiled-viewer.js')]);
  const query=new URLSearchParams(location.search),n=query.has('layer')?Number(query.get('layer')):Math.max(0,...Object.keys(doc.layers).map(Number));
  layer=Number.isInteger(n)?Math.max(0,Math.min(maxLayers()-1,n)):0;
  mode=['all','single','through','exploded'].includes(query.get('mode'))?query.get('mode'):'through';
  for(const view of viewOrder){
    const b=document.createElement('button');b.textContent=view==='iso'?'Isometric':view[0].toUpperCase()+view.slice(1);b.dataset.testid='view-'+view;b.dataset.viewButton=view;b.setAttribute('aria-pressed',view==='iso');
    b.onclick=()=>{viewer.preset(view);url();};$('camera-tools').append(b);
  }
  for(const name of ['all','single','through','exploded']){
    const b=document.createElement('button');b.textContent=name[0].toUpperCase()+name.slice(1);b.dataset.testid='layers-'+name;b.dataset.layerMode=name;b.setAttribute('aria-pressed',name===mode);
    b.onclick=()=>{mode=name;render();url();};$('layer-modes').append(b);
  }
  const onPick=cell=>{selection=cell;layer=cell.z;$('layer-number').value=layer;$('selection-info').textContent=`Selected: X ${cell.x}, Y ${cell.y}, layer ${cell.z}`;render();url();};
  viewer=new Viewer(onPick);tiledViewer=new TiledViewer(onPick,openExplorer);
  viewer.view=['iso','top','front','right','back','left','bottom'].includes(query.get('view'))?query.get('view'):'iso';
  $('rename').value=doc.name;
  $('editor').addEventListener('input',editActivity);
  $('rename').addEventListener('change',()=>{const value=$('rename').value.trim();if(!value){$('rename').value=doc.name;return;}remember();doc.name=value;changed();});
  for(const name of ['paint','erase'])$('tool-'+name).onclick=()=>{tool=name;for(const t of ['paint','erase'])$('tool-'+t).setAttribute('aria-pressed',t===tool);};
  $('layer-number').onchange=e=>setLayer(e.target.value);
  $('layer-number').onkeydown=e=>{if(e.key==='Enter'){e.preventDefault();setLayer(e.target.value);}};
  $('layer-next').onclick=()=>setLayer(layer+1);$('layer-previous').onclick=()=>setLayer(layer-1);
  function nextEmpty(){let z=layer+1;while(z<maxLayers() && doc.layers[z]?.length)z++;return z;}
  $('layer-add').onclick=()=>{const z=nextEmpty();if(z>=maxLayers()){message('No empty layer remains above this one.');return;}setLayer(z);};
  $('layer-duplicate').onclick=()=>{const z=nextEmpty();if(z>=maxLayers()){message('No valid layer remains above this one.');return;}remember();const cells=clone(occupied());if(cells.length)doc.layers[z]=cells;layer=z;selection=null;changed();url();};
  $('undo').onclick=()=>{if(!past.length)return;future.push(clone(doc));doc=past.pop();$('rename').value=doc.name;changed();};
  $('redo').onclick=()=>{if(!future.length)return;past.push(clone(doc));doc=future.pop();$('rename').value=doc.name;changed();};
  $('approve').onclick=safe(async()=>{
    await save();if(dirty||saving)throw new Error('Finish the current edit before approving.');
    const approval=await api('/'+id+'/approve','POST',{expected_revision:project.revision});
    project=project.revision>approval.revision?{...project,approved_revision:approval.approved_revision,approved_sha256:approval.approved_sha256}:approval;render();
  });
  $('download-draft-pdf').onclick=safe(async e=>{if(dirty||saving){e.preventDefault();await save();const a=document.createElement('a');a.href=$('download-draft-pdf').href;a.download='plans.pdf';a.click();}});
  for(const nav of ['orbit','fly'])$('mode-'+nav).onclick=()=>{viewer.setNavigation(nav);url();};
  $('open-explorer').onclick=()=>openExplorer();
  $('close-explorer').onclick=safe(async()=>{if(document.fullscreenElement)await document.exitFullscreen();viewer.keys.clear();viewer.canvas.blur();$('explorer').hidden=true;url();$('open-explorer').focus();});
  $('fullscreen').onclick=safe(async()=>{if(document.fullscreenElement)await document.exitFullscreen();else await $('explorer').requestFullscreen();});
  document.addEventListener('fullscreenchange',()=>{$('fullscreen').textContent=document.fullscreenElement?'Exit fullscreen':'Fullscreen';viewer.keys.clear();requestAnimationFrame(()=>{viewer.resize();if(document.fullscreenElement)viewer.canvas.focus({preventScroll:true});});});
  $('reset-camera').onclick=()=>viewer.preset('iso');
  const endStroke=()=>{if(dragging)editActivity();dragging=false;strokeRemembered=false;};
  window.addEventListener('pointerup',endStroke);
  window.addEventListener('pointercancel',endStroke);
  window.addEventListener('blur',endStroke);
  window.addEventListener('beforeunload',e=>{if(dirty){e.preventDefault();e.returnValue='';}});
  window.addEventListener('keydown',e=>{
    if((e.ctrlKey||e.metaKey) && !['INPUT','TEXTAREA'].includes(document.activeElement.tagName)){
      if(e.key.toLowerCase()==='z'){e.preventDefault();$(e.shiftKey?'redo':'undo').click();}
      if(e.key.toLowerCase()==='s'){e.preventDefault();safe(save)();}
    }
  });
  render();viewer.resize();viewer.setNavigation(query.get('nav')==='orbit'?'orbit':'fly');
  if(query.get('explore')==='on'||(query.has('view')&&query.get('explore')!=='off'))openExplorer(viewer.view);
}
let accountUser;
function setupAccount(user){
  accountUser=user;
  const nav=$('account-nav');
  if(user){
    const label=document.createElement('span');label.className='account-name';label.textContent=user.username;nav.append(label);
    const logout=document.createElement('button');logout.textContent='Log out';logout.dataset.testid='logout';
    logout.onclick=safe(async()=>{logout.disabled=true;try{if(project)await save();await request('/api/auth/logout','POST');location.href='/';}finally{logout.disabled=false;}});nav.append(logout);
  }else{
    for(const [href,text] of [['/login','Log in'],['/signup','Sign up']]){const a=document.createElement('a');a.href=href;a.textContent=text;nav.append(a);}
  }
  // Flush pending edits before internal navigation without adding a Save button.
  document.querySelectorAll('a[href^="/"]').forEach(a=>a.addEventListener('click',safe(async e=>{
    if(project&&(dirty||saving)&&!a.download&&!e.ctrlKey&&!e.metaKey){e.preventDefault();await save();location.href=a.href;}
  })));
}
function destination(){
  const next=new URLSearchParams(location.search).get('next')||'/my-projects';
  return /^\/(my-projects|new|catalog|projects\/[0-9a-f]{32})(\?[^#]*)?$/.test(next)||/^\/\?example=[a-z-]+$/.test(next)?next:'/my-projects';
}
function initAuth(signup,user){
  if(user){location.replace(destination());return;}
  $('auth').hidden=false;$('auth-title').textContent=signup?'Make yourself at home.':'Welcome back.';
  $('auth-description').textContent=signup?'A username, a password, and a shelf for your ideas.':'Your next cardboard idea is waiting.';
  const form=$('auth-form');form.elements.password.autocomplete=signup?'new-password':'current-password';
  const submit=form.querySelector('button');submit.textContent=signup?'Create account':'Log in';
  const link=document.createElement('a');link.href=(signup?'/login':'/signup')+'?next='+encodeURIComponent(destination());link.textContent=signup?'Already have an account? Log in':'New here? Create an account';$('auth-switch').append(link);
  form.addEventListener('submit',async e=>{
    e.preventDefault();submit.disabled=true;$('auth-error').hidden=true;
    try{await request('/api/auth/'+(signup?'signup':'login'),'POST',{username:form.elements.username.value,password:form.elements.password.value});form.elements.password.value='';location.href=destination();}
    catch(error){$('auth-error').textContent=error.message;$('auth-error').hidden=false;}finally{submit.disabled=false;}
  });
}
async function openExample(id){
  if(!accountUser){location.href='/signup?next='+encodeURIComponent('/?example='+id);return;}
  const p=await request('/api/examples/'+id+'/copy','POST');location.href='/projects/'+p.id;
}
async function openCatalog(id,plans=false){
  if(!accountUser){location.href='/signup?next='+encodeURIComponent('/catalog?design='+id+(plans?'&plans=1':''));return;}
  const examples=await request('/api/examples');
  const path=examples.some(e=>e.id===id)?'/api/examples/':'/api/catalog/';
  const p=await request(path+id+'/copy','POST');location.href=plans?'/api/projects/'+p.id+'/plans.pdf?version=draft':'/projects/'+p.id;
}
async function cards(container,items,examples=false,isCatalog=false){
  container.replaceChildren();const loads=[];
  for(const item of items){
    const isExample=examples||item.kind==='example';
    const card=document.createElement('article');card.className='project-card';card.dataset.projectId=item.id;
    const link=document.createElement('a');link.className='preview-link';link.href=isExample?'/?example='+item.id:isCatalog?'/catalog?design='+item.id:'/projects/'+item.id;
    link.setAttribute('aria-label',(isExample||isCatalog?'Copy design: ':'Edit ')+item.document.name);
    if(isExample)link.onclick=safe(async e=>{e.preventDefault();await openCatalog(item.id);});
    if(isCatalog&&!isExample)link.onclick=safe(async e=>{e.preventDefault();await openCatalog(item.id);});
    const image=document.createElement('img');image.width=720;image.height=480;image.alt='Isometric view of '+item.document.name;image.dataset.testid='project-preview';link.append(image);card.append(link);
    if(isExample){
      image.src='/static/previews/'+encodeURIComponent(item.id)+'.png';
      loads.push(image.decode().then(()=>{image.dataset.ready='true';}));
    }
    const body=document.createElement('div');body.className='project-card-body';
    const tag=document.createElement('p');tag.className='eyebrow';tag.textContent=isExample?item.category:item.approved_revision===item.revision?'APPROVED / R'+item.revision:'DRAFT / R'+item.revision;
    const title=document.createElement('h3');const titleLink=document.createElement('a');titleLink.href=link.href;titleLink.textContent=item.document.name;if(isExample||isCatalog)titleLink.onclick=link.onclick;title.append(titleLink);
    const author=document.createElement('p');author.className='project-author';author.textContent='by '+(item.username||'Cardboard Studio');
    const description=document.createElement('p');description.className='card-description';description.textContent=isExample?item.description:'Edited '+new Date(item.updated_at*1000).toLocaleString();
    const layers=Object.keys(item.document.layers).length;const meta=document.createElement('p');meta.className='hint';meta.textContent=`${layers} layers \u00b7 ${item.document.width_cells*item.document.tile_size_um/25400} \u00d7 ${item.document.depth_cells*item.document.tile_size_um/25400} in`;
    const action=document.createElement('a');action.className='card-action';action.href=link.href;action.textContent=isExample||isCatalog?(accountUser?'Edit a copy \u2192':'Sign up to edit this design \u2192'):'Continue editing \u2192';if(isExample||isCatalog)action.onclick=link.onclick;
    body.append(tag,title);if(isCatalog||isExample)body.append(author);body.append(description,meta,action);
    if(isExample||isCatalog){const print=document.createElement('a');print.className='card-print';print.textContent=accountUser?'Get printable plans':'Sign up for printable plans';print.href='/catalog?design='+item.id+'&plans=1';print.onclick=safe(async e=>{e.preventDefault();await openCatalog(item.id,true);});body.append(print);}
    card.append(body);container.append(card);
    if(!examples&&!isCatalog){
      const remove=document.createElement('button');remove.className='delete-project';remove.textContent='\u00d7';remove.setAttribute('aria-label','Delete '+item.document.name);remove.dataset.testid='delete-project';
      remove.onclick=safe(async()=>{
        if(!confirm('Delete "'+item.document.name+'" from My projects? This removes it from your view. It remains in the public catalog.'))return;
        remove.disabled=true;try{await api('/'+item.id,'DELETE');await library();}catch(error){remove.disabled=false;throw error;}
      });card.prepend(remove);
    }
    if(!isExample){image.src='/api/catalog/'+item.id+'/preview.png?revision='+item.revision;loads.push(image.decode().then(()=>{image.dataset.ready='true';}));}
  }
  try{
    await Promise.all(loads);

  }catch(error){message('Previews could not load: '+error.message);}finally{container.setAttribute('aria-busy','false');}
}
async function home(user){
  const example=new URLSearchParams(location.search).get('example');
  if(example){await openExample(example);return;}
  $('home').hidden=false;await cards($('example-gallery'),await request('/api/examples'),true);
  const creations=await request('/api/catalog?page_size=6');await cards($('home-creations'),creations.items,false,true);
  if(!creations.total)$('home-creations').textContent='Be the first to share a creation.';
}
async function catalog(){
  const params=new URLSearchParams(location.search),design=params.get('design');
  if(design){await openCatalog(design,params.get('plans')==='1');return;}
  $('catalog').hidden=false;
  const page=Math.max(1,parseInt(params.get('page'),10)||1),result=await request('/api/catalog?page='+page);
  $('catalog-count').textContent=result.starters.length+' starter designs and '+result.total+' user creations';
  const pages=Math.max(1,Math.ceil(result.total/result.page_size));
  $('catalog-page').textContent='Page '+page+' of '+pages;
  for(const [id,target,disabled] of [['catalog-previous',page-1,page<=1],['catalog-next',page+1,page>=pages]]){
    const a=$(id);a.href='/catalog?page='+target;a.hidden=disabled;
  }
  await cards($('catalog-starters'),result.starters,false,true);
  await cards($('catalog-gallery'),result.items,false,true);
}
async function library(){
  $('library').hidden=false;const items=await api('');$('empty-library').hidden=items.length>0;
  await cards($('project-gallery'),items);
}
safe(init)();
