const $ = id => document.getElementById(id);
window.createWorkshop = api => {
  let id, revision, doc, dirty = false;
  async function flush() {
    if (!dirty) return true;
    try {
      const saved = await api.save({id, title:doc.name, expectedRevision:revision, data:new TextEncoder().encode(JSON.stringify(doc))});
      revision = saved.acceptedRevision;
      dirty = false;
      $('status').textContent = 'Saved';
      return true;
    } catch (error) {
      $('status').textContent = error.message;
      return false;
    }
  }
  function editor() {
    $('new').hidden = $('projects').hidden = true;
    $('editor').hidden = false;
    document.querySelector('h2').textContent = doc.name;
    $('grid').replaceChildren();
    for (let y=0; y<doc.depth_cells; y++) for (let x=0; x<doc.width_cells; x++) {
      const b = document.createElement('button');
      b.dataset.testid = 'cell-'+x+'-'+y;
      const on = doc.layers[0]?.some(([a,b]) => a===x && b===y);
      b.textContent = on ? '■' : '□';
      b.onclick = () => {
        if (!on) (doc.layers[0] ??= []).push([x,y]);
        else doc.layers[0] = doc.layers[0].filter(([a,b])=>a!==x || b!==y);
        dirty = true;
        $('status').textContent = 'Unsaved';
        editor();
      };
      $('grid').append(b);
    }
  }
  document.addEventListener('keydown',e=>{
    if (e.ctrlKey && e.key==='s') { e.preventDefault(); void flush(); }
  });
  $('new').onsubmit = async e => {
    e.preventDefault();
    id = crypto.randomUUID();
    doc = {name:$('name').value,width_cells:16,depth_cells:20,tile_size_um:12700,thickness_um:3000,layers:{}};
    revision = null;
    dirty = true;
    if (await flush()) editor();
  };
  return {
    async start() {
      const {projects} = await api.list(null);
      for (const row of projects) {
        const b = document.createElement('button');
        b.textContent = row.title;
        b.onclick = async () => {
          const opened = await api.open(row.id,row.acceptedRevision);
          id = opened.id;
          revision = opened.acceptedRevision;
          doc = JSON.parse(new TextDecoder().decode(opened.data));
          editor();
        };
        $('projects').append(b);
      }
    }, flush, dispose() { document.body.replaceChildren(); }
  };
};
