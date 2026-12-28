import {$,element,label} from './ui.js';
import {PlanPreview} from './plans.js';
import {inches} from './model.mjs';

function draw(parent,kind,props) {
  const node=document.createElementNS('http://www.w3.org/2000/svg',kind);
  for (const [key,value] of Object.entries(props)) node.setAttribute(key,value);
  parent.append(node);
  return node;
}
function interactive(node,title,action) {
  node.setAttribute('aria-label',title);
  node.setAttribute('role','button');
  node.setAttribute('tabindex','0');
  draw(node,'title',{}).textContent=title;
  node.onclick=action;
  node.onkeydown=e=>{ if (['Enter',' '].includes(e.key)){e.preventDefault();action();} };
}

// Reconstruct interior grid edges for hit testing on one enlarged piece.
// The server checks every explicit choice against the authorized component.
function candidates(p,side) {
  const result=[];
  const inside=(x,y)=>{
    let odd=false;
    for (const ring of p.cuts) for (let i=0;i<ring.length;i++) {
      const a=ring[i],b=ring[(i+1)%ring.length];
      if (a[0]===b[0] && a[0]>x && (a[1]>y)!==(b[1]>y)) odd=!odd;
    }
    return odd;
  };
  for (let y=0;y<p.height_um/side;y++) for(let x=0;x<p.width_um/side;x++) {
    const u=p.x_um+x*side, v=p.y_um+y*side, cx=u+side/2, cy=v+side/2;
    if(!inside(cx,cy)) continue;
    const key=[p.layer,p.origin_cells[0]+x,p.origin_cells[1]+y];
    if(x && inside(cx-side,cy)) result.push({key:[...key,'v'],a:[u,v],b:[u,v+side]});
    if(y && inside(cx,cy-side)) result.push({key:[...key,'h'],a:[u,v],b:[u+side,v]});
  }
  return result;
}

export class Press {
  constructor(api,queue,run) {
    Object.assign(this,{api,queue,run});
    this.urls=new Map();
    this.preview=new PlanPreview();
    $('preview-plans').onclick=()=>run(()=>this.download('pdf',true));
    $('save-export').onclick=()=>run(()=>this.download($('export-format').value,false,true));
    $('save-plans').onclick=()=>{
      $('plans').close();
      run(()=>this.download('pdf'));
    };
    $('assembly-labels').onchange=()=>{
      run(()=>this.load(this.bed,this.index,this.edition,this.scores,$('assembly-labels').checked));
    };
    this.choices=new Map();
    $('draft').onclick=()=>run(()=>this.select('draft'));
    $('approved').onclick=()=>run(()=>this.select('approved'));
    $('approve').onclick=()=>run(async()=>{
      if (queue.dirty || queue.pending) throw Error('Save this draft before approving it.');
      this.review=await api.command('project-approve',this.identity());
      await this.select('approved');
    });
    $('history').onclick=()=>run(()=>this.history());
    $('bed').onchange=()=>run(()=>this.load($('bed').value,0));
    $('prev-sheet').onclick=()=>this.page(this.index-1);
    $('next-sheet').onclick=()=>this.page(this.index+1);
    $('score-piece').onchange=()=>{
      this.piece=$('score-piece').value || null;
      this.render();
    };
    $('scoring').onclick=()=>{
      if (this.piece) this.piece=null;
      else this.scoring=!this.scoring;
      this.render();
    };
    for (const type of ['ai','pdf','zip']) $(type).onclick=()=>run(()=>this.download(type));
  }
  identity() {
    return {project:this.queue.id,expectedRevision:this.queue.revision};
  }
  async open() {
    this.review=await this.api.command('project-review',this.identity());
    await this.select(this.review.approvedRevision===this.queue.revision?'approved':'draft');
  }
  async select(version,fromHistory) {
    const token=version==='draft'?this.queue.revision:version==='approved'
      ?this.review.approvedRevision:fromHistory.acceptedRevision;
    const edition={project:this.queue.id,version,expectedRevision:token};
    await this.load($('bed').value,0,edition);
  }
  async load(bed,index,edition=this.edition,scores=this.choices.get(edition.expectedRevision)||[],
             labels=this.job?.assembly_labels??true) {
    const changed=edition!==this.edition;
    let job;
    try {
      job=await this.api.command('project-layout',{...edition,bed,scores,labels});
      if (job.assembly_labels!==labels || job.label_count!==(labels?job.piece_count:0))
        throw Error('The assembly label selection could not be verified.');
      if (edition.version==='approved' && job.source_sha256!==this.review.approvedDigest)
        throw Error('The approved model could not be verified.');
    } catch(error){
      if(this.job) $('bed').value=this.job.bed;
      $('assembly-labels').checked=this.job?.assembly_labels??true;
      throw error;
    }
    this.job=job;
    this.edition=edition;
    this.choices.set(edition.expectedRevision,scores);
    this.scores=scores;
    if (changed || bed!==this.bed) {
      this.piece=null;
      this.scoring=false;
    }
    this.bed=bed;
    const {approved,approvedRevision,ordinal}=this.review;
    const {version}=edition;
    const locked=approvedRevision===this.queue.revision;
    $('approval-status').textContent=locked?`Revision ${ordinal} approved. Your next edit starts a new draft.`:
      approved?`Draft r${ordinal} · Approved r${approved} preserved`:`Draft r${ordinal} · Check the pieces before approval.`;
    $('approved').hidden=!approved;
    $('editions').hidden=!approved && version!=='history';
    $('draft').setAttribute('aria-pressed',version==='draft');
    $('approved').setAttribute('aria-pressed',version==='approved');
    $('approve').hidden=locked || version!=='draft';
    label($('approve'),`Approve revision ${ordinal}`,'check');
    $('edition-name').textContent=`${{draft:'Draft', approved:'Approved', history:'Saved'}[version]} · r${job.source_revision}`;
    $('pdf').dataset.testid=`download-${version}-pdf`;
    $('zip').dataset.testid=`download-${version}-bundle`;
    $('ai').dataset.testid=`download-${version}-ai`;
    this.page(index,!!this.piece);
  }
  page(index,preserve=false) {
    $('download-status').textContent='';
    this.index=index;
    if (!preserve) this.piece=null;
    this.render();
  }
  render() {
    const svg=$('layout'), job=this.job, list=job.sheets, sheet=list[this.index];
    const text=$('score-help'), message=$('layout-message');
    $('sheet-info').textContent=sheet?`${sheet.number} of ${list.length}`:'No sheets';
    $('prev-sheet').disabled=!sheet || this.index===0;
    $('next-sheet').disabled=!sheet || this.index===list.length-1;
    $('scoring').disabled=$('ai').disabled=!sheet;
    $('scoring').setAttribute('aria-pressed',this.scoring);
    $('scoring').textContent=this.piece?'Whole sheet':this.scoring?'Done scoring':'Add scores';
    label($('ai'),list.length>1?`Download sheet ${sheet.number} .ai`:'Download sheet .ai','download');
    $('quantity').textContent=`${job.piece_count} ${job.piece_count===1?'piece':'pieces'} total · ${job.score_count} ${job.score_count===1?'score':'scores'}`;
    $('piece-picker').hidden=!sheet;
    $('mark-key').hidden=!sheet || !job.assembly_labels;
    $('assembly-labels').checked=job.assembly_labels;
    $('assembly-labels').disabled=!sheet;
    $('label-note').textContent=!sheet?'Draw a piece to add labels.':job.assembly_labels
      ?'Confirm black marking with the lab before cutting. The PDF lists each piece and where it goes.'
      :'PDF labels only. The .ai sheets contain cuts and any scores you chose.';
    svg.classList.toggle('detail',!!this.piece);
    svg.replaceChildren();
    message.hidden=!!sheet;
    if (!sheet) {
      message.textContent='Draw a few cells to create your first laser sheet.';
      text.textContent='Paper plans and the project kit are still available.';
      return;
    }
    {
      const picker=$('score-piece');
      picker.replaceChildren(new Option(this.scoring?'Choose a piece to score':'Whole sheet · inspect a piece',''));
      for (const p of sheet.placements)
        picker.add(new Option(`${p.id} · ${inches(p.width_um)} × ${inches(p.height_um)} in`,p.id));
      picker.value=this.piece||'';
    }
    const width=sheet.width_um, height=sheet.height_um, margin=job.margin_um;
    const focus=sheet.placements.find(p=>p.id===this.piece);
    const gap=Math.max(width,height)*.042;
    const pad=Math.max(focus?.width_um,focus?.height_um)*.1;
    svg.setAttribute('viewBox',(focus?[focus.x_um-pad,focus.y_um-pad,focus.width_um+2*pad,focus.height_um+2*pad]
      :[-gap,-gap,width+gap*2,height+gap*2]).join(' '));
    svg.setAttribute('role',focus && !this.scoring?'img':'group');
    if (!focus) {
      draw(svg,'rect',{width,height,fill:'#fffefb'});
      draw(svg,'rect',{x:margin,y:margin,width:width-2*margin,height:height-2*margin,class:'guide'});
    }
    for (const p of focus?[focus]:sheet.placements) {
      const path=draw(svg,'path',{d:p.cuts.map(ring=>'M'+ring.join('L')+'Z').join(' '),class:'path','fill-rule':'evenodd'});
      draw(path,'title',{}).textContent=`${p.id} · Layer ${p.layer}`;
      if (!focus) {
        path.classList.add('choice');
        interactive(path,(this.scoring?'Score ':'Inspect ')+p.id,()=>{
          this.piece=p.id;
          this.render();
        });
      } else {
        path.classList.add('focused');
        const [x,y]=p.origin_cells;
        text.textContent=`${p.id} · Layer ${p.layer}, piece ${p.id.split('-P')[1]} · Grid (${x}, ${y}) · ${inches(p.width_um)} × ${inches(p.height_um)} in`;
      }
      if (focus && this.scoring) {
        const edges=candidates(p,job.tile_size_um);
        const applied=new Set(this.scores.map(String));
        for (const edge of edges) draw(svg,'path',{d:'M'+edge.a+'L'+edge.b,class:'edge'});
        text.textContent=edges.length?
          `${p.id} · Select a dashed edge to score it. Select yellow to undo. These marks apply only to this export.`:
          `${p.id} is one cell. Choose a larger piece to add scores.`;
        for (const {key,a,b} of edges) {
          const mark=String(key);
          // Leave the ends clear so a touch at an intersection cannot mark
          // the wrong seam. Give every target a real keyboard focus box.
          const vertical=key[3]==='v',size=job.tile_size_um;
          const width=size*(vertical ? .42 : .58),height=size*(vertical ? .58 : .42);
          const hit=draw(svg,'rect',{class:'hit',x:(a[0]+b[0]-width)/2,y:(a[1]+b[1]-height)/2,
            width,height,rx:size*.08,'data-mark':mark});
          const selected=applied.has(mark);
          hit.setAttribute('aria-pressed',selected);
          interactive(hit,`Score ${key[3]==='v'?'vertical':'horizontal'} edge ${key[1]}, ${key[2]}`,()=>{
            if (!selected && this.scores.length>=4096) {
              text.textContent='Up to 4,096 score lines fit in one job. Select a yellow edge to remove a mark.';
              return;
            }
            const scores=selected?this.scores.filter(row=>String(row)!==mark):[...this.scores,key];
            this.run(()=>this.load(this.bed,this.index,this.edition,scores)).then(()=>{
              svg.querySelector(`[data-mark="${mark}"]`)?.focus({preventScroll:true});
            });
          });
        }
      }
      for (const [a,b] of p.scores) draw(svg,'path',{d:'M'+a+'L'+b,class:'path score','pointer-events':'none'});
      if (job.assembly_labels) {
        const d=p.label.paths.map(line=>'M'+line.join('L')).join(' ');
        draw(svg,'path',{d,class:'assembly-mark','aria-label':p.id,'data-piece':p.id,
          'stroke-width':Math.max(job.label_stroke_um,p.label.height_um/11)});
      }
    }
    if (!focus) text.textContent=this.scoring?'Choose a piece to enlarge, then pick individual grid edges.':
      `${sheet.placements.length} on this sheet · ${width/25400} × ${height/25400} in · ${job.score_count?'Scores apply to this export only.':'Interior cell edges stay uncut.'}`;
  }
  async history(before=null) {
    const rows=await this.api.command('project-history',{project:this.queue.id,expectedRevision:before});
    if (before===null) $('edits').replaceChildren();
    for (const row of rows.editions) {
      const b=element('button');
      const state=row.approvedDigest?'Approved':row.acceptedRevision===this.queue.revision?'Draft':'Saved';
      b.append(element('strong','',`${state} r${row.ordinal} · ${row.title}`),
        element('span','small',new Date(row.date).toLocaleString()));
      b.onclick=()=>{
        $('revisions').close();
        this.run(()=>this.select(row.acceptedRevision===this.review.approvedRevision?'approved':
          row.acceptedRevision===this.queue.revision?'draft':'history',row));
      };
      $('edits').append(b);
    }
    $('older').hidden=!rows.next;
    $('older').onclick=()=>this.run(()=>this.history(rows.next));
    if (!$('revisions').open) $('revisions').showModal();
  }
  async download(format,preview=false,toFiles=false) {
    if (this.queue.dirty || this.queue.pending) throw Error('Save this draft before downloading.');
    const fields={...this.edition,format,bed:this.bed,scores:this.scores,labels:this.job.assembly_labels};
    if (format==='ai') fields.sheet=this.index+1;
    const status=$('download-status');
    status.textContent='Preparing your '+format.toUpperCase()+'…';
    let bytes;
    try { bytes=await this.api.binary('project-export',fields); }
    catch(error) { status.textContent='Download failed. Try again.'; throw error; }
    if (preview) {
      status.textContent='';
      return this.preview.open(bytes,this.api.valid);
    }
    const type={ai:'application/postscript',pdf:'application/pdf',zip:'application/zip'}[format];
    const a=element('a');
    const name=this.job.source_name.replace(/[^\p{L}\p{N}_-]+/gu,'-').slice(0,65);
    const sheet=format==='ai'?'-sheet-'+String(fields.sheet).padStart(2,'0'):'';
    a.download=`${name}-${fields.version}-r${this.job.source_revision}${sheet}.${format}`;
    if (toFiles) {
      status.textContent='Choose a folder in Files.';
      try {
        const path=await this.api.saveExport(a.download,bytes);
        status.textContent=path?'Saved in Files · '+path:'Save cancelled.';
      } catch (error) {
        status.textContent='Could not confirm the save. Check Files.';
        throw error;
      }
      return;
    }
    const url=URL.createObjectURL(new Blob([bytes],{type}));
    a.href=url;
    document.body.append(a);
    a.click();
    a.remove();
    status.textContent='Download ready · '+a.download;
    this.urls.set(url,setTimeout(()=>{URL.revokeObjectURL(url);this.urls.delete(url);},30000));
  }
  clear() {
    this.preview.release();
    this.choices.clear();
    $('assembly-labels').checked=true;
    this.edition=this.job=this.review=this.piece=this.scores=null;
    $('score-piece').replaceChildren();
    $('layout').replaceChildren();
    $('edits').replaceChildren();
    $('bed').value='24x36';
  }
  dispose() {
    this.clear();
    for (const [url,timer] of this.urls) {
      clearTimeout(timer);
      URL.revokeObjectURL(url);
    }
    this.urls.clear();
  }
}
