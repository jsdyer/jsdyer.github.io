import {httpCapture,dnsCapture,mailCapture} from './capture.mjs?v=examples1';
import {examples} from './examples.mjs';
const $ = id=>document.getElementById(id);
const modes = {
  http:{name:'HTTP',accept:'.har,.json',tip:'Export a HAR from your browser’s Network panel, or inspect the live HTTP response for this page.',live:'Inspect this page’s HTTP response'},
  dns:{name:'DNS',accept:'.json',tip:'Open a DNS Lens report or a DNS-over-HTTPS JSON reply, or retrieve the current A record for coolcode.ca from Google Public DNS.',live:'Read the live coolcode.ca DNS reply'},
  smtp:{name:'Email',accept:'.eml,.txt',tip:'Open an .eml or paste the original headers. Read the Received fields in delivery order, starting with the oldest recorded hop. Each line reflects what its recording server claimed.'}
};
let mode, generation=0, entries=[], visible=[], position=0;
let active='', downloadURL='';
function resetLesson(){
  active='';
  $('lesson').hidden=true;
  $('sample').value='';
  $('sample-box').open=false;
  if(downloadURL) URL.revokeObjectURL(downloadURL);
  downloadURL='';
  for(const b of $('choices').children)b.setAttribute('aria-pressed','false');
}
function parse(text){
  return mode==='smtp'?mailCapture(text):mode==='http'?httpCapture(JSON.parse(text)):dnsCapture(JSON.parse(text));
}
function loadExample(key,keepEditor=false){
  generation++;
  const expanded=keepEditor && $('sample-box').open;
  resetLesson();
  active=key;
  const example=examples[key];
  $('lesson').hidden=false;
  $('task').textContent=example.task;
  $('sample').value=example.raw;
  $('sample-box').open=expanded;
  $('example-link').href='#'+key;
  $('download').download=example.file;
  $('download').textContent='Download '+example.file;
  downloadURL=URL.createObjectURL(new Blob([example.raw],{type:'application/octet-stream'}));
  $('download').href=downloadURL;
  for(const b of $('choices').children)b.setAttribute('aria-pressed',String(b.dataset.example===key));
  $('sort').value='original';
  display(parse(example.raw).map((row,i)=>({...row,note:example.notes[i]})),'Fictional example · '+example.title);
}
function choose() {
  const key=location.hash.slice(1).split('/')[0];
  mode=Object.hasOwn(modes,key)?key:'http';
  generation++;
  for(const button of document.querySelectorAll('[data-protocol]')) button.setAttribute('aria-pressed',String(button.dataset.protocol===mode));
  $('instructions').textContent=modes[mode].tip;
  $('file').accept=modes[mode].accept; $('file').value=''; $('paste').value=''; $('filter').value=''; $('sort').value='original';
  $('notice').textContent=''; $('report').hidden=true; $('live').hidden=!modes[mode].live; $('live').textContent=modes[mode].live||'';
  $('sort-box').hidden=mode!=='http'; $('paste-box').open=mode==='smtp'; entries=[];
  $('choices').replaceChildren();
  const keys=Object.keys(examples).filter(k=>k.startsWith(mode+'/'));
  for(const id of keys){
    const b=document.createElement('button');
    b.type='button';b.textContent=examples[id].title;b.dataset.example=id;
    b.onclick=()=>{
      if(location.hash!=='#'+id)history.pushState(null,'','#'+id);
      loadExample(id);
    };
    $('choices').append(b);
  }
  loadExample(keys.includes(location.hash.slice(1))?location.hash.slice(1):keys[0]);
}
function show(i) {
  position=i; const row=visible[i]; $('viewer').hidden=!row;
  if(!row) return;
  $('jump').value=String(i); $('previous').disabled=i===0; $('forward').disabled=i===visible.length-1;
  $('direction').textContent=row.title; $('message').textContent=row.body;
  $('field').textContent=row.field; $('meaning').textContent=row.detail; $('stamp').textContent=[row.stamp,row.utc,row.interval].filter(Boolean).join(' · ');
  $('interpretation').hidden=!row.note;
  $('explanation').textContent=row.note||'';
  $('kind').textContent=modes[mode].name+(row.note?' · Example':'');
  const timing=$('timing');
  timing.replaceChildren();
  if(mode==='http' && row.ms>=0){
    const longest=Math.max(...visible.map(r=>r.ms));
    const bar=document.createElement('meter');
    bar.min=0;bar.max=longest||1;bar.value=row.ms;
    bar.setAttribute('aria-label','Duration compared with the slowest visible request in milliseconds');
    timing.append(bar,document.createTextNode('Longest visible request · '+Math.round(longest)+' ms'));
  }
}
function filter() {
  const term=$('filter').value.trim().toLowerCase();
  visible=entries.filter(row=>[row.title,row.group,row.host,row.body].join(' ').toLowerCase().includes(term));
  if(mode==='http' && $('sort').value==='slow') visible.sort((a,b)=>b.ms-a.ms);
  $('jump').replaceChildren(...visible.map((r,i)=>new Option((i+1)+' · '+r.title,i)));
  $('count').textContent=visible.length+' of '+entries.length+' entries'; show(0);
}
function ownCapture(){
  resetLesson();
  if(location.hash!=='#'+mode)history.replaceState(null,'','#'+mode);
  $('report').hidden=true;
  entries=[];visible=[];
}
function reveal(){
  $('report').focus({preventScroll:true});
  $('notice').scrollIntoView({block:'start'});
}
function display(rows,label) {
  entries=rows; $('filter').value=''; $('report').hidden=false; $('notice').textContent=label; filter();
}
async function read(getText,label) {
  ownCapture();
  const ticket=++generation;
  try {
    const text=await getText(); if(ticket!==generation) return;
    if(new Blob([text]).size>8*1024*1024) throw Error('Choose a capture of 8 MiB or less.');
    display(parse(text),label);reveal();
  } catch(e) {if(ticket===generation){$('notice').textContent=e instanceof SyntaxError?'The capture is not valid JSON.':e.message;$('report').hidden=true;$('notice').scrollIntoView({block:'nearest'});}}
}
$('file').addEventListener('change',()=>{
  const f=$('file').files[0];
  if(f) read(()=>{if(f.size>8*1024*1024) throw Error('Choose a capture of 8 MiB or less.');return f.text();},f.name);
});
$('read').onclick=()=>read(()=>$('paste').value,'Pasted capture');
$('live').onclick=async()=>{
  ownCapture();
  const ticket=++generation; $('notice').textContent='Requesting the live response…'; $('report').hidden=true;
  try{
    let rows, label;
    if(mode==='http'){
      const start=performance.now(), stamp=new Date().toISOString();
      const response=await fetch(location.pathname,{method:'HEAD',cache:'no-store',credentials:'omit',signal:AbortSignal.timeout(15000)});
      rows=httpCapture({log:{entries:[{request:{method:'HEAD',url:response.url},response:{status:response.status,headers:Array.from(response.headers,([name,value])=>({name,value}))},startedDateTime:stamp,time:performance.now()-start}]}});
      label='Live HTTP headers received by this browser';
    } else {
      const response=await fetch('https://dns.google/resolve?name=coolcode.ca&type=A',{credentials:'omit',signal:AbortSignal.timeout(15000)});
      if(!response.ok) throw Error('Google Public DNS returned HTTP '+response.status+'.');
      rows=dnsCapture(await response.json()); label='Google Public DNS · '+new Date().toISOString();
    }
    if(ticket===generation){display(rows,label);reveal();}
  }catch(e){if(ticket===generation){$('notice').textContent='Live request failed. '+e.message+' You can still open a local capture.';$('notice').scrollIntoView({block:'nearest'});}}
};
for (const button of document.querySelectorAll('[data-protocol]')) {
  button.onclick=()=>{
    if (mode===button.dataset.protocol) return;
    history.pushState(null,'','#'+button.dataset.protocol);
    choose();
  };
}
$('own-link').onclick=event=>{
  event.preventDefault();
  $('own').focus();
};
$('restore').onclick=()=>loadExample(active,true);
$('try-edit').onclick=()=>{
  if(!active)return;
  generation++;
  try {
    const raw=$('sample').value;
    if(new Blob([raw]).size>8*1024*1024)throw Error('Choose a capture of 8 MiB or less.');
    if(raw.replace(/\r\n/g,'\n')===examples[active].raw.replace(/\r\n/g,'\n'))loadExample(active,true);
    else display(parse(raw),'Edited example · The original explanation may no longer apply.');
    reveal();
  }catch(e){
    $('notice').textContent=e instanceof SyntaxError?'The edited capture is not valid JSON. Check the punctuation or restore the example.':e.message;
    $('report').hidden=true;
    $('notice').scrollIntoView({block:'nearest'});
  }
};
$('filter').oninput=filter; $('sort').onchange=filter; $('jump').onchange=()=>show(Number($('jump').value));
$('previous').onclick=()=>show(position-1); $('forward').onclick=()=>show(position+1); window.addEventListener('hashchange',()=>{
  if(location.hash==='#cabinet'){$('cabinet').focus();return;}
  if(location.hash==='#own'){$('own').focus();return;}
  choose();
});choose();
