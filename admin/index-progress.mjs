// Private inspection history. All filtering stays in the owner session.
import {progressModel} from './index-progress-model.mjs';
import {number} from './edge-model.mjs';
import {showInspectionFreshness} from './url-inspection.mjs';

const by=id=>document.getElementById('ip-'+id);
const day=at=>at?.slice(0,10);
const stamp=at=>at?at.slice(0,16).replace('T',' '):'—';
const steps={dc:'Discovered to crawled',ci:'Crawled to indexed',di:'Discovered to indexed'};
const inPeriod=(at,start,end)=>at && day(at)>=start && day(at)<=end;
function time(ms){
  if(ms==null)return '—';
  const minutes=Math.floor(ms/60000),hours=Math.floor(minutes/60);
  if(minutes===0)return '<1 min';
  if(minutes<60)return minutes+' min';
  if(hours<24)return hours+'h'+(minutes%60?' '+minutes%60+'m':'');
  return Math.floor(hours/24)+'d'+(hours%24?' '+hours%24+'h':'');
}
function el(tag,...children){
  const node=document.createElement(tag);
  node.append(...children);
  return node;
}
function action(label,fn){
  const b=el('button',label);
  b.type='button';
  b.className='ip-text';
  b.onclick=fn;
  return b;
}
function focus(id){
  const target=by(id);
  target.tabIndex=-1;
  target.focus({preventScroll:true});
  target.scrollIntoView({block:'nearest'});
}
function detail(text,note){
  return el('span',text,el('small',note));
}
function metric(row,step){
  const ms=row[step+'Ms'];
  if(ms==null)return row.checked?'0':'—';
  const stat=detail(number(row[step]),time(ms)+' median');
  stat.className='ip-measured';
  return stat;
}
function table(id,caption,headers,rows,empty,pageSize=12){
  const box=by(id);
  let index=0;
  function draw(){
    box.replaceChildren();
    if(!rows.length){
      const hint=el('p',empty);
      hint.className='ip-empty';
      box.append(hint);
      return;
    }
    const offset=index*pageSize,body=el('tbody');
    for(const {cells,selected} of rows.slice(offset,offset+pageSize)){
      const tr=el('tr');
      if(selected)tr.className='ip-selected';
      for(const [index,cell] of cells().entries()){
        const td=el('td',cell);
        td.dataset.label=headers[index];
        tr.append(td);
      }
      body.append(tr);
    }
    const header=el('tr',...headers.map(text=>el('th',text)));
    const grid=el('table',el('thead',header),body);
    grid.setAttribute('aria-label',caption);
    const scroll=el('div',grid);
    scroll.className='gc-scroll';
    scroll.tabIndex=0;
    if(rows.length>pageSize){
      const prev=el('button','Previous'),next=el('button','Next');
      const count=number(offset+1)+'–'+number(Math.min(rows.length,offset+pageSize))+' of '+number(rows.length);
      const pager=el('div',el('span',count),prev,next);
      pager.className='ip-pager';
      for(const button of [prev,next]){
        button.type='button';
        button.setAttribute('aria-label',button.textContent+' '+caption);
        button.onclick=()=>{index+=button===next?1:-1;draw();focus(id)};
      }
      prev.disabled=index===0;
      next.disabled=offset+pageSize>=rows.length;
      box.append(pager);
    }
    box.append(scroll);
  }
  draw();
}
function matches(row,key,start,end){
  const {discovered:d,crawled:c,indexed:i,closed,active}=row;
  const arrived=t=>inPeriod(t,start,end);
  switch(key){
    case 'dc':return d&&arrived(c);
    case 'ci':return c&&arrived(i);
    case 'di':return d&&arrived(i);
    case 'full':return d&&c&&arrived(i);
    case 'direct':return d&&!c&&arrived(i);
    case 'waitingD':return active&&!closed&&!c;
    case 'waitingC':return active&&!closed&&c;
    case 'ended':return !i&&arrived(closed);
    default:return true;
  }
}
function pageCells(row,lastCheck){
  const {path,active,discovered:d,crawled:c,indexed:i,source,closed}=row;
  const span=(a,b)=>time(Date.parse(b)-Date.parse(a));
  const state=i?'Indexed':closed?'Other status':!active?'Retired':c?'Waiting for index':'Waiting for crawl';
  const crawl=source==='google'?'Google timestamp':'Inspection';
  const last=(i||closed||lastCheck);
  const baseline=!closed&&last===(d||c);
  const duration=last&&!baseline?span(d||c,last):'—';
  const note=baseline?'First check only':i?(d?'Discovery to index':'Crawl to index'):closed?'Until status changed':'Through last check';
  const crawlNote=c&&d?crawl+' · '+span(d,c)+' later':crawl;
  const index=i&&c?detail(stamp(i),span(c,i)+' after crawl'):stamp(i);
  return [detail(path,state),stamp(d),c?detail(stamp(c),crawlNote):'—',index,detail(duration,note),
    detail(stamp(last),i?'Indexed':closed?'Sequence ended':'Last checked')];
}

// The last automatic plan covers the whole site, independent of report filters.
function showSelection(rotation,checked,generated){
  const note=by('queue-status'),list=by('priority');
  if(!note||!list)return;
  list.replaceChildren();
  list.hidden=true;
  note.textContent='No recheck selection is saved in this snapshot.';
  if(rotation==null)return;
  note.textContent='The saved recheck selection is incomplete. Inspection history is still available.';
  const {status,planned_at:planned,until,sampled,eligible,priority,confirmed,sample,oldest,watched,watched_visits:hits}=rotation;
  const utc=t=>typeof t==='string'&&/^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d+)?Z$/.test(t)&&
    Number.isFinite(Date.parse(t))&&new Date(t).toISOString().slice(0,19)===t.slice(0,19);
  if(!utc(planned)||Date.parse(planned)>Date.parse(generated)||!Array.isArray(priority)||
    ![eligible,confirmed,sample,oldest,watched,hits].every(n=>Number.isSafeInteger(n)&&n>=0)||
    hits>watched||watched>100||priority.length>80||priority.length+sample+oldest>100||
    confirmed>priority.length||priority.length>eligible||eligible>checked.size)return;
  const prefix='All tools · '+stamp(planned)+' UTC · '+number(watched)+' on the watch list, '+
    number(sample)+' in the regular sample and '+number(oldest)+' oldest waiting.';
  if(status==='unavailable'&&!eligible&&!hits){
    note.textContent=prefix+' Googlebot visits were unavailable, so this run used the regular rotation.';
    return;
  }
  if(status!=='ready'||typeof sampled!=='boolean'||!utc(until)||Date.parse(until)>Date.parse(planned))return;
  const seen=new Set(),rows=[];
  for(const row of priority){
    if(!Array.isArray(row)||row.length!==3)return;
    const [path,at,code]=row;
    if(!checked.has(path)||seen.has(path)||!utc(at)||Date.parse(at)>=Date.parse(until)||
      !Number.isInteger(code)||!(code>=200&&code<300||code===304))return;
    seen.add(path);
    rows.push(el('li',el('code',path),el('small',' · '+stamp(at)+' UTC · HTTP '+code)));
  }
  note.textContent=prefix+' Googlebot visits through '+stamp(until)+' UTC'+(sampled?' (sampled)':'')+
    ' matched '+number(hits)+' watched and '+number(eligible)+' other eligible pages. '+
    number(rows.length)+' prioritized after visits, '+number(confirmed)+' with a Search Console verdict.';
  if(rows.length){
    list.className='gc-scroll';
    list.tabIndex=0;
    list.setAttribute('aria-label','Priority pages and their latest Googlebot visits');
    list.replaceChildren(...rows);
    list.hidden=false;
  }
}

export function initializeProgress(catalog,signal,request){
  const panel=by('panel'),filter=by('tool'),step=by('step'),period=by('period');
  const title=new Map(catalog.map(t=>[t.id,t.title]));
  const label=id=>id==='site'?'Site & other':title.get(id)||id;
  let snapshot,model,first,last,start,end,checked,loaded=0;
  const showPages=key=>{
    step.value=key;
    by('find').value='';
    drawPages();
    focus('step');
  };
  function drawPages(){
    const term=by('find').value.trim().toLowerCase();
    const rows=model.journeys.filter(r=>r.path.toLowerCase().includes(term)&&matches(r,step.value,start,end));
    rows.sort((a,b)=>Number(!!a.closed)-Number(!!b.closed) ||
      (a.closed?Date.parse(b.closed)-Date.parse(a.closed):
        Date.parse(a.crawled||a.discovered)-Date.parse(b.crawled||b.discovered))||a.path.localeCompare(b.path));
    by('pages-note').textContent=number(rows.length)+' sequences · '+(filter.value?label(filter.value):'All tools')+
      ' · UTC. Open waits run through each page’s last check. A page can start again after a status change.';
    table('paths','page histories',['Page','Discovered','Crawled','Indexed','Elapsed','Last evidence'],
      rows.map(row=>({cells:()=>pageCells(row,checked.get(row.path))})),
      'No matching page histories. Try another stage, tool or date range.');
  }
  function drawTools(){
    const term=by('search').value.trim().toLowerCase(),sort=by('sort').value;
    const rows=model.tools.filter(r=>(label(r.tool)+' '+r.tool).toLowerCase().includes(term));
    rows.sort((a,b)=>(sort==='name'?0:(b[sort]??-1)-(a[sort]??-1)||b.di-a.di||b.dc-a.dc||
      b.ci-a.ci||b.waitingD-a.waitingD||b.waitingC-a.waitingC)||label(a.tool).localeCompare(label(b.tool)));
    table('tools','tools',['Tool','Waiting for crawl','Waiting for index','Discovery to crawl','Crawl to index','Discovery to index','All 3 stages','Checks','Rechecks'],
      rows.map(r=>({selected:r.tool===filter.value,cells:()=>[action(label(r.tool),()=>{
        filter.value=r.tool;
        selectTool();
        focus('tool');
      }),number(r.waitingD),number(r.waitingC),...Object.keys(steps).map(k=>metric(r,k)),
        r.checked?number(r.full):'—',number(r.checked),number(r.rechecked)]})),
      'No matching tools in this period.');
  }
  function drawReport(){
    const t=model.totals;
    by('range').textContent=(filter.value?label(filter.value):'All tools')+' · '+start+' to '+end+
      ' UTC · '+number(t.checked)+' daily page checks, including '+number(t.rechecked)+' rechecks from earlier dates.';
    by('cards').replaceChildren(...Object.entries(steps).map(([key,name])=>{
      const card=el('button',el('span',name),el('b',t.checked||t[key]?number(t[key]):'—'),
        el('small',t[key]?'Median '+time(t[key+'Ms']):'No measured interval'));
      card.type='button';
      card.title='Show pages for this step';
      card.onclick=()=>showPages(key);
      return card;
    }));
    const info=by('result');
    if(t.di||t.dc||t.ci){
      info.replaceChildren(action(number(t.full)+' full sequences',()=>showPages('full')),' · ',
        action(number(t.direct)+' indexed after discovery without a crawl time',()=>showPages('direct')),
        '. The totals overlap. Select a step to see its pages.');
    }else{
      info.textContent=t.checked?'No forward steps confirmed in this period. A first check establishes a baseline.':
        'No confirmed inspections or reported crawl transitions for this selection.';
    }
    by('wait').replaceChildren(el('strong','Latest backlog'),
      action(number(t.waitingD)+' waiting for crawl',()=>showPages('waitingD')),
      action(number(t.waitingC)+' waiting for indexing',()=>showPages('waitingC')));
    table('days','daily results',['UTC date','Discovery to crawl','Crawl to index','Discovery to index','All 3 stages','Checks','Rechecks'],
      model.days.map(r=>({cells:()=>[r.day,...Object.keys(steps).map(k=>metric(r,k)),
        r.checked?number(r.full):'—',number(r.checked),number(r.rechecked)]})),'No daily results.',14);
    drawTools();
    drawPages();
  }
  function update(){
    if(!snapshot)return;
    const custom=period.value==='custom';
    for(const id of ['start','end'])by(id).parentElement.hidden=!custom;
    if(!custom){
      const candidate=period.value==='all'?first:new Date(Date.parse(last)-(Number(period.value)-1)*86400000).toISOString().slice(0,10);
      by('start').value=candidate<first?first:candidate;
      by('end').value=last;
    }
    start=by('start').value;
    end=by('end').value;
    by('report').hidden=true;
    if(!start||!end||start<first||end>last||start>end){
      by('range').textContent='Choose dates from '+first+' through '+last+' in chronological order.';
      return;
    }
    try{
      model=progressModel(snapshot,catalog,{start,end,tool:filter.value});
      if(!model)throw Error('No history');
      drawReport();
      by('report').hidden=false;
    }catch{
      model=null;
      by('range').textContent='Indexing history is incomplete. Refresh the report to try again.';
    }
  }
  function selectTool(){
    by('find').value='';
    step.value='all';
    update();
  }
  function read(data){
    const history=data.progress;
    by('content').hidden=true;
    snapshot=model=checked=null;
    showInspectionFreshness(by('status'),data);
    if(!history?.checks?.length){
      by('status').append(' There is no saved indexing history in this snapshot yet.');
      return;
    }
    first=history.checks[0][0];
    last=day(data.latestVerdict)??history.checks.at(-1)[0];
    for(const key of ['start','end']){
      by(key).min=first;
      by(key).max=last;
    }
    snapshot=data;
    checked=new Map(data.pages.map(r=>[r[0],r[2]]));
    showSelection(data.rotation,checked,data.generated_at);
    const selected=filter.value;
    const roots=new Set(history.checks.map(row=>row[1]));
    const ids=catalog.filter(t=>t.access==='browser'&&roots.has(t.url??'/'+t.id+'/')).map(t=>t.id);
    ids.sort((a,b)=>label(a).localeCompare(label(b)));
    filter.replaceChildren(new Option('All tools',''),...[...ids,'site'].map(id=>new Option(label(id),id)));
    if(ids.includes(selected)||selected==='site')filter.value=selected;
    by('content').hidden=false;
    update();
    loaded=Date.now();
  }
  period.onchange=by('start').onchange=by('end').onchange=update;
  filter.onchange=selectTool;
  step.onchange=by('find').oninput=()=>{if(model)drawPages()};
  by('search').oninput=by('sort').onchange=()=>{if(model)drawTools()};
  by('refresh').onclick=request;
  panel.addEventListener('toggle',()=>{
    if(panel.open&&(!loaded||Date.now()-loaded>600000))request();
  },{signal});
  signal.addEventListener('abort',()=>{snapshot=model=checked=null},{once:true});
  return {read,visible:show=>{panel.hidden=!show}};
}
