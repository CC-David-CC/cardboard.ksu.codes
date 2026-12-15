// Grid operations produce new normalized layers. Unchanged levels are shared
// with the undo history. Only the six physical fields ever leave this editor.
export const limit = 304800;
export const maxLayers = doc => Math.floor(limit/doc.thickness_um);
export const top = doc => Number(Object.keys(doc.layers).at(-1) ?? 0);
export const cellId = ([x,y]) => y*48 + x;
export const coords = index => [index%48, Math.floor(index/48)];
export const inches = um => Number((um/25400).toFixed(4));
export const mm = um => Number((um/1000).toFixed(3));
export const count = doc => Object.values(doc.layers).reduce((n,cells)=>n+cells.length,0);

// Suggest names for new drafts only. Revisions always follow the project ID.
export function suggestName(base, titles) {
  const used=new Set(Array.from(titles, title=>title.toLowerCase()));
  let name=base;
  for (let n=2;used.has(name.toLowerCase());n++) {
    const suffix=' '+n;
    name=[...base].slice(0,100-suffix.length).join('').trimEnd()+suffix;
  }
  return name;
}

// Keep one interactive operation within the same work budget as fabrication.
// Occupied levels are counted separately from the height of a sparse stack.
function checkSize(levels, cells) {
  if (levels>4096 || cells>250000)
    throw Error('Use up to 4,096 occupied layers and 250,000 cells per model. Try fewer layers or a smaller outline.');
}

export function validate(doc) {
  if (!doc.name.trim() || /[\x00-\x1f\x7f<>]/.test(doc.name) || [...doc.name].length > 100)
    throw Error('Choose a plain text name, up to 100 characters.');
  for (const n of [doc.width_cells,doc.depth_cells,doc.tile_size_um,doc.thickness_um])
    if (!Number.isSafeInteger(n) || n < 1) throw Error('Use whole cells and a positive thickness in millimeters.');
  if (doc.tile_size_um < 6350 || doc.width_cells*doc.tile_size_um>limit || doc.depth_cells*doc.tile_size_um>limit)
    throw Error(`The sheet is too large. Use up to ${Math.floor(limit/doc.tile_size_um)} cells on each side for this grid.`);
  if (top(doc)>=maxLayers(doc)) throw Error('Thickness puts the stack above 12 inches. Use thinner material.');
  checkSize(Object.keys(doc.layers).length,count(doc));
  for (const cells of Object.values(doc.layers))
    if (cells.some(([x,y])=>x>=doc.width_cells || y>=doc.depth_cells))
      throw Error('Some cells would be lost. Keep a larger footprint or remove those cells first.');
}

// Densify fast pointer moves. A diagonal stroke stays edge-connected.
export function line([x,y],[endX,endY]) {
  const result = [[x,y]];
  const dx = Math.abs(endX-x), dy = Math.abs(endY-y);
  const sx = Math.sign(endX-x), sy = Math.sign(endY-y);
  let d = dx-dy;
  while (x!==endX || y!==endY) {
    if (d>=0 && x!==endX || y===endY) { d-=dy; x+=sx; }
    else { d+=dx; y+=sy; }
    result.push([x,y]);
  }
  return result;
}

function rectangle(x0,y0,x1,y1,outline) {
  const points = [];
  for (let y=y0;y<=y1;y++) for (let x=x0;x<=x1;x++)
    if (!outline || x===x0 || x===x1 || y===y0 || y===y1) points.push([x,y]);
  return points;
}

export function shape(tool, [x,y], [u,v], z, height, sill=0) {
  const opening = tool==='door' || tool==='window';
  const x0=Math.min(x,u), x1=Math.max(x,u), y0=Math.min(y,v), y1=Math.max(y,v);
  if (tool==='terrain') {
    const steps=Math.ceil(Math.min(x1-x0+1,y1-y0+1)/2);
    return Array.from({length:Math.min(height,steps)}, (_,i)=>({
      z:z+i, cells:rectangle(x0+i,y0+i,x1-i,y1-i,false),
    }));
  }
  const straight = tool==='wall' || opening;
  const end = (x1-x0 >= y1-y0) ? [u,y] : [x,v];
  const cells=straight ? line([x,y],end) : rectangle(x0,y0,x1,y1,tool==='outline');
  return Array.from({length:height}, (_,i)=>({z:z+sill+i, cells, remove:opening}));
}

export function apply(doc, operations) {
  const layers = {...doc.layers};
  let changed = false, total=count(doc), levels=Object.keys(layers).length;
  for (const {z, cells, remove=false} of operations) {
    if (!Number.isInteger(z) || z<0 || z>=maxLayers(doc))
      throw Error(`Keep the stack below layer ${maxLayers(doc)}. Lower the height or start further down.`);
    const ids = new Set((layers[z]||[]).map(cellId)), before=ids.size;
    for (const p of cells) {
      if (p[0]<0 || p[1]<0 || p[0]>=doc.width_cells || p[1]>=doc.depth_cells) throw Error('Outside the sheet.');
      if (remove) ids.delete(cellId(p));
      else ids.add(cellId(p));
    }
    if (ids.size===before) continue;
    total+=ids.size-before;
    levels+=Number(!!ids.size)-Number(!!before);
    checkSize(levels,total);
    changed=true;
    if (!ids.size) delete layers[z];
    else layers[z]=[...ids].sort((a,b)=>a-b).map(coords);
  }
  return changed ? {...doc, layers} : doc;
}

export function nextEmpty(doc,z) {
  while (++z < maxLayers(doc)) if (!doc.layers[z]) return z;
  return null;
}

export function repeat(doc,z,copies) {
  const cells=doc.layers[z];
  if (!cells) throw Error('Draw something on this layer first.');
  if (!Number.isSafeInteger(copies) || copies<1 || z+copies>=maxLayers(doc))
    throw Error('Choose a number of copies that fits above this layer.');
  const start=nextEmpty(doc,z);
  if (start==null || start+copies>maxLayers(doc)) throw Error('No room for these layers above.');
  checkSize(Object.keys(doc.layers).length+copies,count(doc)+cells.length*copies);
  const layers={...doc.layers};
  for (let i=0;i<copies;i++) {
    if (layers[start+i]) throw Error(`Layer ${start+i} is occupied. Use fewer copies or choose a higher layer.`);
    layers[start+i]=cells;
  }
  return [{...doc,layers},start+copies-1];
}

// The server and editor normalize coordinates, but object key order can
// differ. Undo and repeating a layer reuse whole immutable cell arrays.
export function sameModel(a,b) {
  if (a===b) return true;
  if (!a || !b || a.name!==b.name || a.tile_size_um!==b.tile_size_um ||
      a.thickness_um!==b.thickness_um || a.width_cells!==b.width_cells ||
      a.depth_cells!==b.depth_cells) return false;
  if (a.layers===b.layers) return true;
  const levels=Object.keys(a.layers);
  if (levels.length!==Object.keys(b.layers).length) return false;
  return levels.every(z=>{
    const left=a.layers[z],right=b.layers[z];
    return left===right || left.length===right?.length &&
      left.every(([x,y],i)=>x===right[i][0] && y===right[i][1]);
  });
}
