import {sameModel} from './model.mjs';

export const decode = data => JSON.parse(new TextDecoder('utf-8',{fatal:true}).decode(data));
const conflict = () => Object.assign(Error('A newer draft exists.'),{status:409});

// One explicit Save accepts exactly one immutable snapshot. A stroke or
// another edit during the request stays local until the next Save.
export class SaveQueue {
  constructor(api, onStatus, drawing, changed) {
    Object.assign(this,{api,onStatus,drawing,changed});
  }
  get dirty() { return !!this.id && (!!this.uncertain || !sameModel(this.doc,this.checkpoint)); }
  reset(id=null, doc=null, revision=null) {
    if (this.pending) throw Error('A save is still in progress.');
    Object.assign(this,{id,doc,revision,uncertain:null,error:null,checkpoint:revision?doc:null});
    this.changed();
    this.show();
  }
  mark(doc) {
    this.doc=doc;
    if (!this.dirty) this.error=null;
    this.changed();
    this.show();
  }
  show() {
    if (!this.id || this.disposed) return;
    this.onStatus({dirty:this.dirty,saving:!!this.pending,error:this.error});
  }
  async reconcile() {
    const sent=this.uncertain;
    let current;
    try {
      current=await this.api.open(this.id,null);
    } catch (e) {
      if (sent.expectedRevision!==null || e.status!==404) throw e;
    }
    if (current && sameModel(decode(current.data),sent.doc)) {
      this.revision=current.acceptedRevision;
      this.checkpoint=sent.doc;
    } else if ((current?.acceptedRevision ?? null)!==sent.expectedRevision) {
      throw conflict();
    }
    // A retry is safe only after proving no other draft won.
    this.uncertain=null;
  }
  async persist(snapshot) {
    if (this.uncertain) await this.reconcile();
    if (this.disposed || sameModel(snapshot,this.checkpoint)) return;
    const sent={doc:snapshot,expectedRevision:this.revision};
    const data=new TextEncoder().encode(JSON.stringify(snapshot));
    if (data.length>32*1024*1024) throw Error('This draft exceeds 32 MiB. Undo the last edit or reduce the stack.');
    try {
      const receipt=await this.api.save({id:this.id, title:snapshot.name, expectedRevision:this.revision, data});
      this.revision=receipt.acceptedRevision;
      this.checkpoint=snapshot;
    } catch (error) {
      if (error.status && error.status<500 && error.status!==408) throw error;
      this.uncertain=sent;
      await this.reconcile();
      if (!sameModel(this.checkpoint,snapshot)) throw error;
    }
  }
  async save() {
    if (this.pending) return this.pending;
    if (this.disposed || this.error?.status===409 || this.drawing()) return false;
    if (!this.dirty) return true;
    this.error=null;
    this.pending=this.persist(this.doc).then(()=>true, error=>{this.error=error;return false;}).finally(()=>{
      this.pending=null;
      this.show();
    });
    this.show();
    return this.pending;
  }
  dispose() {
    this.disposed=true;
    this.doc=this.uncertain=this.checkpoint=null;
  }
}
