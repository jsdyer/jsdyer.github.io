// Owner-only, read-only snapshots. All filters and page details stay in memory.
import {ownerFetch} from './session.mjs';

const source='https://api.github.com/repos/jsdyer/coolcode-admin/contents/reports/url-inspection.json.gz?ref=main';
const number=n=>n.toLocaleString('en-CA');
const time=t=>t ? t.slice(0,16).replace('T',' ')+' UTC' : '—';
const day=s=>typeof s==='string' && /^\d{4}-\d\d-\d\d$/.test(s) && Number.isFinite(Date.parse(s));
const stamp=s=>typeof s==='string' && s.endsWith('Z') && s.includes('T') && Number.isFinite(Date.parse(s));
const quantity=n=>Number.isSafeInteger(n) && n>=0;
const verdict=v=>['PASS','NEUTRAL','FAIL'].includes(v);
const path=s=>typeof s==='string' && /^\/(?!\/)/.test(s) && !/[\\?#\s]/.test(s);
const states={all:'Active pages',indexed:'Indexed',excluded:'Not indexed',pending:'Awaiting a verdict'};
const eventModes=['changes','gained','dropped'];
const batchSize=12;
const newer=(current,at)=>at&&(!current||Date.parse(at)>Date.parse(current))?at:current;

function check(ok){
  if(!ok)throw Error('Invalid inspection archive.');
}
function state(row){
  if(!row[1])return 'retired';
  return !row[2]?'pending':row[3]==='PASS'?'indexed':'excluded';
}
export function readInspections(data){
  check(data?.schema===1 && data.property==='sc-domain:coolcode.ca' && stamp(data.generated_at) &&
    (data.inventory_at===null || stamp(data.inventory_at)));
  const {quota,pages,changes,days}=data;
  check(day(quota?.date) && [quota.limit,quota.reserve,quota.used].every(quantity) &&
    quota.limit>quota.reserve && [pages,changes,days].every(Array.isArray));
  const counts={all:0,indexed:0,excluded:0,pending:0};
  let latestVerdict=null,latestAttempt=null;
  const seen=new Set();
  for(const row of pages){
    check(Array.isArray(row) && row.length===12 && path(row[0]) && !seen.has(row[0]) && typeof row[1]==='boolean');
    seen.add(row[0]);
    check(row.slice(2).every(v=>v===null || typeof v==='string') &&
      (row[2]===null ? row[3]===null : stamp(row[2]) && verdict(row[3])) &&
      (row[10]===null || stamp(row[10])));
    // Inventory-only runs rewrite the archive. A failed retry advances
    // the attempt time but leaves the last conclusive verdict unchanged.
    latestVerdict=newer(latestVerdict,row[2]);
    latestAttempt=newer(latestAttempt,row[10]);
    if(row[1]){
      counts.all++;
      counts[state(row)]++;
    }
  }
  let previous='';
  for(const row of days){
    check(Array.isArray(row) && row.length===8 && day(row[0]) && row[0]>previous && row.slice(1).every(quantity));
    check(row[2]<=row[3] && row[3]<=row[4]);
    previous=row[0];
  }
  for(const row of changes){
    check(Array.isArray(row) && row.length===6 && path(row[0]) && stamp(row[1]) && stamp(row[2]) &&
      verdict(row[3]) && verdict(row[4]) && (row[3]==='PASS')!==(row[4]==='PASS') &&
      (row[5]===null || typeof row[5]==='string'));
  }
  // Put recent results first. The queue may contain many more URLs than have been inspected.
  pages.sort((a,b)=>(b[10]||'').localeCompare(a[10]||'') || (a[0]<b[0]?-1:a[0]===b[0]?0:1));
  return {...data,counts,latestVerdict,latestAttempt};
}

export function inspectionFreshness(report,now=Date.now()){
  const {latestVerdict,latestAttempt,inventory_at}=report;
  const stale=at=>!at||now-Date.parse(at)>48*3600000;
  const labels=[latestVerdict?'Latest verdict '+time(latestVerdict):'No saved inspection verdict yet'];
  if(latestAttempt&&(!latestVerdict||Date.parse(latestAttempt)>Date.parse(latestVerdict)))
    labels.push('Last attempt '+time(latestAttempt));
  const warnings=[];
  if(latestVerdict&&stale(latestVerdict))warnings.push('No new verdict in over 48 hours. Check the inspection run.');
  if(stale(inventory_at))warnings.push('Check the inventory refresh.');
  return {text:labels.join(' · '),warnings};
}

export function showInspectionFreshness(target,report,details=false){
  const {text,warnings}=inspectionFreshness(report);
  target.textContent=text+(details?' · Inventory '+time(report.inventory_at)+' · Archive updated '+time(report.generated_at):'')+'.';
  for(const warning of warnings)target.append(el('strong',' '+warning,'sc-warning'));
}

export async function loadInspections(session,fetcher=fetch){
  const response=await ownerFetch(session,'/admin/saved/url-inspection',source,{
    method:'GET',cache:'no-store',credentials:'omit',redirect:'error',referrerPolicy:'no-referrer',
    headers:{Accept:'application/vnd.github.raw+json',Authorization:'Bearer '+session.token},
    signal:AbortSignal.any([session.signal,AbortSignal.timeout(45000)]),
  },fetcher);
  if(!response.ok)throw Object.assign(Error('Inspection archive unavailable.'),{status:response.status});
  // A proxy may decode gzip in transit. Check the bytes before decompressing.
  const bytes=new Uint8Array(await response.arrayBuffer());
  const body=bytes[0]===31 && bytes[1]===139
    ? new Blob([bytes]).stream().pipeThrough(new DecompressionStream('gzip')) : bytes;
  const data=await new Response(body).json();
  session.signal.throwIfAborted();
  return readInspections(data);
}

export function matches(report,mode,search){
  const term=search.trim().toLowerCase();
  const full=/^https?:\/\/coolcode\.ca(?=[/?#]|$)/.test(term);
  const needle=full ? term.replace(/^https?:\/\/coolcode\.ca/,'').split(/[?#]/)[0] || '/' : term;
  const slug=needle.replace(/\s+/g,'');
  const events=eventModes.includes(mode);
  const source=events ? report.changes : report.pages;
  return source.filter(row=>{
    if(events){
      if(mode==='gained' && row[4]!=='PASS' || mode==='dropped' && row[4]==='PASS')return false;
    }else if(mode==='all' ? !row[1] : mode==='error' ? !row[11] : state(row)!==mode)return false;
    if(full || needle==='/')return row[0].toLowerCase()===needle;
    return !needle || row[0].toLowerCase().includes(slug) ||
      (row[events?5:4]||'').toLowerCase().includes(needle);
  });
}

function el(tag,text,cls){
  const node=document.createElement(tag);
  if(text!=null)node.textContent=text;
  if(cls)node.className=cls;
  return node;
}
function action(label,onClick,cls){
  const button=el('button',label,cls);
  button.type='button';
  button.onclick=onClick;
  return button;
}
function transition(row){
  const [url,from,to,,verdict,reason]=row;
  const gained=verdict==='PASS';
  const item=el('div',null,'ui-event');
  item.append(el('strong',gained?'Became indexed':'Dropped out',gained?'sc-positive':'sc-negative'),
    el('b',url),el('span',time(from)+' → '+time(to),'sc-help'),el('span',reason));
  return item;
}
function pageDetails(row,changes){
  const [url,active,checked,verdict,reason,crawled,fetch,robots,indexing,canonical,attempt,error]=row;
  const item=el('details'),summary=el('summary'),details=el('dl');
  const label=checked ? verdict==='PASS'?'Indexed':'Not indexed':'Awaiting a verdict';
  summary.append(el('span',url),el('strong',label,checked?(verdict==='PASS'?'sc-positive':'sc-negative'):'sc-help'),
    el('span',[checked && time(checked),reason,!active && 'Outside current inventory',error && 'Last attempt failed'].filter(Boolean).join(' · '),'sc-help'));
  const history=changes.filter(c=>c[0]===url);
  const fields=[['Last verdict',checked?verdict+' · '+time(checked):'None yet'],['Last attempt',time(attempt)]];
  if(error)fields.push(['Check issue',error]);
  if(checked)fields.push(['Coverage',reason],['Google last crawl',time(crawled)],['Fetch',fetch],
    ['Robots',robots],['Indexing',indexing],['Google canonical',canonical==='self'?'This URL':canonical==='other'?'Another URL':null]);
  for(const [name,val] of fields)details.append(el('dt',name),el('dd',val||'—'));
  const link=el('a','Open on CoolCode ↗');
  link.href='https://coolcode.ca'+url;
  link.target='_blank';
  link.rel='noopener noreferrer';
  const destination=el('dd');
  destination.append(link);
  details.append(el('dt','Page'),destination);
  item.append(summary,details);
  if(history.length){
    item.append(el('h4','Recent changes between checks'),...history.map(transition));
  }
  return item;
}
function dailyHistory(parent,days){
  const table=el('table'),head=table.createTHead().insertRow(),body=table.createTBody();
  table.setAttribute('aria-label','Daily inspection results and active page totals');
  for(const label of ['Date PT','Checked','Gained','Dropped','Errors','Indexed','Known','Active']){
    const th=el('th',label);
    th.scope='col';
    head.append(th);
  }
  for(const [date,n,indexed,known,total,gains,losses,errors] of days.slice().reverse()){
    const tr=body.insertRow();
    tr.append(el('th',date));
    for(const val of [n,gains,losses,errors,indexed,known,total])tr.append(el('td',number(val)));
  }
  parent.replaceChildren(table);
}

export function initializeInspection(session){
  const $=id=>document.getElementById('ui-'+id);
  const panel=document.getElementById('url-inspection'),parent=document.getElementById('sc-panel');
  const find=$('find'),filter=$('filter'),status=$('status'),refresh=$('refresh');
  const prev=$('prev'),next=$('next');
  let report,checked=0,offset=0,items=[];
  function render(){
    const events=eventModes.includes(filter.value);
    const end=Math.min(items.length,offset+batchSize);
    prev.disabled=!offset;
    next.disabled=end===items.length;
    $('matches').textContent=items.length
      ? number(offset+1)+'–'+number(end)+' of '+number(items.length)+(events?' changes':' pages')
      : events?'No changes match. A URL needs two conclusive checks to show a change.':'No pages match.';
    $('rows').replaceChildren(...items.slice(offset,end).map(r=>events?transition(r):pageDetails(r,report.changes)));
  }
  function apply(){
    if(!report)return;
    offset=0;
    items=matches(report,filter.value,find.value);
    for(const b of $('counts').children)b.setAttribute('aria-pressed',String(b.dataset.mode===filter.value));
    $('hint').textContent=eventModes.includes(filter.value)
      ? 'Each change happened between two checks. The archive keeps the full history. This view shows up to 5,000 recent changes.'
      : 'Open a path for crawl details and recent changes. The first result sets a baseline. A full URL finds an exact page.';
    if(filter.value==='all' && find.value.trim() && items.length){
      const indexed=items.filter(r=>state(r)==='indexed').length;
      const excluded=items.filter(r=>state(r)==='excluded').length;
      $('hint').textContent='Matching pages · '+number(indexed)+' indexed · '+number(excluded)+
        ' not indexed · '+number(items.length-indexed-excluded)+' awaiting a verdict';
    }
    render();
  }
  function select(mode){
    filter.value=mode;
    apply();
    find.focus();
  }
  find.oninput=filter.onchange=apply;
  prev.onclick=()=>{offset-=batchSize;render();};
  next.onclick=()=>{offset+=batchSize;render();};
  function show(){
    const {counts,quota,days}=report;
    const daily=quota.limit-quota.reserve,cycle=Math.ceil(counts.all/daily);
    $('counts').replaceChildren(...Object.entries(states).map(([key,title])=>{
      const b=action(null,()=>select(key));
      b.dataset.mode=key;
      b.append(el('span',title),el('b',number(counts[key])));
      return b;
    }));
    showInspectionFreshness(status,report,true);
    $('progress').textContent=quota.date+' PT · '+number(quota.used)+' of '+number(quota.limit)+' requests allocated. Up to '+
      number(daily)+' automatic checks per day, '+number(quota.reserve)+' reserved. '+(cycle?'One rotation takes about '+number(cycle)+(cycle===1?' day.':' days.'):'');
    const latest=days.at(-1);
    if(latest){
      $('events').replaceChildren(el('b',latest[0]+' PT'),el('span',number(latest[1])+' checked'),
        el('span',number(latest[5])+' gained','sc-positive'),el('span',number(latest[6])+' dropped','sc-negative'),
        el('span',number(latest[7])+' errors'),action('See all changes',()=>{find.value='';select('changes');},'sc-link'));
    }else $('events').textContent='Waiting for the first inspections.';
    dailyHistory($('history'),days);
    apply();
    $('body').hidden=false;
  }
  async function load(){
    if(refresh.disabled || session.signal.aborted)return;
    refresh.disabled=true;
    checked=Date.now();
    status.textContent='Reading the private inspection archive…';
    try{
      const result=await loadInspections(session);
      if(session.signal.aborted)return;
      report=result;
      show();
    }catch(error){
      if(session.signal.aborted)return;
      if(error.status===401)return session.lock();
      status.textContent=(report?'Showing the last loaded results. ':'')+
        'Could not read the inspection archive. Check the private collection run and Contents read access.';
    }finally{refresh.disabled=false;}
  }
  refresh.onclick=load;
  function refreshWhenVisible(){
    if(parent.open && panel.open && !document.hidden && (!report || Date.now()-checked>=6*3600000))load();
  }
  panel.addEventListener('toggle',refreshWhenVisible,{signal:session.signal});
  session.signal.addEventListener('abort',()=>{
    report=null;
    items=[];
    panel.replaceChildren();
  },{once:true});
  return refreshWhenVisible;
}
