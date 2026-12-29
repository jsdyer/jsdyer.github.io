// Private, read-only. The selected period is fetched once for all families.
// Indexing progress and the optional tool comparison share one saved snapshot.
import {loadHttp} from './edge-requests.mjs';
import {number,bytes,recent} from './edge-model.mjs';
import {catalogueLink} from './tool-link.mjs';
import {initializeProgress} from './index-progress.mjs';
import {loadInspections,showInspectionFreshness} from './url-inspection.mjs';
import {summarizeCrawls,legacyGoogle,inspectionGroups} from './search-crawl-model.mjs';

const byId=id=>document.getElementById('gc-'+id);
const pad=n=>String(n).padStart(2,'0');
const stamp=s=>s?s.slice(0,16).replace('T',' '):'—';
const span=(from,until)=>stamp(from)+' to '+stamp(until)+' UTC';
const count=n=>n==null?'—':number(n);
const errors=t=>t.missing+t.rateLimited+t.client+t.server;
const pageSize=20;
const destinations={front:'Tool front pages',deep:'Other pages',home:'Main homepage',maps:'Sitemaps',
  robots:'Robots rules',assets:'Page assets',data:'Data files',other:'Other requests'};
const statuses={ok:'2xx success',unchanged:'304 unchanged',redirect:'Other 3xx',missing:'404 missing',
  rateLimited:'429 rate limited',client:'Other 4xx',server:'5xx server error',otherStatus:'Other status'};
const alerts=new Set(['missing','rateLimited','client','server']);

function node(tag,...children) {
  const el=document.createElement(tag);
  el.append(...children);
  return el;
}
function table(label,headers,rows) {
  const body=node('tbody');
  for(const cells of rows)body.append(node('tr',...cells.map(cell=>node('td',cell))));
  const table=node('table',node('thead',node('tr',...headers.map(title=>node('th',title)))),body);
  table.setAttribute('aria-label',label);
  const wrap=node('div',table);
  wrap.className='gc-scroll';
  wrap.tabIndex=0;
  return wrap;
}
function bars(labels,t) {
  return Object.entries(labels).map(([key,label])=>{
    const fill=node('i'),track=node('span',fill);
    track.className='gc-track';
    fill.style.width=(t.requests?100*t[key]/t.requests:0)+'%';
    const row=node('div',node('span',label),track,node('b',count(t[key])));
    row.className='gc-bar'+(alerts.has(key)&&t[key]?' gc-alert':'');
    return row;
  });
}
function drawHours(hours) {
  const peak=Math.max(0,...hours.map(h=>h.requests));
  const buttons=hours.map(h=>{
    const ink=node('i'),box=node('span',ink),label=pad(h.hour),button=node('button',box,label);
    box.className='gc-bin';
    ink.style.height=(h.requests?Math.max(3,100*h.requests/peak):0)+'%';
    button.type='button';
    button.disabled=!h.available;
    button.title=label+':00 UTC · '+(h.available?number(h.requests)+' requests':'no coverage');
    button.setAttribute('aria-label',button.title);
    button.onclick=()=>{
      for(const b of buttons)b.setAttribute('aria-pressed',String(b===button));
      byId('hour').textContent=button.title+' · '+number(h.frontOk)+' front page fetches · '+
        number(h.deepOk)+' other page fetches · '+number(h.maps)+' sitemap requests · '+
        number(errors(h))+' HTTP errors. Striped hours have no confirmed coverage.';
    };
    return button;
  });
  byId('hours').replaceChildren(...buttons);
  buttons[hours.findIndex(h=>h.available&&h.requests===peak)]?.click();
}
function drawDetail(family,report) {
  const {totals:t,tools,overview,hours,measuredMs,first,until,sampled}=report;
  const reached=tools.filter(x=>x.frontOk);
  byId('detail').hidden=!measuredMs;
  byId('metrics').replaceChildren();
  if(!measuredMs){
    byId('headline').textContent='No detailed coverage for '+family+' in this period';
    byId('reading').textContent='These dates have no matching collection window. Earlier records may still be available below.';
    for(const name of ['mix','codes','hours','days','tools','hour','count'])byId(name).replaceChildren();
    return;
  }
  byId('headline').textContent=t.requests?
    family+' reached '+number(reached.length)+' tool front '+(reached.length===1?'page':'pages'):
    'No '+family+' requests recorded during coverage';
  const repeat=reached.filter(x=>x.frontDays>1).length;
  const device=family==='Googlebot'?' Device signatures · '+number(t.phone)+' mobile, '+number(t.desktop)+
    ' desktop and '+number(t.requests-t.phone-t.desktop)+' undetermined.':'';
  const duration=measuredMs<3600000?number(measuredMs/60000)+' min':number(measuredMs/3600000)+' h';
  const visits=overview.filter(d=>d.available).length>1?
    number(repeat)+(repeat===1?' tool had':' tools had')+' front page fetches on multiple UTC dates. ':'';
  byId('reading').textContent=span(first,until)+' · '+duration+' covered'+(sampled?' · sampled estimates':'')+
    '. '+(t.requests?visits+bytes(t.bytes)+' served.'+device:'The archive only covers the measured time above.');
  byId('metrics').replaceChildren(...[[t.requests,'All requests'],[t.frontOk,'Tool front fetches'],
    [t.deepOk,'Other page fetches'],[t.maps,'Sitemap requests']].map(([n,label])=>node('div',node('b',number(n)),label)));
  byId('mix').replaceChildren(...bars(destinations,t));
  byId('codes').replaceChildren(...bars(statuses,t));
  drawHours(hours);
  byId('days').replaceChildren(table('Daily activity in UTC',
    ['UTC date','Hours covered','Requests','Front GETs','Other page GETs','Sitemaps','Assets','429','5xx'],
    overview.slice().reverse().map(d=>[d.day+(d.sampled?' · sampled':''),d.available?
      number((Date.parse(d.until)-Date.parse(d.from)-d.gapMs)/3600000):'—',
      ...[d.requests,d.frontOk,d.deepOk,d.maps,d.assets,d.rateLimited,d.server].map(count)])));
}

function toolLink(tools,id){
  return catalogueLink(tools.get(id),id==='site'?'Site & other':id);
}
function drawHistory(history,overview,tools) {
  const box=byId('legacy');
  const verified=overview.some(d=>d.legacyClaimed!=null);
  if(!history.from&&!history.discoveryFrom&&!verified)return;
  box.append(node('h3','Googlebot name history, including media'),
    node('p','These older reports count requests that name Googlebot. Cloudflare’s category check is separate. '+
    'A tool count can include scripts, data and images. The reports overlap the detailed view and can cover different times.'));
  if(verified)box.append(table('Historical checks by date',
    ['UTC date','From UTC','Until UTC','Named Googlebot','Search crawler category','Outside category'],
    overview.slice().reverse().map(d=>[d.day+(d.legacySampled?' · sampled':''),stamp(d.legacyFrom),stamp(d.legacyUntil),
      count(d.legacyClaimed),count(d.legacyVerified),d.legacyClaimed==null?'—':count(d.legacyClaimed-d.legacyVerified)])));
  const grid=node('div');
  grid.className='gc-grid';
  if(history.discoveryFrom)grid.append(node('div',node('h3','Requests by destination'),
    node('p',span(history.discoveryFrom,history.discoveryUntil)),
    table('Named Googlebot destinations',['Type','Requests'],history.surfaces.map(r=>[r.label,number(r.requests)]))));
  if(history.from)grid.append(node('div',node('h3','Requests by tool'),node('p',span(history.from,history.until)),
    table('Named Googlebot tools',['Tool','Requests','404s'],history.tools.map(r=>[toolLink(tools,r.tool),number(r.requests),number(r.missing)]))));
  box.append(grid,node('p',(history.sampled?'Includes sampled estimates. ':'')+'A dash means the data is unavailable.'));
}

export function initializeSearchCrawl(catalog,session) {
  const {signal}=session,panel=byId('panel'),family=byId('family'),filter=byId('filter'),period=byId('period');
  let archive,report,inspections,request=0,page=0,busy=false,loaded=0;
  const tools=new Map();
  function drawTools() {
    if(!report?.measuredMs)return;
    const term=byId('search').value.trim().toLowerCase();
    const mode=filter.value;
    const all=new Map(report.tools.map(t=>[t.tool,t]));
    if(['unseen','pending','discovered'].includes(mode)){
      for(const tool of tools.keys())if(!all.has(tool))all.set(tool,{tool});
    }
    const rows=[];
    for(const t of all.values()){
      const item=tools.get(t.tool);
      if(term&&!((item?.title||'')+' '+t.tool).toLowerCase().includes(term))continue;
      const group=inspections?.get(t.tool),inspection=group?.front;
      const after=!!inspection?.[2]&&Date.parse(t.lastFront)>Date.parse(inspection[2]);
      if(mode==='errors'&&!errors(t)||mode==='front'&&!t.frontOk||mode==='deep'&&!t.deepOk||
        mode==='maps'&&!t.maps||mode==='unseen'&&(!item||t.frontOk)||mode==='after'&&!after||
        mode==='pending'&&(!item||inspection?.[3]==='PASS')||mode==='discovered'&&!group?.discovered)continue;
      rows.push({t,inspection,after,group});
    }
    // Show observed tools first and sort absent front pages by name. The
    // owner can filter by any directory without traversing hundreds of rows.
    if(['pending','unseen'].includes(mode))rows.sort((a,b)=>
      (b.t.requests||0)-(a.t.requests||0)||tools.get(a.t.tool).title.localeCompare(tools.get(b.t.tool).title));
    if(mode==='discovered')rows.sort((a,b)=>b.group.discovered-a.group.discovered||b.group.checked-a.group.checked);
    page=Math.min(page,Math.max(0,Math.ceil(rows.length/pageSize)-1));
    const offset=page*pageSize;
    byId('prev').disabled=page===0;
    byId('next').disabled=offset+pageSize>=rows.length;
    byId('count').textContent=rows.length?number(offset+1)+'–'+number(Math.min(rows.length,offset+pageSize))+
      ' of '+number(rows.length)+' · UTC · — means no observation':'No matches in this window';
    const headers=['Tool','Requests','Front GETs','Days','Other page GETs','Sitemaps','Assets','HTTP errors','Last front','Last request'];
    if(inspections)headers.splice(1,0,'Google index status','All tool URLs','Last Google crawl');
    byId('tools').replaceChildren(table('Tool activity',headers,rows.slice(offset,offset+pageSize).map(({t,inspection:i,after,group:g})=>{
      const cells=[toolLink(tools,t.tool)];
      if(inspections){
        const state=!i?'No active record':!i[2]?'Awaiting inspection':i[3]==='PASS'?'Indexed':i[4]||'Not indexed';
        const status=node('span',state);
        if(i?.[2])status.append(node('small','Inspected '+stamp(i[2])));
        if(after)status.append(node('small','Fetched since inspection'));
        const totals=node('span',g?number(g.checked)+' of '+number(g.total)+' checked':'—');
        if(g?.checked)totals.append(node('small',number(g.indexed)+' indexed · '+number(g.discovered)+' discovered'),
          node('small',number(g.crawled)+' crawled outside index · '+number(g.unknown)+' unknown'+(g.other?' · '+number(g.other)+' other':'')));
        cells.push(status,totals,stamp(i?.[5]));
      }
      const errorCell=node('span',t.requests==null?'—':number(errors(t)));
      if(errors(t))errorCell.append(node('small',t.missing+' missing · '+t.rateLimited+' limited · '+t.client+' other 4xx · '+t.server+' server'));
      return [...cells,...[t.requests,t.frontOk,t.frontDays,t.deepOk,t.maps,t.assets].map(count),errorCell,stamp(t.lastFront),stamp(t.last)];
    })));
  }
  function render() {
    if(!archive)return;
    const {start,end,history,reports}=archive;
    report=reports.get(family.value);
    tools.clear();
    for(const t of catalog)if(t.access==='browser')tools.set(t.id,t);
    drawDetail(family.value,report);
    byId('legacy').replaceChildren();
    if(family.value==='Googlebot')drawHistory(history,report.overview,tools);
    drawTools();
    byId('results').hidden=false;
    const covered=report.overview.filter(d=>d.available).length;
    byId('status').textContent=start+' to '+end+' UTC · detailed data on '+covered+' of '+report.overview.length+
      ' dates. Partial days count. Missing time is excluded.';
  }
  async function refresh(reset=false) {
    const seq=++request;
    if(reset){
      archive=report=null;
      byId('results').hidden=true;
      page=0;
    }
    busy=true;
    byId('refresh').disabled=true;
    byId('status').textContent='Reading private HTTP history…';
    try {
      const result=await loadHttp(session,recent(Number(period.value)));
      if(signal.aborted||seq!==request)return;
      // Validate all families and the separate name-only history before
      // replacing the current view. Release the full HTTP days afterwards.
      const reports=new Map([...family.options].map(o=>[o.value,summarizeCrawls(result,o.value)]));
      archive={reports,history:legacyGoogle(result),start:result[0].day,end:result.at(-1).day};
      render();
      loaded=Date.now();
    }catch(error){
      if(signal.aborted||seq!==request)return;
      if([401,403].includes(error.status))return session.lock();
      byId('status').textContent='Could not refresh the HTTP archive. '+(byId('results').hidden?'Try again shortly.':'Showing the last available view.');
    }finally{
      if(!signal.aborted&&seq===request){busy=false;byId('refresh').disabled=false}
    }
  }
  const progress=initializeProgress(catalog,signal,readComparison);
  const progressStatus=document.getElementById('ip-status'),progressRefresh=document.getElementById('ip-refresh');
  async function readComparison(){
    const button=byId('compare'),note=byId('index-note');
    if(button.disabled)return;
    progressRefresh.disabled=button.disabled=true;
    progressStatus.textContent=note.textContent='Reading the saved Google report…';
    try{
      const snapshot=await loadInspections(session);
      if(signal.aborted)return;
      inspections=inspectionGroups(snapshot.pages,catalog);
      for(const option of filter.options)option.disabled=false;
      showInspectionFreshness(note,snapshot);
      note.append(' Compare each front page with its last successful inspection. '+
        'A later fetch does not confirm indexing. Use “Most discovered pages awaiting crawl” to rank tools by checked URLs Google found and has yet to crawl. Unchecked URLs stay separate.');
      button.textContent='Refresh inspection comparison';
      drawTools();
      try{
        progress.read(snapshot);
      }catch{
        progressStatus.textContent='Could not read indexing history. The tool comparison is still available.';
      }
    }catch(error){
      if(signal.aborted)return;
      if(error.status===401)return session.lock();
      progressStatus.textContent=note.textContent='Google inspection archive unavailable. '+(inspections?'Showing the previous comparison.':'Crawler activity is still available.');
    }finally{if(!signal.aborted)progressRefresh.disabled=button.disabled=false}
  }
  byId('compare').onclick=readComparison;
  byId('refresh').onclick=()=>refresh();
  byId('search').oninput=filter.onchange=()=>{page=0;drawTools()};
  byId('prev').onclick=()=>{page--;drawTools()};
  byId('next').onclick=()=>{page++;drawTools()};
  family.onchange=()=>{progress.visible(family.value==='Googlebot');page=0;filter.value='all';byId('search').value='';render()};
  period.onchange=()=>refresh(true);
  const onView=()=>{
    if(panel.open&&!document.hidden&&!busy&&(!archive||Date.now()-loaded>=600000))refresh();
  };
  panel.addEventListener('toggle',onView,{signal});
  document.addEventListener('visibilitychange',onView,{signal});
  const timer=setInterval(onView,60000);
  signal.addEventListener('abort',()=>{
    clearInterval(timer);
    archive=report=inspections=null;
    tools.clear();
    panel.replaceChildren();
  },{once:true});
  onView();
}
