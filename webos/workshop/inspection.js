import {$,all,element,notice} from './ui.js';
import {TiledViewer} from './tiled-viewer.js';
import {Viewer} from './viewer.js';

const inspectModes=['iso','top','front','right','back','left','bottom'];
const cutaways=['all','single','through','exploded'];

function choices(values,parent,prefix,choose) {
  for (const id of values) {
    const b=element('button','',id==='iso'?'Isometric':id[0].toUpperCase()+id.slice(1));
    b.dataset.testid=b.id=prefix+'-'+id;
    if (prefix==='view') b.dataset.viewButton=id;
    b.onclick=()=>choose(id);
    $(parent).append(b);
  }
}

export class Inspection {
  constructor(board,switchPage) {
    this.board=board;
    this.switchPage=switchPage;
    this.mode='all';
    choices(inspectModes,'viewer-camera','view',view=>{
      if (!this.viewer) return;
      this.viewer.preset(view);
      this.viewer.canvas.focus();
    });
    choices(cutaways,'visibility','layers',id=>{
      this.mode=id;
      this.draw('explore');
    });
    $('expand').onclick=()=>switchPage('explore');
    $('show').onchange=()=>this.draw('views');
    $('reset').onclick=()=>this.viewer?.preset('iso');
    $('exit').onclick=async()=>{
      if (document.fullscreenElement) await document.exitFullscreen();
      switchPage('edit');
    };
    $('fullscreen').onclick=async()=>{
      try {
        if (document.fullscreenElement) await document.exitFullscreen();
        else await $('explorer').requestFullscreen();
      } catch { notice('Fullscreen is unavailable in this window.'); }
    };
    $('fullscreen').hidden=!document.fullscreenEnabled;
    document.addEventListener('fullscreenchange',()=>{
      const title=document.fullscreenElement?'Exit fullscreen':'Fullscreen';
      $('fullscreen').setAttribute('aria-label',title);
      $('fullscreen').title=title;
    });
    for (const navigation of ['orbit','fly']) $('mode-'+navigation).onclick=()=>{
      if (!this.viewer) return;
      this.viewer.setNavigation(navigation);
      this.viewer.canvas.focus();
    };
    this.pick=cell=>{
      if (!cell) return;
      this.picking=true;
      try { board.setLevel(cell.z,cell); }
      finally { this.picking=false; }
    };
  }
  draw(page,view) {
    const {doc,z,selected}=this.board;
    if (!doc || page==='make') return;
    try {
      if (page==='explore') {
        if (!this.viewer) {
          this.viewer=new Viewer(this.pick);
          this.viewer.resize();
          this.viewer.setNavigation('orbit');
        } else this.viewer.resize();
        this.viewer.update(doc,z,this.mode,selected,this.picking && this.mode!=='through');
        if (view) this.viewer.preset(view);
        for (const id of cutaways) $('layers-'+id).setAttribute('aria-pressed',id===this.mode);
        $('picked').textContent=selected?`Layer ${selected.z} · X ${selected.x} · Y ${selected.y}`:`Layer ${z} · Pick a piece to locate it`;
      } else if ($('tiles').clientWidth) {
        this.tiled??=new TiledViewer(this.pick,name=>this.switchPage('explore',name),'Empty');
        this.tiled.update(doc,z,null,selected,$('show').value);
        const empty=this.tiled.built.cells.length===0;
        if (empty) {
          const hasOther=Object.keys(doc.layers).length>0;
          $('empty-tiles').querySelector('strong').textContent=hasOther?'No pieces in this view':'Your model will appear here';
          $('empty-tiles').lastElementChild.textContent=hasOther?'Choose All layers to see the entire stack.':'Try an outline on the grid.';
        }
      }
    } catch (error) {
      // A display failure must never interrupt board.load, a stroke, or a save.
      const target=page==='explore'?'explorer-render-status':'render-status';
      $(target).textContent='Preview off';
      if (!this.reported) {
        this.reported=true;
        console.error('Cardboard preview error',error);
        notice('Preview unavailable. You can still edit on the grid, save and export.');
      }
    }
  }
  clear() {
    for (const viewer of [this.viewer,this.tiled]) if (viewer) {
      const canvas=viewer.canvas;
      viewer.dispose();
      const fresh=canvas.cloneNode(false);
      delete fresh.dataset.pieceCount;
      delete fresh.dataset.renderVersion;
      canvas.replaceWith(fresh);
    }
    this.viewer=this.tiled=null;
    this.reported=false;
    this.mode='all';
    $('show').value='all';
  }
}
