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
  let workshop, context;
  function check() {
    if (host.signal.aborted || session !== host.session() || owner !== host.storage.workspaceOwner()
        || (context && (!context.valid() || context.owner !== owner))) {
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
      list:after => run(files => projects.list(files, after)),
      open:(id, revision) => run(files => projects.open(files, id, revision)),
      save:params => run(files => projects.save(files, params)),
    });
    await workshop.start();
  })().catch(error => {
    if (error.name !== 'AbortError') element.textContent = 'Could not open Cardboard Studio. '+error.message;
  });
  return {
    element, ready,
    focus:() => frame.focus(),
    requestClose:async () => !workshop || await workshop.flush(),
    dispose() {
      workshop?.dispose();
      element.replaceChildren();
    }
  };
}
