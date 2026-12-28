import {$,all,ask,element,errorText,icon,label,notice} from './ui.js';
import {inches,maxLayers,mm,sameModel,suggestName,validate} from './model.mjs';
import {Board,checkModel} from './editor.js';
import {SaveQueue,decode} from './saves.mjs';
import {Inspection} from './inspection.js';
import {Press} from './press.js';
import {showLibrary,emptyLibrary} from './library.js';

const blank=()=>({name:'Untitled study',width_cells:16,depth_cells:20,tile_size_um:12700,thickness_um:3000,layers:{}});

window.createWorkshop = api => {
  let busy=false, disposed=false, archived=false, page='edit', epoch=0, editing=false;
  let bundled,previewEpoch,settingsChanged=false,inspecting=null,returnToStudy=null;
  const urls=new Set(),titles=new Set();
  let remaining=null;
  const compact=matchMedia('(max-width:760px)');
  const saves=new SaveQueue(api,status,()=>!!board.stroke,api.changed);
  const board=new Board(doc=>saves.mark(doc),()=>inspection.draw(page));
  const inspection=new Inspection(board,switchPage);
  const press=new Press(api,saves,run);

  function status({dirty,saving,error}) {
    $('save-status').textContent=saving?'Saving…':dirty?'Unsaved':'Saved';
    $('save').dataset.state=error?'error':saving||dirty?'pending':'saved';
    $('save-button').disabled=saving || !dirty;
    $('save-button').textContent=error?.status===409?'Save as new':'Save';
    $('recovery').hidden=!error;
    if (error) {
      $('problem').textContent=errorText(error)+' Your changes are still here.';
      $('retry').hidden=error.status===409;
      $('reload').hidden=!saves.revision || error.status===404;
    }
  }
  async function run(action) {
    if (busy || disposed) return;
    busy=true;
    $('app').inert=true;
    $('app').setAttribute('aria-busy','true');
    try { api.valid(); await action(); }
    catch(error) {
      if (!disposed) notice(errorText(error));
    } finally {
      if (!disposed) {
        $('app').inert=false;
        $('app').removeAttribute('aria-busy');
      }
      busy=false;
    }
  }
  function clearShelf() {
    ++epoch;
    previewEpoch=null;
    for(const url of urls) URL.revokeObjectURL(url);
    urls.clear();
    titles.clear();
    remaining=null;
    $('projects').replaceChildren();
    emptyLibrary();
    returnToStudy=null;
  }
  function clearWorkspace() {
    inspecting=null;
    $('project-header').hidden=false;
    $('study-header').hidden=true;
    $('exit').title='Back to design';
    $('exit').setAttribute('aria-label','Back to design');
    inspection.clear();
    press.clear();
    board.clear();
    saves.reset();
    $('project-title').textContent='';
    $('recovery').hidden=true;
    $('setup').reset();
  }
  async function shelf() {
    clearWorkspace();
    clearShelf();
    $('project').hidden=true;
    $('shelf').hidden=false;
    $('shelf-title').textContent=archived?'Archive':'My projects';
    label($('archive'),archived?'My projects':'Archive',archived?'back':'archive');
    $('shelf-info').textContent='Opening your workspace…';
    $('more').hidden=$('starters').hidden=$('study-link').hidden=$('back-library').hidden=true;
    $('personal').hidden=$('brand').hidden=false;
    $('new').disabled=$('archive').disabled=true;
    $('imports').hidden=true;
    try {
      const result=await (archived?api.command('archived-list',{after:null}):api.list(null));
      if (disposed) return;
      append(result);
      $('study-link').hidden=archived;
      $('new').disabled=$('archive').disabled=false;
      $('imports').hidden=archived;
      $('shelf').querySelector('.scroll').scrollTop=0;
    } catch(error) {
      if (disposed) return;
      $('shelf-info').textContent=errorText(error);
      const retry=element('button','quiet','Try again');
      retry.onclick=()=>run(shelf);
      $('shelf-info').append(retry);
    }
  }
  function revealStudies(visible) {
    $('starters').hidden=$('back-library').hidden=!visible;
    $('personal').hidden=$('brand').hidden=visible;
    $('shelf').querySelector('.scroll').scrollTop=0;
  }
  $('browse').onclick=()=>run(async()=>{
    label($('browse'),'Opening studies…','layers');
    try {
      bundled??=await api.command('studies');
      if (disposed) return;
      showLibrary(bundled,
        study=>run(()=>inspectStudy(study)),
        study=>run(()=>create(structuredClone(study.document))));
      revealStudies(true);
    } finally { if (!disposed) label($('browse'),'Browse 10 studies','layers'); }
  });
  $('back-library').onclick=()=>{
    revealStudies(false);
    emptyLibrary();
    $('browse').focus({preventScroll:true});
  };
  function inspectStudy(study) {
    // The viewer has no project ID, writable queue or accepted revision.
    checkModel(study.document);
    returnToStudy={top:$('shelf').querySelector('.scroll').scrollTop,
      button:$('starters').querySelector('[data-study="'+study.id+'"] .peek')};
    inspecting=study;
    $('study-name').textContent=study.document.name;
    $('project-header').hidden=$('shelf').hidden=true;
    $('study-header').hidden=$('project').hidden=false;
    $('exit').title='Back to study library';
    $('exit').setAttribute('aria-label','Back to study library');
    present('explore');
    board.load(study.document);
  }
  function returnToLibrary() {
    clearWorkspace();
    $('shelf').hidden=false;
    $('project').hidden=true;
    $('shelf').querySelector('.scroll').scrollTop=returnToStudy.top;
    const {button}=returnToStudy;
    returnToStudy=null;
    requestAnimationFrame(()=>button?.focus({preventScroll:true}));
  }
  $('leave-study').onclick=()=>run(returnToLibrary);
  $('edit-study').onclick=()=>run(()=>create(structuredClone(inspecting.document)));

  function card(parent,title,description,topic,action) {
    const item=element('article','card'), open=element('button','open-card');
    const picture=element('span','picture'),info=element('span','info');
    picture.append(icon('layers'));
    if (topic) info.append(element('span','eyebrow',topic));
    info.append(element('span','title',title));
    if (description) info.append(element('span','copy',description));
    const link=element('span','link',action);
    link.append(icon('arrow'));
    open.append(picture,info,link);
    item.append(open);
    $(parent).append(item);
    return {item,open,picture};
  }
  function append({projects,next}) {
    const previews=[];
    if (!archived) remaining=next;
    for (const row of projects) {
      if (!archived) titles.add(row.title);
      const {item,open,picture}=card('projects',row.title,'',null,archived?'Restore':'Open project');
      const identity={project:row.id,expectedRevision:row.acceptedRevision};
      const shelve=()=>run(async()=>{
        if (!archived && !await ask('Archive this project?',row.title+' will move to your private archive. You can restore it with all its revisions.','Archive')) return;
        await api.command(archived?'project-restore':'project-archive',identity);
        const restored=archived;
        if (restored && $('projects').childElementCount===1 && $('more').hidden) archived=false;
        await shelf();
        notice(restored?'Restored to My projects.':'Moved to Archive.');
      });
      if (archived) {
        open.onclick=shelve;
        picture.replaceChildren(icon('archive'));
      } else {
        const archive=element('button','shelve');
        archive.setAttribute('aria-label','Archive '+row.title);
        archive.title='Archive project';
        archive.append(icon('archive'));
        archive.onclick=shelve;
        item.append(archive);
        open.onclick=()=>run(()=>openProject(row.id));
        previews.push({identity,picture});
      }
    }
    $('more').hidden=!next;
    $('more').onclick=()=>run(async()=>append(archived?await api.command('archived-list',{after:next}):await api.list(next)));
    $('shelf-info').textContent=archived?
      ($('projects').childElementCount?'Restore a project to continue working.':'No archived projects.') :
      ($('projects').childElementCount?'Pick up where you left off.':'Your projects will appear here when you save.');
    $('study-link').classList.toggle('first-visit',!$('projects').childElementCount);
    previewEpoch=epoch;
    for (let n=0;n<2;n++) void thumbnails(previews,epoch);
  }
  async function thumbnails(pending,key) {
    while (pending.length && previewEpoch===key && !disposed) {
      const {identity,picture}=pending.shift();
      try {
        const data=await api.binary('project-preview',{...identity,version:'draft'});
        if (previewEpoch!==key || disposed) return;
        const url=URL.createObjectURL(new Blob([data],{type:'image/png'}));
        urls.add(url);
        const img=element('img');
        img.alt='';
        img.src=url;
        picture.replaceChildren(img);
      } catch {
        if (previewEpoch===key) picture.title='Preview unavailable. Open the project to see the latest draft.';
      }
    }
  }

  function startProject(id,doc,token) {
    checkModel(doc);
    clearShelf();
    inspection.clear();
    press.clear();
    $('shelf').hidden=true;
    $('project').hidden=false;
    present('edit');
    saves.reset(id,doc,token);
    board.load(doc);
    settingsChanged=false;
  }
  async function openProject(id) {
    const file=await api.open(id,null);
    startProject(file.id,decode(file.data),file.acceptedRevision);
  }
  async function namedDraft(doc) {
    // Reuse the shelf index. Any further pages need titles only, never previews.
    let after=archived?null:remaining;
    if (archived || after) {
      do {
        const batch=await api.list(after);
        for (const row of batch.projects) titles.add(row.title);
        after=batch.next;
      } while (after);
      remaining=null;
    }
    return {...doc,name:suggestName(doc.name,titles)};
  }
  async function create(doc) {
    const draft=await namedDraft(doc);
    if (inspecting) clearWorkspace();
    startProject(crypto.randomUUID(),draft,null);
  }
  async function importCopy(file) {
    if (!file) return;
    if (!file.size || file.size>32*1024*1024) throw Error('Choose a Cardboard project or kit up to 32 MiB.');
    const data=await new Promise((resolve,reject)=>{
      const reader=new FileReader();
      reader.onerror=()=>reject(Error('Could not read that file.'));
      reader.onload=()=>resolve(reader.result.split(',').at(-1));
      reader.readAsDataURL(file);
    });
    api.valid();
    const {document:doc}=await api.command('project-import',{data});
    if (!doc) throw Error('Choose a Cardboard project.json or a complete kit .zip with a valid design.');
    checkModel(doc);
    await create(doc);
    notice('Imported a draft. Save to keep it in My projects.');
  }
  $('import-files').onclick=()=>run(async()=>importCopy(await api.pickImport()));
  $('import-device').onclick=()=>$('project-file').click();
  $('project-file').onchange=()=>{
    const [file]=$('project-file').files;
    $('project-file').value='';
    if (file) run(()=>importCopy(file));
  };

  function settings(change,doc=board.doc) {
    editing=change;
    $('save-note').hidden=change;
    $('form-title').textContent=change?'Project settings':'New project';
    $('name').value=doc.name;
    $('width').value=doc.width_cells;
    $('depth').value=doc.depth_cells;
    if (![...$('tile').options].some(o=>+o.value===doc.tile_size_um))
      $('tile').add(new Option(mm(doc.tile_size_um)+' mm',doc.tile_size_um));
    $('tile').value=doc.tile_size_um;
    $('thickness').value=doc.thickness_um===3000?'3.0':mm(doc.thickness_um);
    $('create').textContent=change?'Apply changes':'Create project';
    $('form-error').textContent='';
    size();
    $('settings').showModal();
    $('name').select();
  }
  function material() {
    return {name:$('name').value.trim(),width_cells:$('width').valueAsNumber,
      depth_cells:$('depth').valueAsNumber,tile_size_um:+$('tile').value,
      thickness_um:Math.round($('thickness').valueAsNumber*1000),layers:editing?board.doc.layers:{}};
  }
  function size() {
    const doc=material();
    $('size').textContent=doc.width_cells>0 && doc.depth_cells>0 && doc.thickness_um>0
      ? `${inches(doc.width_cells*doc.tile_size_um)} × ${inches(doc.depth_cells*doc.tile_size_um)} in · ${maxLayers(doc)} available layers`
      : 'Choose the number of cells and a material thickness.';
  }
  $('setup').oninput=()=>{
    settingsChanged=true;
    api.changed();
    $('form-error').textContent='';
    size();
  };
  $('settings').onclose=()=>{settingsChanged=false;};
  function applySettings() {
    if (!$('setup').reportValidity()) return false;
    const doc=material();
    try {
      validate(doc);
      if (!editing) startProject(crypto.randomUUID(),doc,null);
      else if (!sameModel(doc,board.doc)) {
        if (page==='make') present('edit');
        board.commit(doc);
      }
      settingsChanged=false;
      $('settings').close();
      return true;
    } catch(error) {
      $('form-error').textContent=error.message;
      return false;
    }
  }
  $('setup').onsubmit=e=>{
    e.preventDefault();
    if (!busy) applySettings();
  };

  function present(next) {
    page=next;
    $('studio').dataset.page=page;
    $('design').hidden=!['views','edit'].includes(next);
    $('explorer').hidden=next!=='explore';
    $('fabricate').hidden=next!=='make';
    $('stats').hidden=next==='make';
    $('studio').scrollTop=0;
    for(const b of all('[data-page][type],button[data-page]')) b.setAttribute('aria-pressed',b.dataset.page===page);
  }
  function switchPage(next,view) {
    return run(async()=>{
      if (inspecting) { returnToLibrary(); return; }
      if (next==='make') {
        if (await leave('make')!==true) return;
        await press.open();
      }
      present(next);
      inspection.draw(next,view);
    });
  }

  all('[data-icon]').forEach(b=>b.prepend(icon(b.dataset.icon)));
  for(const b of all('button[data-page]')) b.onclick=()=>switchPage(b.dataset.page);
  for(const b of all('[data-close]')) b.onclick=()=>b.closest('dialog').close();
  for(const b of all('[data-help]')) b.onclick=()=>$('guide').showModal();
  $('configure').onclick=()=>settings(true);
  $('new').onclick=()=>run(async()=>settings(false,await namedDraft(blank())));
  $('archive').onclick=()=>run(()=>{archived=!archived;return shelf();});
  $('home').onclick=()=>run(async()=>{
    if (!await leave('home')) return;
    archived=false;
    await shelf();
  });
  async function leave(scope) {
    if (saves.pending) await saves.pending;
    if (disposed || board.stroke) return false;
    const settings=settingsChanged && $('settings').open;
    if (!saves.dirty && !settings) return true;
    const name=(settings && $('name').value.trim()) || board.doc?.name || 'Untitled study';
    const choice=await api.decide({name,scope,settings,conflict:saves.error?.status===409});
    if (disposed || choice==='cancel') return false;
    if (choice==='discard') return 'discard';
    if (settings && !applySettings()) return false;
    const ok=choice==='copy'?await saveCopy():await saves.save();
    return ok && !saves.dirty && !saves.pending && !disposed;
  }
  function save() {
    if (busy || !board.doc) return;
    if (board.stroke) { notice('Finish drawing, then save.'); return; }
    if (saves.error?.status===409) return run(saveCopy);
    return saves.save();
  }
  $('save-button').onclick=$('retry').onclick=save;
  $('copy').onclick=()=>run(saveCopy);
  async function saveCopy() {
    if (saves.uncertain) {
      try {
        await saves.reconcile();
        if (!saves.dirty) { saves.error=null; saves.show(); return true; }
      } catch (error) { if (error.status!==409) throw error; }
    }
    const doc={...board.doc,name:[...board.doc.name].slice(0,94).join('').trimEnd()+' copy'};
    saves.reset(crypto.randomUUID(),doc,null);
    board.doc=doc;
    board.refresh();
    const ok=await saves.save();
    if (ok) notice('Saved as a new private project.');
    return ok;
  }
  $('reload').onclick=()=>run(async()=>{
    if (await ask('Reload the saved draft?','This replaces your unsaved changes in this window.','Reload')) await openProject(saves.id);
  });
  $('discard').onclick=()=>run(async()=>{
    if (await ask('Discard unsaved edits?','Only changes in this window will be discarded.','Discard')) await shelf();
  });
  compact.onchange=()=>{
    if (!board.doc || !['edit','views'].includes(page)) return;
    if (!compact.matches) present('edit');
    requestAnimationFrame(()=>inspection.draw(page));
  };
  document.addEventListener('keydown',e=>{
    if (!(e.ctrlKey || e.metaKey) || e.altKey) return;
    if (inspecting) {
      if (e.key.toLowerCase()==='s') e.preventDefault();
      return;
    }
    const key=e.key.toLowerCase();
    if (key==='s') {
      e.preventDefault();
      if ($('settings').open && (busy || !applySettings())) return;
    }
    if (!board.doc || document.querySelector('dialog[open]')) return;
    if (key==='s') {
      void save();
    } else if (!busy && page==='edit' && ['z','y'].includes(key) && !['INPUT','SELECT'].includes(e.target.tagName)) {
      e.preventDefault();
      board.undo(key==='y'||e.shiftKey);
    }
  });
  return {
    start:()=>run(shelf),
    dirty:()=>saves.dirty || settingsChanged || !!board.stroke,
    pending:()=>!!saves.pending || busy,
    async requestClose(scope) {
      if (busy || board.stroke) {
        notice('Finish the current action before closing Cardboard Studio.');
        return false;
      }
      busy=true;
      $('app').inert=true;
      try { return await leave(scope); }
      finally {
        busy=false;
        if (!disposed) $('app').inert=false;
      }
    },
    dispose(){
      disposed=true;
      compact.onchange=null;
      saves.dispose();
      press.dispose();
      inspection.clear();
      board.dispose();
      clearShelf();
      notice('');
      document.body.replaceChildren();
    },
  };
};
