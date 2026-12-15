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
  let workshop, context, disposed=false, revision=0;
  const changes=new Set();
  function changed() {
    revision++;
    for (const listener of changes) listener();
  }
  const lifecycle={
    snapshot:()=>({revision, dirty:!!workshop?.dirty(), pending:!!workshop?.pending()}),
    subscribe(listener) { changes.add(listener); return ()=>changes.delete(listener); },
    async quiesce() {
      if (workshop?.dirty() || workshop?.pending()) throw Error('Finish edits in Cardboard Studio first.');
      frame.inert=true;
      return {release:()=>{frame.inert=false;}};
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
    window.removeEventListener('beforeunload',protect);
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
  const ready = (async () => {
    await loaded;
    check();
    context = await host.storage.workspaceFileContext();
    check();
    workshop = frame.contentWindow.createWorkshop({
      changed,
      valid:check,
      command:(operation,fields={})=>run(files=>files.request(operation,{...fields,resource})),
      binary:(operation,fields)=>run(async files=>{
        const result=await files.request(operation,{...fields,resource},null,true);
        if (result.acceptedRevision!==fields.expectedRevision) throw Error('Unexpected download revision.');
        return result.data;
      }),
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
    requestClose:async () => !workshop || await workshop.requestClose(),
  };
}
