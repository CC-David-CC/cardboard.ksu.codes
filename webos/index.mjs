import {createAppProjectStore} from './binary-studio.mjs';

const resource = 'cardboard-studio';
const projects = createAppProjectStore({resource, name:'Cardboard Studio', maxBytes:32*1024*1024});

export function mount(host) {
  const session = host.session();
  if (session?.public.kind !== 'registered') throw Error('Sign in to open Cardboard Studio.');
  const owner = session.public.sub;
  const element = document.createElement('section');
  element.className = 'window-content cardboard-studio';
  element.style.cssText = 'display:flex;padding:0;overflow:hidden';
  const frame = document.createElement('iframe');
  frame.title = 'Cardboard Studio';
  frame.allowFullscreen = true;
  frame.style.cssText = 'flex:1;width:100%;height:100%;border:0';
  let workshop, context, disposed=false, revision=0, discardAt=null, closePrompt;
  // Session review makes every desktop inert, including this app's iframe.
  // Use the desktop's dialog controls at the top level so a minimized window
  // and a visible window both present the same three choices.
  function decide({name,scope,conflict=false,settings=false}) {
    if (closePrompt || disposed) return Promise.resolve('cancel');
    const {make,textButton}=host.ui;
    const dialog=make('dialog','codi-confirm-dialog');
    dialog.dataset.testid='cardboard-save-prompt';
    const title=make('h2','',conflict?'A newer draft exists':scope==='make'?'Save before fabrication?':'Save changes?');
    title.id='cardboard-decision-'+crypto.randomUUID();
    dialog.setAttribute('aria-labelledby',title.id);
    const details=make('p','',conflict
      ?`Keep your edits to “${name}” as a new private project. The newer draft stays unchanged.`
      :scope==='make'?`The preview and downloads use a saved revision of “${name}”.`
      :settings?`Save “${name}” with these project settings? Discarding will lose all unsaved changes.`
      :`Save “${name}” to My projects? Discarding will lose changes since the last save.`);
    details.style.overflowWrap='anywhere';
    const actions=make('div','codi-confirm-actions');
    actions.style.flexWrap='wrap';
    dialog.append(title,details,actions);
    return new Promise(resolve=>{
      const finish=value=>{
        if (!closePrompt) return;
        closePrompt=null;
        if (dialog.open) dialog.close();
        dialog.remove();
        resolve(value);
      };
      closePrompt=()=>finish('cancel');
      actions.append(textButton('Cancel',closePrompt));
      if (scope!=='make') actions.append(textButton('Discard',()=>finish('discard'),'codi-confirm-danger'));
      const save=textButton(conflict?'Save as new':'Save',()=>finish(conflict?'copy':'save'));
      actions.append(save);
      dialog.addEventListener('cancel',e=>{e.preventDefault();finish('cancel');});
      document.body.append(dialog);
      dialog.showModal();
      save.focus({preventScroll:true});
    });
  }
  const changes=new Set();
  function changed() {
    revision++;
    discardAt=null;
    for (const listener of changes) listener();
  }
  // A Files request can still be signing a thumbnail when a student closes
  // the window and immediately signs out. Stop the queue and let requests
  // already in progress settle before the host revokes their authority.
  const previews=new Set();
  let pause=null;
  async function finishPreviews() {
    if (!previews.size) return;
    let timer;
    try {
      // A stalled thumbnail must never lock the student into a session.
      await Promise.race([Promise.allSettled(previews),new Promise(resolve=>{timer=setTimeout(resolve,1500);})]);
    } finally { clearTimeout(timer); }
  }
  function pauseForClose() {
    frame.inert=true;
    if (!pause) {
      let release;
      const waiting=new Promise(resolve=>{release=resolve;});
      pause={waiting,release,drained:finishPreviews()};
    }
    return pause.drained;
  }
  function resume() {
    pause?.release();
    pause=null;
  }
  const lifecycle={
    commitClose:pauseForClose,
    snapshot:()=>({revision, dirty:!!workshop?.dirty(), pending:!!workshop?.pending()}),
    subscribe(listener) { changes.add(listener); return ()=>changes.delete(listener); },
    async quiesce() {
      if ((workshop?.dirty() && discardAt!==revision) || workshop?.pending()) throw Error('Finish edits in Cardboard Studio first.');
      await pauseForClose();
      return {release:()=>{discardAt=null;frame.inert=false;resume();}};
    }
  };
  function protect(event) {
    if (workshop?.dirty() || workshop?.pending()) {
      event.preventDefault();
      event.returnValue='';
    }
  }
  function dispose() {
    if (disposed) return;
    disposed=true;
    resume();
    window.removeEventListener('beforeunload',protect);
    closePrompt?.();
    workshop?.dispose();
    workshop=context=null;
    changes.clear();
    element.replaceChildren();
  }
  window.addEventListener('beforeunload',protect);
  host.signal.addEventListener('abort',dispose,{once:true});
  function check() {
    if (disposed || host.signal.aborted || session !== host.session() || owner !== host.storage.workspaceOwner()
        || (context && (!context.valid() || context.owner !== owner))) {
      dispose();
      throw new DOMException('The Cardboard session ended.', 'AbortError');
    }
  }
  const loaded = new Promise(resolve => frame.addEventListener('load', resolve, {once:true}));
  frame.src = new URL('workshop/index.html', import.meta.url).href;
  element.append(frame);
  async function run(task) {
    check();
    try {
      const result = await task(context.files);
      check();
      return result;
    } catch (error) {
      check();
      throw error;
    }
  }
  async function pickImport() {
    return run(async files=>{
      const chosen=await host.storage.pickWorkspaceFile({
        extensions:['.json','.zip'], withRevision:true, signal:host.signal
      });
      check();
      if (!chosen) return null;
      const file=await files.read(chosen.path.slice(1));
      if ((chosen.acceptedRevision && file.acceptedRevision!==chosen.acceptedRevision) ||
          (chosen.version?.sha256 && chosen.version.sha256!==file.sha256))
        throw Error('The file changed. Choose the current version to import.');
      return new Blob([file.data]);
    });
  }
  async function saveExport(suggested,bytes) {
    return run(async files=>{
      const folder=await host.storage.pickWorkspaceFile({foldersOnly:true,signal:host.signal});
      check();
      if (!folder) return null;
      const name=await host.ui.prompt('File name',{
        title:'Save a new file in '+folder,value:suggested,confirmLabel:'Save',signal:host.signal
      });
      check();
      if (name===null) return null;
      const ext=suggested.slice(suggested.lastIndexOf('.'));
      if (!name.trim() || /[/\\\x00-\x1f]/.test(name) || /^\.+$/.test(name.trim()))
        throw Error('Choose a file name without folder separators.');
      const leaf=name.trim().toLowerCase().endsWith(ext)?name.trim():name.trim()+ext;
      const path=(folder==='/'?'':folder.slice(1)+'/')+leaf;
      try {
        // A null previous hash means create only. Never replace an existing
        // file or repeat a write whose receipt was lost.
        await files.write(path,new Uint8Array(bytes),null,{signal:host.signal});
      } catch (error) {
        if (error.outcome==='unknown') throw Error('Save unconfirmed. Check Files before trying again.');
        if (error.status===409) throw Error('That file already exists. Choose another name.');
        throw error;
      }
      return '/'+path;
    });
  }
  async function binary(operation,fields) {
    const preview=operation==='project-preview';
    if (preview && pause) await pause.waiting;
    const transfer=run(async files=>{
      const result=await files.request(operation,{...fields,resource},null,true);
      if (result.acceptedRevision!==fields.expectedRevision) throw Error('Unexpected download revision.');
      return result.data;
    });
    if (!preview) return transfer;
    previews.add(transfer);
    let data;
    try { data=await transfer; }
    finally { previews.delete(transfer); }
    // Never create a temporary image URL inside a closing frame. A cancelled
    // session transition can resume the existing shelf without another fetch.
    if (pause) { await pause.waiting; check(); }
    return data;
  }
  const ready = (async () => {
    await loaded;
    check();
    context = await host.storage.workspaceFileContext();
    check();
    workshop = frame.contentWindow.createWorkshop({
      changed,decide,pickImport,saveExport,
      valid:check,
      command:(operation,fields={})=>run(files=>files.request(operation,{...fields,resource})),
      binary,
      list:after => run(files => projects.list(files, after)),
      open:(id, revision) => run(files => projects.open(files, id, revision)),
      save:params => run(files => projects.save(files, params)),
    });
    await workshop.start();
  })().catch(error => {
    if (error.name !== 'AbortError') element.textContent = 'Could not open Cardboard Studio. '+error.message;
  });
  return {
    element, ready, lifecycle, dispose,
    focus:() => frame.focus(),
    async requestClose({scope='window'}={}) {
      discardAt=null;
      if (!workshop) return true;
      const choice=await workshop.requestClose(scope);
      if (disposed) return false;
      if (choice==='discard' && scope==='session') discardAt=revision;
      // Never clear a discarded draft until the host actually closes. A
      // different window or a failed logout can still cancel the transition.
      return choice===true || choice==='discard';
    },
  };
}
