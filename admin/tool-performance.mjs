import {getMetrics} from './stats.mjs';
import {number,recent} from './edge-model.mjs';
import {catalogueLink} from './tool-link.mjs';
import {browserNotice,datesFor,performanceModel,rankPerformance,timeHelp} from './field-model.mjs';
import {readBrowser} from './browser-source.mjs';

function node(tag,text,cls) {
  const el=document.createElement(tag);
  if(text!==undefined)el.textContent=text;
  if(cls)el.className=cls;
  return el;
}
const count=n=>n==null?'—':number(n);
const metric=(name,text)=>{
  const box=node('div');
  box.append(node('strong',text),node('span',name));
  return box;
};
function table(headings,label) {
  const t=node('table',undefined,'field-table');
  t.setAttribute('aria-label',label);
  const head=t.createTHead().insertRow(),body=t.createTBody();
  for(const text of headings) {
    const cell=node('th',text);
    cell.scope='col';
    head.append(cell);
  }
  function row(name,values) {
    const r=body.insertRow(),title=node('th');
    title.scope='row';
    title.append(name);
    r.append(title);
    values.forEach((value,i)=>{
      const td=r.insertCell();
      td.dataset.column=headings[i+1];
      td.append(value);
    });
    return r;
  }
  return {t,row};
}
function timing(row,key) {
  if(row[key]==null)return '—';
  const result=node('span',number(row[key])+' ms');
  result.append(node('small',row[key+'Day']));
  return result;
}
function details(row) {
  const name=node('div');
  name.append(catalogueLink(row.item,row.title));
  if(!row.loads)return name;
  const fold=node('details');
  fold.append(node('summary','Sources and timings'));
  const list=node('ul');
  for(const {label,value} of row.sources)list.append(node('li',label+' · '+number(value)));
  if(list.children.length)fold.append(list);
  if(row.timings.length) {
    fold.append(node('p','Daily 75th percentiles · Small samples can vary widely.'));
    const days=node('ul');
    for(const t of row.timings)days.append(node('li',t.day+' · '+number(t.samples)+
      (t.samples===1?' timing':' timings')+' · Main content '+(t.lcpMs==null?'—':count(t.lcpMs)+' ms')+
      ' · Response '+(t.inpMs==null?'—':count(t.inpMs)+' ms')));
    fold.append(days);
  } else fold.append(node('p','No timing reports for this tool.'));
  name.append(fold);
  return name;
}

export function initializePerformance(catalog,session) {
  const $=id=>document.getElementById('perf-'+id);
  const order=$('order'),period=$('period'),find=$('find'),source=$('source'),more=$('more');
  let model,serial=0,limit=12;
  function draw() {
    const rows=rankPerformance(model,order.value,source.value,find.value);
    const n=rows.length;
    const help=source.value?'Source limits the tool list and the first count only. Opens and timings still cover all sources. ':
      'A dash means no reading or too few reports. ';
    $('reading').textContent='Showing '+number(Math.min(limit,n))+' of '+number(n)+(n===1?' tool. ':' tools. ')+help+timeHelp;
    more.hidden=n<=limit;
    const list=$('list');
    list.replaceChildren();
    if(!n) {
      list.append(node('p',order.value.endsWith('Ms')?'No qualifying daily readings. Choose browser loads and expand a tool to see timing sample sizes.':
        'No tools matched. Try all sources or a different name.'));
      return;
    }
    const {t,row}=table(['Tool',source.value?source.value+' loads':'Browser loads','Outside referrals','Filtered opens',
      'First interactions','Main content','Response'], 'Tool performance and reported sources');
    for(const item of rows.slice(0,limit)) {
      row(details(item),[item.loads?count(item.selected):'—',item.loads?count(item.external):'—',count(item.opens),
        count(item.interactions),timing(item,'lcpMs'),timing(item,'inpMs')]);
    }
    list.append(t);
  }

  async function load() {
    const request=++serial,range=recent(Number(period.value));
    $('results').hidden=true;
    $('refresh').disabled=true;
    $('status').textContent='Reading the saved browser sample and the filtered counter…';
    try {
      const [browser,counter]=await Promise.allSettled([
        readBrowser(range.start,range.end,session),getMetrics(session,datesFor(range),'opens')]);
      if(session.signal.aborted || request!==serial)return;
      if([browser,counter].some(r=>[401,403].includes(r.reason?.status)))return session.lock();
      model=performanceModel(browser.value??[],range,catalog,counter.value);
      const message=browser.status==='fulfilled'?browserNotice(model):
        browser.reason?.message||'The Cloudflare browser sample could not be loaded.';
      const dates=range.start+(range.end===range.start?'':' to '+range.end)+' UTC';
      $('status').textContent=message+' '+(model.available?'Filtered counter · '+dates+' through the latest reading.':
        'No matching counter report for '+dates+'.');
      if(!model.covered&&!model.available)return;
      $('numbers').replaceChildren(...[['Browser loads',model.total],['Outside referrals',model.external],['Timing reports',model.samples]]
        .map(([name,value])=>metric(name,model.covered?count(value):'—')));
      const old=source.value,previous=order.value;
      source.replaceChildren(new Option('All sources',''),...model.sources.map(s=>new Option(s.label+' · '+count(s.value),s.label)));
      if(model.sources.some(s=>s.label===old))source.value=old;
      const choices=[['selected','Browser loads from source'],['external','Outside referrals'],
        ...(model.available?[['opens','Filtered opens']]:[]),...(model.hasUse?[['interactions','First interactions']]:[]),
        ['lcpMs','Slowest main content'],['inpMs','Slowest response']];
      order.replaceChildren(...choices.map(([value,text])=>new Option(text,value)));
      if(choices.some(([id])=>id===previous))order.value=previous;
      else if(!model.covered&&model.available)order.value='opens';
      limit=12;
      draw();
      $('results').hidden=false;
    } catch(error) {
      if(!session.signal.aborted&&request===serial)$('status').textContent=error.message||'Could not compare the two reports.';
    } finally {
      if(!session.signal.aborted&&request===serial)$('refresh').disabled=false;
    }
  }
  period.onchange=$('refresh').onclick=load;
  order.onchange=find.oninput=()=>{limit=12;draw();};
  source.onchange=()=>{order.value='selected';limit=12;draw();};
  more.onclick=()=>{limit+=24;draw();};
  $('panel').addEventListener('toggle',()=>{if($('panel').open&&!serial)load();},{signal:session.signal});
}

const date=d=>typeof d==='string'&&/^\d{4}-\d\d-\d\d$/.test(d)&&Number.isFinite(Date.parse(d));
const text=s=>typeof s==='string'&&s.length>0&&s.length<=410;
export function directoryRows(data) {
  if(!date(data?.asOf)||!Number.isSafeInteger(data.total)||!Array.isArray(data.entries)||data.entries.length!==data.total||!Array.isArray(data.removed)||
    data.entries.some(r=>!text(r?.name)||!text(r.operator)||!text(r.category)||!date(r.first)||!date(r.changed))||
    data.removed.some(r=>!text(r?.name)||!date(r.date))) throw Error('Invalid directory');
  const baseline=data.since||data.entries.reduce((first,r)=>r.first<first?r.first:first,data.asOf);
  const result=data.entries.map(r=>({...r,date:r.changed,
    type:r.changed>r.first?'Changed':r.first>baseline?'Added':'Initial'}));
  for(const row of data.removed)result.push({name:row.name,type:'Removed',date:row.date});
  return result.sort((a,b)=>b.date.localeCompare(a.date)||a.name.localeCompare(b.name,'en-CA'));
}
export function initializeRadar(session) {
  const $=id=>document.getElementById('radar-'+id);
  const kind=$('kind'),find=$('find'),more=$('more');
  let opened=false,entries,stamp,limit;
  function draw() {
    const needle=find.value.trim().toLowerCase();
    const rows=entries.filter(r=>(!kind.value||r.type===kind.value) &&
      (!needle||[r.name,r.operator,r.category?.replaceAll('_',' ')].some(s=>s?.toLowerCase().includes(needle))));
    $('status').textContent=stamp+' · Showing '+number(Math.min(rows.length,limit))+' of '+number(rows.length)+' matches.';
    more.hidden=rows.length<=limit;
    const {t,row}=table(['Reported name','Operator','Purpose','Directory history'],'Cloudflare Radar directory');
    for(const item of rows.slice(0,limit)) {
      const status=node('span',item.type+' · '+item.date);
      if(Number.isSafeInteger(item.patternCount))status.append(node('small',item.patternCount+' user-agent '+(item.patternCount===1?'pattern':'patterns')));
      if(item.type==='Changed')status.append(node('small','First listed here · '+item.first));
      row(item.name,[item.operator||'—',item.category?.replaceAll('_',' ').toLowerCase()||'—',status]);
    }
    $('list').replaceChildren(rows.length?t:node('p','No matching directory entries. Try a different name or clear the filter.'));
  }
  async function read() {
    opened=true;
    $('status').textContent='Reading the public directory…';
    $('list').replaceChildren();
    $('refresh').disabled=kind.disabled=find.disabled=more.hidden=true;
    try {
      const response=await fetch('/radarscope/data/directory.json',{credentials:'omit',cache:'no-store',
        referrerPolicy:'no-referrer',redirect:'error',signal:AbortSignal.any([session.signal,AbortSignal.timeout(12000)])});
      if(!response.ok)throw Error('Unavailable');
      const data=await response.json();
      if(session.signal.aborted)return;
      entries=directoryRows(data);
      const before=kind.value;
      const options=['Added','Changed','Removed','Initial'];
      kind.replaceChildren(new Option('All entries',''),...options.map(type=>new Option(type+' · '+
        number(entries.filter(r=>r.type===type).length),type)));
      kind.value=before;
      stamp=data.asOf+' UTC · '+number(data.total)+' active names';
      kind.disabled=find.disabled=false;
      limit=12;
      draw();
    } catch {
      if(!session.signal.aborted)$('status').textContent='The public Radar directory is unavailable. HTTP history remains separate.';
    } finally {if(!session.signal.aborted)$('refresh').disabled=false;}
  }
  kind.onchange=find.oninput=()=>{limit=12;draw();};
  more.onclick=()=>{limit+=30;draw();};
  $('refresh').onclick=read;
  $('panel').addEventListener('toggle',()=>{if($('panel').open&&!opened)read();},{signal:session.signal});
}
