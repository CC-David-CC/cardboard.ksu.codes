import {$,element,icon} from './ui.js';

const original = {
  'gable-house':['A pitched roof and two openings in a familiar form.','Layered walls'],
  'wandering-arch':['Floating islands and stairs leave space between levels.','Air gaps'],
  'future-shock':['Offset floor plates frame a central open space.','Courtyards'],
};

function studyCard(study, inspect, edit) {
  const name=study.document.name;
  const item=element('article','model-card');
  item.dataset.study=study.id;
  const peek=element('button','peek');
  const image=element('img');
  image.src='data:image/png;base64,'+study.preview;
  image.alt='';
  const view=element('span','view-label','Explore 3D');
  view.prepend(icon('cube'));
  peek.append(image,view);
  peek.setAttribute('aria-label','Explore '+name+' in 3D');
  peek.onclick=()=>inspect(study);
  const text=element('div','model-info');
  const tag=study.site_layers ? 'Building + terrain' : 'Building';
  const [hint,topic]=original[study.id]||[
    study.site_layers?`Layers 0–${study.site_layers-1} form the site.`:'Start with the building alone.',tag,
  ];
  text.append(element('span','eyebrow',topic), element('h3','',name), element('p','',hint));
  const use=element('button','use');
  use.setAttribute('aria-label','Edit a copy of '+name);
  use.append(icon('pencil'),element('span','','Edit a copy'));
  use.onclick=()=>edit(study);
  text.append(use);
  item.append(peek,text);
  return item;
}

// Only authored, in-package studies reach this view. It has no project IDs.
export function showLibrary({architecture,studies}, inspect, edit) {
  const grid=$('architecture'), filter=$('style-filter');
  const byStyle=new Map();
  filter.replaceChildren(new Option('All styles',''));
  grid.replaceChildren();
  for (const study of architecture) {
    const {style,description}=study;
    let row=byStyle.get(style);
    if (!row) {
      row=element('section','study-pair');
      byStyle.set(style,row);
      const guide=element('div','compare');
      guide.append(element('span','eyebrow','Pair '+String(byStyle.size).padStart(2,'0')),
        element('h2','',style),element('p','',description));
      row.append(guide);
      filter.add(new Option(style,style));
      grid.append(row);
    }
    row.append(studyCard(study,inspect,edit));
  }
  $('studies').replaceChildren(...studies.map(study=>studyCard(study,inspect,edit)));
  $('extra-studies').open=false;
  $('extra-studies').hidden=false;
  filter.onchange=()=>{
    for (const [style,row] of byStyle) row.hidden=!!filter.value && filter.value!==style;
    $('extra-studies').hidden=!!filter.value;
  };
}

export function emptyLibrary() {
  $('architecture').replaceChildren();
  $('studies').replaceChildren();
  $('style-filter').onchange=null;
}

