import {signature} from './model.mjs';

export const decode = data => JSON.parse(new TextDecoder('utf-8',{fatal:true}).decode(data));
const every = 30000, pause = 2000;
const conflict = () => Object.assign(Error('A newer draft exists.'),{status:409});

// Edits replace immutable documents. Save a snapshot and only acknowledge the
// exact generation that was sent, even when the accepted token stays the same.
export class SaveQueue {
  constructor(api, onStatus, drawing, changed) {
    Object.assign(this,{api,onStatus,drawing,changed});
    this.edit = this.saved = 0;
    this.timer = setInterval(()=>this.tick(),250);
  }
  get dirty() { return this.edit !== this.saved; }
  reset(id=null, doc=null, revision=null) {
    if (this.pending) throw Error('A save is still in progress.');
    Object.assign(this,{id,doc,revision,uncertain:null,error:null,deadline:performance.now()+every});
    this.saved=++this.edit;
    if (id && !revision) this.mark(doc);
    else this.show();
  }
  mark(doc) {
    this.doc=doc;
    this.edit++;
    this.lastEdit=performance.now();
    this.changed();
    this.show();
  }
  show() {
    if (!this.id || this.disposed) return;
    const due=Math.max(this.deadline,this.dirty?this.lastEdit+pause:0);
    this.onStatus({dirty:this.dirty,saving:!!this.pending,error:this.error,
      seconds:Math.max(0,Math.ceil((due-performance.now())/1000))});
  }
  tick() {
    if (!this.id || this.disposed || this.pending || this.error) return;
    const now=performance.now();
    if (now>=this.deadline) {
      if (!this.dirty) this.deadline=now+every;
      else if (!this.drawing() && now-this.lastEdit>=pause) void this.once();
    }
    this.show();
  }
  async reconcile() {
    const sent=this.uncertain;
    let current;
    try {
      current=await this.api.open(this.id,null);
    } catch (e) {
      if (sent.expectedRevision!==null || e.status!==404) throw e;
    }
    if (current && signature(decode(current.data))===signature(sent.doc)) {
      this.revision=current.acceptedRevision;
      this.saved=sent.edit;
    } else if ((current?.acceptedRevision ?? null)!==sent.expectedRevision) {
      throw conflict();
    }
    // A retry is safe only now, after proving that no other draft won.
    this.uncertain=null;
  }
  async persist() {
    if (this.uncertain) await this.reconcile();
    if (!this.dirty || this.disposed || this.drawing()) return;
    const sent={edit:this.edit,doc:this.doc,expectedRevision:this.revision};
    const data=new TextEncoder().encode(JSON.stringify(sent.doc));
    if (data.length>32*1024*1024) throw Error('This draft exceeds 32 MiB. Undo the last edit or reduce the stack.');
    try {
      const receipt=await this.api.save({id:this.id, title:sent.doc.name, expectedRevision:this.revision, data});
      this.revision=receipt.acceptedRevision;
      this.saved=sent.edit;
    } catch (error) {
      if (error.status && error.status<500) throw error;
      this.uncertain=sent;
      await this.reconcile();
      if (this.saved!==sent.edit) throw error;
    }
  }
  async once() {
    if (this.pending) return this.pending;
    if (this.disposed || this.error?.status===409 || this.drawing()) return false;
    if (!this.dirty) return true;
    this.error=null;
    this.pending=this.persist().then(()=>true, error=>{this.error=error;return false;}).finally(()=>{
      this.pending=null;
      this.deadline=performance.now()+every;
      this.show();
    });
    this.show();
    return this.pending;
  }
  async flush() {
    do {
      if (!await this.once()) return false;
    } while (this.dirty);
    return !this.disposed && !this.drawing();
  }
  dispose() {
    clearInterval(this.timer);
    this.disposed=true;
    this.doc=this.uncertain=null;
  }
}
