import {apply, cellId, count, inches, line, maxLayers, mm, nextEmpty, repeat, shape, top, validate} from './model.mjs';
import {layerPieces} from './pieces.js';
import {$, all, element, label, notice} from './ui.js';

const tools = {
  paint:['Draw','Click to toggle. Drag from empty space to draw or from a cell to erase.'],
  wall:['Wall','Drag in a straight line to build a wall.', 8],
  outline:['Outline','Drag between opposite corners to make four walls.', 8],
  slab:['Slab','Drag a filled rectangle for a roof, floor or base.', 1],
  erase:['Erase','Drag across cells to remove them from this layer.'],
  door:['Door','Drag along a wall to cut up from the current layer.', 5],
  window:['Window','Drag along a wall. The sill sets how many layers to leave below.', 3],
  terrain:['Terrain','Drag a rectangle. Each step moves one cell inward.', 4],
  fill:['Fill','Click inside a closed outline to fill the space on this layer.'],
  select:['Select','Choose a cell to find its assembly ID and position.'],
};

const onGrid = (doc,x,y) => x>=0 && y>=0 && x<doc.width_cells && y<doc.depth_cells;
const number = (id,max) => {
  const n=$(id).valueAsNumber;
  if (!Number.isInteger(n) || n<1 || n>max) throw Error(`Choose a whole number from 1 to ${max}.`);
  return n;
};
function interior(doc,z,point) {
  const occupied=new Set((doc.layers[z]||[]).map(cellId));
  if (occupied.has(cellId(point))) throw Error('Choose empty space inside the outline.');
  const todo=[point], group=[];
  while (todo.length) {
    const [x,y]=todo.pop();
    if (!onGrid(doc,x,y)) throw Error('Close the outline before filling, or drag a Slab.');
    if (occupied.has(cellId([x,y]))) continue;
    group.push([x,y]);
    occupied.add(cellId([x,y]));
    todo.push([x-1,y],[x+1,y],[x,y-1],[x,y+1]);
  }
  return group;
}

// History snapshots share unchanged, immutable cell arrays.
const pieceCounts=new WeakMap();
function pieces(doc) {
  let total=0;
  for (const cells of Object.values(doc.layers)) {
    if (!pieceCounts.has(cells)) pieceCounts.set(cells,layerPieces(cells).length);
    total+=pieceCounts.get(cells);
    if (total>16384) throw Error('Up to 16,384 separate pieces fit in one model. Connect some cells or use fewer layers.');
  }
  return total;
}
export function checkModel(doc) {
  validate(doc);
  pieces(doc);
}

export class Board {
  constructor(onChange, onFrame) {
    this.onChange=onChange;
    this.onFrame=onFrame;
    for (const [tool,[title]] of Object.entries(tools)) {
      const b=element('button');
      b.dataset.testid='tool-'+tool;
      b.dataset.tool=tool;
      b.title=tools[tool][1];
      b.onclick=()=>this.selectTool(tool);
      label(b,title,tool);
      $('tools').append(b);
    }
    $('height').oninput=()=>{
      if ($('height').validity.valid && $('height').value) this.heights[this.tool]=$('height').valueAsNumber;
      this.dimensions();
    };
    $('sill').oninput=()=>this.dimensions();
    $('ghost').onchange=()=>this.cells();
    $('undo').onclick=()=>this.undo();
    $('redo').onclick=()=>this.undo(true);
    $('prev').onclick=()=>this.setLevel(this.z-1);
    $('next').onclick=()=>this.setLevel(this.z+1);
    $('add').onclick=()=>this.setLevel(nextEmpty(this.doc,this.z));
    $('level').onchange=()=>this.setLevel($('level').valueAsNumber);
    $('level').onkeydown=e=>{if (e.key==='Enter') e.target.blur();};
    $('repeat').onclick=()=>this.repeatDialog();
    $('stack').onsubmit=e=>{
      e.preventDefault();
      try {
        const [doc,z]=repeat(this.doc,this.z,number('copies-number',maxLayers(this.doc)-1));
        this.commit(doc,z);
        $('copies').close();
      } catch(error){ $('stack-error').textContent=error.message; }
    };
    $('copies-number').oninput=()=>this.repeatInfo();
    $('fit').onclick=()=>this.fit(1);
    $('bigger').onclick=()=>this.fit(this.zoom*1.35);
    $('smaller').onclick=()=>this.fit(this.zoom/1.35);
    this.observer=new ResizeObserver(()=>this.fit(this.zoom));
    this.observer.observe($('paper'));
    const grid=$('grid');
    // A fast drag is a drawing action, never a fling. Let the very next
    // touch activate the toolbar. Two fingers navigate without leaving ink.
    grid.addEventListener('touchstart',e=>{
      e.preventDefault();
      if (e.touches.length>1) {
        this.cancel();
        const [a,b]=e.touches,rect=grid.getBoundingClientRect();
        this.pan={x:((a.clientX+b.clientX)/2-rect.left)/rect.width,
                  y:((a.clientY+b.clientY)/2-rect.top)/rect.height,
                  distance:Math.max(1,Math.hypot(b.clientX-a.clientX,b.clientY-a.clientY)),zoom:this.zoom};
      }
    },{passive:false});
    grid.addEventListener('touchmove',e=>{
      if (!this.pan || e.touches.length!==2) return;
      const [a,b]=e.touches;
      const distance=Math.hypot(b.clientX-a.clientX,b.clientY-a.clientY);
      this.fit(this.pan.zoom*distance/this.pan.distance,false);
      const rect=grid.getBoundingClientRect();
      $('paper').scrollBy(rect.left+rect.width*this.pan.x-(a.clientX+b.clientX)/2,
                          rect.top+rect.height*this.pan.y-(a.clientY+b.clientY)/2);
    });
    grid.ontouchcancel=grid.ontouchend=e=>{ if (!e.touches.length) this.pan=null; };
    grid.onpointerdown=e=>this.startStroke(e);
    grid.onpointermove=e=>this.previewStroke(e);
    grid.onpointerup=e=>this.finishStroke(e);
    grid.onpointercancel=grid.onlostpointercapture=e=>{
      if (e.pointerId===this.stroke?.id) this.cancel();
    };
    grid.onpointerleave=()=>{if (!this.stroke) this.position();};
    grid.onkeydown=e=>this.keys(e);
    grid.onclick=e=>{
      if (e.detail!==0 || this.stroke || !e.target.dataset.cell) return;
      const xy=e.target.dataset.cell.split(',').map(Number);
      this.applyStroke({a:xy,b:xy,trail:[xy]});
    };
    grid.oncontextmenu=e=>e.preventDefault();
  }

  load(doc) {
    this.clear();
    this.doc=doc;
    this.z=top(doc);
    this.zoom=1;
    this.selected=null;
    this.pan=null;
    this.heights=Object.fromEntries(Object.entries(tools).map(([id,t])=>[id,t[2]]));
    $('sill').value=2;
    $('ghost').checked=true;
    this.focus='0,0';
    this.selectTool('paint');
    this.refresh();
  }
  clear() {
    this.cancel();
    this.doc=null;
    this.past=[]; this.future=[];
    this.buttons=new Map();
    this.size=null;
    $('grid').replaceChildren();
  }
  dispose() { this.observer.disconnect(); this.clear(); }

  selectTool(tool) {
    if (this.stroke) return;
    this.tool=tool;
    all('[data-tool]').forEach(b=>b.setAttribute('aria-pressed',b.dataset.tool===tool));
    $('sill-group').hidden=tool!=='window';
    $('height-group').hidden=!tools[tool][2];
    $('height-group').firstElementChild.textContent=tool==='terrain'?'Steps':'Height';
    $('height').value=this.heights[tool]||1;
    this.dimensions();
  }
  dimensions() {
    const amount=$('height').valueAsNumber;
    const start=this.z+(this.tool==='window'?$('sill').valueAsNumber:0);
    const last=start+amount-1;
    let hint=tools[this.tool][1];
    if (['window','door'].includes(this.tool) && Number.isInteger(last) && amount>0) {
      hint=`Drag along a wall to cut ${amount===1?'layer '+start:'layers '+start+'–'+last}.`;
      if (this.tool==='window') hint+=' The sill stays below.';
    }
    $('hint').textContent=hint;
    $('rise').textContent=tools[this.tool][2] && Number.isInteger(amount) && amount>0
      ? `${mm(amount*this.doc.thickness_um)} mm`
      : `${inches(this.doc.tile_size_um)} in per cell`;
  }
  setLevel(z,selection=null) {
    if (this.stroke) return;
    if (!Number.isInteger(z) || z<0 || z>=maxLayers(this.doc)) {
      notice(`Choose a layer between 0 and ${maxLayers(this.doc)-1}.`);
      $('level').value=this.z;
      return;
    }
    this.z=z;
    this.selected=selection;
    this.refresh();
  }
  repeatDialog() {
    const start=nextEmpty(this.doc,this.z);
    if (start===null || !this.doc.layers[this.z]) return;
    $('copies-number').value=1;
    $('copies-number').max=maxLayers(this.doc)-start;
    this.repeatInfo();
    $('copies').showModal();
    $('copies-number').select();
  }
  repeatInfo() {
    try {
      const copies=number('copies-number',+$('copies-number').max);
      const start=nextEmpty(this.doc,this.z);
      const end=start+copies-1;
      $('stack-info').textContent=`Copy layer ${this.z} to ${end===start?'layer '+start:'layers '+start+'–'+end}. Adds ${mm(copies*this.doc.thickness_um)} mm of material.`;
      $('stack-error').textContent='';
    } catch(error) { $('stack-error').textContent=error.message; }
  }

  snapshot() { return {doc:this.doc,z:this.z}; }
  commit(doc,z=this.z) {
    if (doc===this.doc) return false;
    checkModel(doc);
    this.past.push(this.snapshot());
    if (this.past.length>100) this.past.shift();
    this.future=[];
    this.accept(doc,z);
    return true;
  }
  undo(redo=false) {
    const from=redo?this.future:this.past, to=redo?this.past:this.future;
    if (!from.length || this.stroke) return;
    to.push(this.snapshot());
    const {doc,z}=from.pop();
    this.accept(doc,z);
  }
  accept(doc,z) {
    this.doc=doc;
    this.z=Math.min(z,maxLayers(doc)-1);
    this.selected=null;
    this.onChange(doc);
    this.refresh();
  }

  refresh() {
    const doc=this.doc, max=maxLayers(doc), z=this.z;
    $('project-title').textContent=doc.name;
    $('configure').title=doc.name+' · Edit name, grid and material';
    $('level').value=z;
    $('level').max=max-1;
    $('level').classList.toggle('wider',z>=1000);
    $('sill').max=$('height').max=max-z;
    $('ghost').disabled=z===0;
    $('ghost-group').title=z===0?'There is no lower layer':'Show the previous layer as striped cells';
    $('prev').disabled=z===0;
    $('next').disabled=z>=max-1;
    $('add').disabled=nextEmpty(doc,z)===null;
    $('repeat').disabled=$('add').disabled || !doc.layers[z];
    $('undo').disabled=!this.past.length;
    $('redo').disabled=!this.future.length;
    this.dimensions();
    this.cells();
    this.position();
    this.fit(this.zoom);
    const total=count(doc);
    $('tile-total').textContent=total;
    const amount=pieces(doc);
    $('piece-total').textContent=amount;
    $('piece-label').textContent=amount===1?'cut piece':'cut pieces';
    $('cell-label').textContent=total===1?'cell':'cells';
    $('footprint').textContent=`${inches(doc.width_cells*doc.tile_size_um)} × ${inches(doc.depth_cells*doc.tile_size_um)} in`;
    $('material').textContent=`${mm(doc.thickness_um)} mm board`;
    $('elevation').textContent=`${total?mm((top(doc)+1)*doc.thickness_um):0} mm high`;
    $('level-info').textContent=`${Object.keys(doc.layers).length} of ${max} layers`;
    this.onFrame();
  }
  cells() {
    const {width_cells:w,depth_cells:h,layers}=this.doc;
    const key=w+'x'+h, grid=$('grid');
    if (key!==this.size) {
      this.size=key;
      this.buttons.clear();
      this.focus='0,0';
      grid.replaceChildren();
      grid.style.gridTemplateColumns=`repeat(${w},1fr)`;
      grid.style.gridTemplateRows=`repeat(${h},1fr)`;
      for (let y=0;y<h;y++) {
        const row=element('div');
        row.setAttribute('role','row');
        for (let x=0;x<w;x++) {
          const b=element('button');
          b.dataset.testid=`cell-${x}-${y}`;
          b.dataset.cell=x+','+y;
          b.setAttribute('role','gridcell');
          b.tabIndex=x===0 && y===0?0:-1;
          b.classList.toggle('major-x',x%4===3 && x<w-1);
          b.classList.toggle('major-y',y%4===3 && y<h-1);
          this.buttons.set(b.dataset.cell,b);
          row.append(b);
        }
        grid.append(row);
      }
    }
    grid.dataset.width=`${inches(w*this.doc.tile_size_um)} in · ${w} cells`;
    grid.dataset.depth=`${inches(h*this.doc.tile_size_um)} in · ${h} cells`;
    const parts=new Map();
    layerPieces(layers[this.z]||[]).forEach((group,index)=>{
      const id=`L${this.z}-P${index+1}`;
      for (const p of group) parts.set(String(p),id);
    });
    if (this.selected && this.tool==='select') {
      const id=parts.get(String([this.selected.x,this.selected.y]));
      if (id) $('hint').textContent=`${id} · Layer ${this.z}, piece ${id.split('-P')[1]} · See the PDF placement list.`;
    }
    const trace=new Set($('ghost').checked?(layers[this.z-1]||[]).map(String):[]);
    for (const [xy,b] of this.buttons) {
      const id=parts.get(xy), on=!!id;
      b.setAttribute('aria-pressed',on);
      b.setAttribute('aria-label',`Cell ${xy}, layer ${this.z}, ${on?'occupied, '+id:'empty'}`);
      b.title=id||'';
      b.classList.toggle('trace',trace.has(xy) && !on);
      b.classList.toggle('selected',!!this.selected && [this.selected.x,this.selected.y].join(',')===xy);
    }
  }

  fit(zoom,center=true) {
    const paper=$('paper');
    if (!this.doc || !paper.clientWidth || !paper.clientHeight) return;
    const cx=(paper.scrollLeft+paper.clientWidth/2)/Math.max(1,paper.scrollWidth);
    const cy=(paper.scrollTop+paper.clientHeight/2)/Math.max(1,paper.scrollHeight);
    const changed=zoom!==this.zoom;
    this.zoom=Math.max(1,Math.min(5,zoom));
    const {width_cells:w,depth_cells:h}=this.doc;
    const size=Math.min((paper.clientWidth-56)/w,(paper.clientHeight-54)/h)*this.zoom;
    $('grid').style.width=Math.max(1,Math.floor(w*size))+'px';
    $('grid').style.height=Math.max(1,Math.floor(h*size))+'px';
    if (changed && center) paper.scrollTo(cx*paper.scrollWidth-paper.clientWidth/2,cy*paper.scrollHeight-paper.clientHeight/2);
    $('smaller').disabled=this.zoom===1;
    $('bigger').disabled=this.zoom===5;
    $('fit').textContent=this.zoom===1?'Fit':Math.round(this.zoom*100)+'%';
  }
  position(p) {
    const z=this.z;
    $('position').textContent=p ? `X ${p[0]} · Y ${p[1]} · Z ${z}` :
      `${this.doc.layers[z]?.length||0} cells · ${mm(z*this.doc.thickness_um)} mm up`;
  }
  focusCell(p) {
    const target=this.buttons.get(String(p));
    if (!target) return;
    this.buttons.get(this.focus).tabIndex=-1;
    this.focus=String(p);
    target.tabIndex=0;
    target.focus({preventScroll:true});
  }
  keys(e) {
    if (this.stroke) return;
    const offset={ArrowLeft:[-1,0],ArrowUp:[0,-1],ArrowRight:[1,0],ArrowDown:[0,1]}[e.key];
    if (!offset) return;
    e.preventDefault();
    const [x,y]=this.focus.split(',').map(Number), p=[x+offset[0],y+offset[1]];
    if (onGrid(this.doc,...p)) {
      this.focusCell(p);
      this.buttons.get(String(p)).scrollIntoView({block:'nearest',inline:'nearest'});
      this.position(p);
    }
  }

  point(e) {
    const rect=$('grid').getBoundingClientRect();
    const index=(v,n)=>Math.min(n-1,Math.max(0,Math.floor(v*n)));
    return [index((e.clientX-rect.left)/rect.width,this.doc.width_cells),
      index((e.clientY-rect.top)/rect.height,this.doc.depth_cells)];
  }
  startStroke(e) {
    if (e.button!==0 || !e.isPrimary || this.stroke || this.pan) return;
    e.preventDefault();
    const a=this.point(e);
    this.focusCell(a);
    $('grid').setPointerCapture(e.pointerId);
    this.stroke={id:e.pointerId,a,b:a,trail:[a],visited:new Set([String(a)])};
    this.previewStroke(e);
  }
  previewStroke(e) {
    const s=this.stroke, b=this.point(e);
    this.position(b);
    if (!s || s.id!==e.pointerId) return;
    if (this.tool==='paint'||this.tool==='erase') {
      for (const xy of line(s.b,b)) if (!s.visited.has(String(xy))) {
        s.visited.add(String(xy)); s.trail.push(xy);
      }
    }
    s.b=b;
    this.clearPreview();
    try {
      const first=this.ops(s)[0];
      if (!first) return;
      for (const p of first.cells) this.buttons.get(String(p)).classList.add(first.remove?'remove':'add');
      const span=Math.abs(b[0]-s.a[0])+1,depth=Math.abs(b[1]-s.a[1])+1;
      if (['outline','slab','terrain'].includes(this.tool))
        $('position').textContent=`${span} × ${depth} cells · ${inches(span*this.doc.tile_size_um)} × ${inches(depth*this.doc.tile_size_um)} in`;
    } catch { /* The final action reports a validation error once. */ }
  }
  clearPreview() {
    for (const b of all('#grid .add,#grid .remove')) b.classList.remove('add','remove');
  }
  cancel() {
    if (!this.stroke) return;
    this.stroke=null;
    this.clearPreview();
    this.position();
  }
  finishStroke(e) {
    if (this.stroke?.id!==e.pointerId) return;
    this.previewStroke(e);
    const s=this.stroke;
    this.cancel();
    this.applyStroke(s);
  }
  ops({a,b,trail}) {
    const z=this.z, t=this.tool;
    if (t==='select') return [];
    if (t==='fill') return [{z,cells:interior(this.doc,z,a)}];
    if (t==='paint'||t==='erase') return [{z,cells:trail,
      remove:t==='erase' || (this.doc.layers[z]||[]).some(p=>String(p)===String(a))}];
    const max=maxLayers(this.doc)-z;
    const height=number('height',max), sill=t==='window'?number('sill',max):0;
    if (height+sill>max) throw Error('This opening exceeds the height limit.');
    if (height>4096) throw Error('Use up to 4,096 layers per operation.');
    return shape(t,a,b,z,height,sill);
  }
  applyStroke(s) {
    try {
      if (this.tool==='select') {
        const [x,y]=s.b, z=this.z;
        this.setLevel(z,this.doc.layers[z]?.some(p=>String(p)===String(s.b))?{x,y,z}:null);
        return;
      }
      const ops=this.ops(s);
      if (!this.commit(apply(this.doc,ops))) {
        notice(ops[0].remove?'No cells here to remove. Check your layer.':'These cells are already filled.');
      } else if (this.tool==='terrain' && ops.length<+$('height').value) {
        notice(`This footprint fits ${ops.length} steps. Draw a wider base to fit more.`);
      }
    } catch(error) { notice(error.message); }
  }
}
