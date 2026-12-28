import {$} from './ui.js';

// Render the actual authenticated PDF locally. No PDF URL, browser plug-in,
// third-party viewer or second implementation of the page layout.
export class PlanPreview {
  constructor() {
    this.epoch=0;
    const dialog=$('plans');
    dialog.onclose=()=>this.release();
    $('plan-section').onchange=()=>this.page(+$('plan-section').value);
    $('plan-prev').onclick=()=>this.page(this.number-1);
    $('plan-next').onclick=()=>this.page(this.number+1);
    $('plan-minus').onclick=()=>this.page(this.number,this.zoom/1.5);
    $('plan-plus').onclick=()=>this.page(this.number,this.zoom*1.5);
    $('plan-fit').onclick=()=>this.page(this.number,1);
    $('plan-page').onchange=()=>{
      const n=$('plan-page').valueAsNumber;
      if (this.book && Number.isInteger(n) && n>=1 && n<=this.book.numPages) this.page(n);
      else $('plan-page').value=this.number;
    };
    $('plan-page').onkeydown=e=>{ if (e.key==='Enter') e.target.blur(); };
    this.resize=new ResizeObserver(()=>{
      if (dialog.open && this.width!==$('plan-view').clientWidth) this.page(this.number);
    });
  }
  async open(bytes,valid) {
    const epoch=++this.epoch;
    try {
      await import('./pdf-compat.mjs');
      const pdf=await import('../pdfjs/pdf.min.mjs');
      if (epoch!==this.epoch) return;
      pdf.GlobalWorkerOptions.workerSrc=new URL('./pdf-worker.mjs',import.meta.url).href;
      const task=pdf.getDocument({data:new Uint8Array(bytes),useSystemFonts:true,isEvalSupported:false});
      this.task=task;
      const book=await task.promise, outline=await book.getOutline();
      const sections=await Promise.all((outline||[]).map(async row=>({
        name:row.title, page:1+await book.getPageIndex(row.dest[0])
      })));
      if (epoch!==this.epoch) return;
      valid();
      this.book=book;
      this.sections=sections;
      $('plan-section').replaceChildren(...sections.map(s=>new Option(s.name,s.page)));
      $('plan-page').max=book.numPages;
      $('plan-total').textContent='of '+book.numPages;
      $('plans').showModal();
      $('plans').querySelector('[data-close]').focus({preventScroll:true});
      this.page(sections.find(s=>s.name==='Placement list')?.page||1,1);
      this.resize.observe($('plan-view'));
    } catch (error) {
      if (epoch!==this.epoch) return;
      this.release();
      if (error.name==='AbortError') throw error;
      throw Error('Could not preview the PDF here. Download plans to open it locally.');
    }
  }
  async page(number,zoom=this.zoom) {
    if (!this.book) return;
    const epoch=++this.epoch;
    this.rendering?.cancel();
    const view=$('plan-view'), same=number===this.number;
    const center=(view.scrollLeft+view.clientWidth/2)/Math.max(1,view.scrollWidth);
    const middle=(view.scrollTop+view.clientHeight/2)/Math.max(1,view.scrollHeight);
    this.width=view.clientWidth;
    this.number=number;
    this.zoom=Math.max(.66,Math.min(6,zoom));
    $('plan-page').value=number;
    $('plan-section').value=this.sections.filter(s=>s.page<=number).at(-1)?.page;
    $('plan-prev').disabled=number<=1;
    $('plan-next').disabled=number>=this.book.numPages;
    $('plan-minus').disabled=this.zoom<=.66;
    $('plan-plus').disabled=this.zoom>=6;
    $('plan-fit').textContent=this.zoom===1?'Fit':Math.round(this.zoom*100)+'%';
    $('plan-status').textContent='Preparing page '+number+'…';
    try {
      const page=await this.book.getPage(number);
      if (epoch!==this.epoch) return;
      const width=Math.max(120,this.width-26)*this.zoom;
      const scale=Math.min(3200,width*Math.max(1.5,devicePixelRatio))/page.getViewport({scale:1}).width;
      const viewport=page.getViewport({scale});
      const canvas=document.createElement('canvas');
      canvas.width=Math.ceil(viewport.width);
      canvas.height=Math.ceil(viewport.height);
      canvas.style.width=width+'px';
      canvas.setAttribute('aria-label','PDF page '+number);
      this.rendering=page.render({canvas,viewport});
      await this.rendering.promise;
      if (epoch!==this.epoch) return;
      view.replaceChildren(canvas);
      view.scrollTo(same?center*view.scrollWidth-view.clientWidth/2:0,
                    same?middle*view.scrollHeight-view.clientHeight/2:0);
      $('plan-status').textContent=`Page ${number} of ${this.book.numPages} · Print at 100% / Actual Size.`;
    } catch {
      if (epoch===this.epoch) {
        view.replaceChildren();
        $('plan-status').textContent='Page unavailable here. Download plans to view the PDF.';
      }
    }
  }
  release() {
    ++this.epoch;
    if ($('plans')?.open) $('plans').close();
    this.resize.disconnect();
    this.rendering?.cancel();
    this.task?.destroy().catch(()=>{});
    this.task=this.book=this.rendering=this.number=null;
    $('plan-view')?.replaceChildren();
  }
}
