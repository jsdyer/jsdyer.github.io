const $ = id => document.getElementById(id);
const query = $('query'), list = $('records'), copy = $('copy'), url = $('record-url');
const normalize = s => s.normalize('NFKD').replace(/\p{M}/gu, '').toLowerCase();
let rows, selected;

function show(record) {
  selected=record;
  for(const button of list.querySelectorAll('button')) {
    button.setAttribute('aria-pressed',String(button.dataset.id===record?.id));
  }
  $('copied').textContent='';
  copy.disabled=!record;
  url.hidden=$('destination').hidden=!record;
  const code=$('json');
  code.replaceChildren();
  if(!record){
    code.textContent='Try another keyword or clear the search.';
    return;
  }
  url.textContent='/api/v1/tools/'+record.id+'.json';
  url.href=url.textContent;
  $('destination').href=record.url;
  $('destination').textContent=record.access==='browser' ? 'Open tool ↗' : 'Installation guide ↗';
  // Render as text, including any quotes, markup and escapes in the catalogue.
  const data=JSON.stringify(record,null,2);
  let start=0;
  for(const match of data.matchAll(/"(?:[^"\\]|\\.)*"/g)){
    const span=document.createElement('span');
    span.textContent=match[0];
    span.className=data[match.index+match[0].length]===':' ? 'key':'value';
    code.append(data.slice(start,match.index),span);
    start=match.index+match[0].length;
  }
  code.append(data.slice(start));
  code.parentElement.scrollTop=0;
}

function find(){
  const words=normalize(query.value).split(/\s+/).filter(Boolean);
  const matches=rows.filter(({search})=>words.every(word=>search.includes(word)));
  matches.sort((a,b)=>Number(b.record.id===words[0])-Number(a.record.id===words[0]) ||
    Number(b.title.includes(words.join(' ')))-Number(a.title.includes(words.join(' '))) ||
    a.title.localeCompare(b.title,'en-CA'));
  $('matches').textContent=matches.length===1?'1 tool':matches.length+' tools';
  const fragment=document.createDocumentFragment();
  for(const {record} of matches){
    const li=document.createElement('li'), button=document.createElement('button');
    button.type='button';
    button.textContent=record.title;
    button.dataset.id=record.id;
    button.addEventListener('click',()=>show(record));
    li.append(button);
    fragment.append(li);
  }
  list.replaceChildren(fragment);
  list.scrollTop=0;
  show(matches[0]?.record);
}

copy.addEventListener('click',async()=>{
  const href=url.href;
  try{
    await navigator.clipboard.writeText(href);
    if (url.href===href) $('copied').textContent='Copied';
  }catch{
    if (url.href===href) $('copied').textContent='Copy the link above.';
  }
});

async function start(){
  const response=await fetch('./v1/tools.json',{credentials:'omit',referrerPolicy:'no-referrer',redirect:'error'});
  if(!response.ok) throw Error();
  const index=await response.json();
  if(index.schema!=='coolcode.catalogue.v1'||!index.count||index.count!==index.tools.length) throw Error();
  rows=index.tools.map(record=>{
    if(!/^[a-z0-9]+(?:-[a-z0-9]+)*$/.test(record.id) ||
       !/^https:\/\/github\.com\/jsdyer\/[a-zA-Z0-9_./-]+(?:#readme)?$/.test(record.source) ||
       !(record.url==='https://coolcode.ca/'+record.id+'/' ||
         record.url.startsWith('https://github.com/jsdyer/'))) throw Error();
    return {record,title:normalize(record.title),search:normalize(
      [record.title,record.id,record.description,...record.tags].join(' '))};
  });
  $('coverage').textContent=index.count+' tools · '+index.categories.length+' categories';
  query.value='ATIP';
  query.addEventListener('input',find);
  for (const button of document.querySelectorAll('.samples button')) {
    button.addEventListener('click',()=>{
      query.value=button.textContent;
      find();
    });
  }
  find();
  query.disabled=false;
  document.querySelector('.samples').hidden=false;
  return index;
}
const ready=start().then(async index=>{
  try {
    const {enable}=await import('./webmcp.mjs');
    await enable(index);
  }catch{
    $('wm-mode').textContent='Demo unavailable. Use the record explorer above.';
  }
},()=>{
  $('wm-mode').textContent='Catalogue unavailable';
  $('matches').textContent='The preview could not load. Try the links below.';
  $('json').textContent='Catalogue unavailable.';
});
try { document.modelContext?.waitForToolsUntil?.(ready); } catch { /* Optional browser signal. */ }
