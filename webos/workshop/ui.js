export const $ = id => document.getElementById(id);
export const all = selector => [...document.querySelectorAll(selector)];
export function element(tag, cls='', text='') {
  const node=document.createElement(tag);
  node.className=cls;
  node.textContent=text;
  return node;
}

// One family of line icons, drawn on the same 24-unit grid as the mark.
const icons={
  layers:'M2 7 12 2 22 7 12 12Z M2 12 12 17 22 12 M2 17 12 22 22 17',
  lock:'M5 10H19V21H5Z M8 10V7a4 4 0 0 1 8 0v3 M12 14v3',
  cube:'M3 7 12 2 21 7V17L12 22 3 17Z M3 7 12 12 21 7 M12 12V22',
  grid:'M3 3H21V21H3Z M9 3V21 M15 3V21 M3 9H21 M3 15H21',
  views:'M2 3H22V21H2Z M2 13H22 M12 13V21',
  sheet:'M4 2H16L20 6V22H4Z M16 2V6H20 M8 10H16V17H8Z M11 10V17',
  plus:'M5 12H19 M12 5V19', minus:'M5 12H19', close:'M6 6 18 18 M18 6 6 18',
  left:'M15 5 8 12 15 19', right:'M9 5 16 12 9 19', arrow:'M4 12H20L14 6 M20 12 14 18',
  back:'M20 12H4L10 6 M4 12 10 18',
  archive:'M3 4H21V9H3Z M5 9V20H19V9 M10 13H14',
  undo:'M9 4 3 10 9 16 M3 10H15a6 6 0 0 1 0 12',
  redo:'M15 4 21 10 15 16 M21 10H9a6 6 0 0 0 0 12',
  pencil:'M4 16 17 3 21 7 8 20 3 21Z M14 6 18 10',
  paint:'M4 16 17 3 21 7 8 20 3 21Z M14 6 18 10 M4 16 8 20',
  erase:'M3 14 15 2 22 9 10 21H9Z M8 9 15 16 M9 21H21',
  wall:'M3 8H21V16H3Z M3 5V19 M21 5V19',
  outline:'M3 4H21V20H3Z M6 7H18V17H6Z',
  slab:'M3 4H21V20H3Z M3 11 10 4 M3 18 17 4 M8 20 21 7 M15 20 21 14',
  door:'M2 21H22 M5 21V3H19V21 M6 4 15 7V21 M12 14H12.2',
  window:'M4 4H20V19H4Z M12 4V19 M4 11H20 M2 21H22',
  terrain:'M2 17 12 22 22 17 M2 13 12 18 22 13 M4 9 12 13 20 9 M6 6 12 3 18 6 12 9Z',
  fill:'M3 9 11 2 20 11 12 19Z M6 4 14 12 M6 13H17 M19 16 17 20a2 2 0 0 0 4 0Z',
  select:'M4 3 20 11 13 13 11 20Z M14 14 21 21',
  expand:'M4 10V4H10 M14 4H20V10 M20 14V20H14 M10 20H4V14',
  reset:'M4 10a8.5 8.5 0 1 1 2 8 M4 4V10H10',
  history:'M3 10a9 9 0 1 1 2 8 M3 4V10H9 M12 7V12L16 14',
  check:'M4 12 10 18 21 5',
  download:'M12 3V16 M6 10 12 16 18 10 M4 16V21H20V16',
  paper:'M4 2H15L20 7V22H4Z M15 2V7H20 M8 12H16 M8 16H13',
  help:'M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0 M9 9a3 3 0 1 1 4 2.83Q12 12 12 14 M12 17H12.1',
};
export function icon(key){
  const svg=document.createElementNS('http://www.w3.org/2000/svg','svg');
  const path=document.createElementNS(svg.namespaceURI,'path');
  svg.setAttribute('viewBox','0 0 24 24');
  svg.setAttribute('aria-hidden','true');
  svg.setAttribute('class','icon');
  for (const [name,value] of Object.entries({d:icons[key],fill:'none',stroke:'currentColor',
    'stroke-width':'1.7','stroke-linecap':'round','stroke-linejoin':'round'})) path.setAttribute(name,value);
  svg.append(path);
  return svg;
}

export function label(node,text,key) {
  node.textContent=text;
  if(key) node.prepend(icon(key));
}

let timer;
export function notice(message) {
  clearTimeout(timer);
  $('notice').textContent=message;
  $('notice').hidden=!message;
  if (message) timer=setTimeout(()=>$('notice').hidden=true, 4500);
}

export function errorText(error) {
  if (error.status===401) return 'Your WebOS session ended. Sign in again to continue.';
  if (error.status===403) return 'Access was refused. Check your session and available storage.';
  if (error.status===404) return 'This project is unavailable. It may have been archived.';
  if (error.status===409) return 'A newer draft exists. Open the latest version or keep yours as a new project.';
  if (error.status>=500 || error.name==='TypeError') return 'PostgreSQL project storage is unavailable. Try again when connected.';
  if (error.name==='AbortError') return 'Your WebOS session ended.';
  return error.message;
}

export function ask(title, details, action) {
  $('confirm-title').textContent=title;
  $('confirm-info').textContent=details;
  $('confirm-yes').textContent=action;
  $('confirm-yes').onclick=()=>$('confirm').close('yes');
  return new Promise(resolve=>{
    $('confirm').returnValue='';
    $('confirm').addEventListener('close',()=>resolve($('confirm').returnValue==='yes'),{once:true});
    $('confirm').showModal();
  });
}
