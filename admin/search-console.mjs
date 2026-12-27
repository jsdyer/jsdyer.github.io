// Fetch only when an owner opens the report. The response and filter state
// live in this signed-in view and never enter the public catalogue or URL.
import {ownerFetch} from './session.mjs';
import {initializeInspection} from './url-inspection.mjs';
import {readHistory, compareHistory, trendHistory} from './search-history.mjs';

const source = 'https://api.github.com/repos/jsdyer/coolcode-admin/contents/reports/search-console.json?ref=main';
const launch = '2026-12-26';
const metrics = {impressions:'Impressions', clicks:'Clicks', ctr:'Click-through rate', position:'Avg. position'};
const dayMs = 86400000;
const numeric = new Intl.NumberFormat('en-CA', {maximumFractionDigits:2});
const fullDate = new Intl.DateTimeFormat('en-US', {month:'short',day:'numeric',year:'numeric',timeZone:'UTC'});
const shortDate = new Intl.DateTimeFormat('en-US', {month:'short',day:'numeric',timeZone:'UTC'});
const date = s => fullDate.format(Date.parse(s));
const brief = s => shortDate.format(Date.parse(s));
const span = (a,b) => a===b ? date(a) : (a.slice(0,4)===b.slice(0,4) ? brief(a) : date(a))+' – '+date(b);
const value = (key,n) => n == null ? '—' : key === 'ctr' ? numeric.format(n*100)+'%' :
  key === 'position' ? n.toFixed(1) : numeric.format(n);
const change = (key,a,b) => a==null || b==null ? null : (key==='ctr' ? 100 : 1)*(b-a);
const gain = (key,diff) => key==='position' ? -diff : diff;
function delta(key,n) {
  if (n==null) return '—';
  const amount = numeric.format(Math.abs(n));
  return (n>0 ? '+' : n<0 ? '−' : '')+(amount==='0' && n ? '<0.01' : amount)+(key==='ctr'?' pp':'');
}
function el(tag,text,cls) {
  const node=document.createElement(tag);
  if (text!=null) node.textContent=text;
  if (cls) node.className=cls;
  return node;
}
function button(text,fn,cls) {
  const b=el('button',text,cls);
  b.type='button';
  b.onclick=fn;
  return b;
}
function difference(key,from,to) {
  const d=change(key,from,to);
  const note=el('strong',delta(key,d));
  if(d)note.className=gain(key,d)<0?'sc-negative':'sc-positive';
  return note;
}

export async function loadSearchHistory(session, fetcher=fetch) {
  const response=await ownerFetch(session,'/admin/saved/search-console',source,{
    method:'GET',cache:'no-store',credentials:'omit',redirect:'error',referrerPolicy:'no-referrer',
    headers:{Accept:'application/vnd.github.raw+json',Authorization:'Bearer '+session.token},
    signal:AbortSignal.any([session.signal,AbortSignal.timeout(24000)]),
  },fetcher);
  if (response.status===401) throw Object.assign(Error('Sign in again.'),{status:401});
  if ([403,404].includes(response.status)) throw Error('Check the daily collection and Contents read access to the private coolcode-admin repository.');
  if (!response.ok) throw Error('Could not read the private report. Refresh to retry.');
  return readHistory(await response.json());
}

// A break in the line means that Google returned no row for that day.
function plot(parent,series,key,comparison,scope,clear) {
  const title=el('div',null,'sc-plot-head');
  title.append(el('h4',metrics[key]+' · '+scope));
  if(clear)title.append(button('Clear term',clear,'sc-link'));
  const reading=el('output');
  const wrap=el('div',null,'sc-chart');
  const legend=el('div',null,'sc-legend');
  const values=series.map(r=>r[key]).filter(n=>n!=null);
  parent.replaceChildren(title);
  if(!values.length){
    parent.append(el('p','No daily values were reported for this selection.'));
    return;
  }
  const max=Math.max(1,...values);
  const x=i=>series.length===1?450:900*i/(series.length-1);
  const y=n=>key==='position'?10+132*(n-1)/Math.max(1,max-1):142-132*n/max;
  const svg=document.createElementNS('http://www.w3.org/2000/svg','svg');
  const add=(tag,attrs)=>{
    const node=document.createElementNS(svg.namespaceURI,tag);
    for(const [name,val] of Object.entries(attrs))node.setAttribute(name,val);
    svg.append(node);
    return node;
  };
  svg.setAttribute('viewBox','0 0 900 152');
  svg.setAttribute('preserveAspectRatio','none');
  svg.setAttribute('aria-hidden','true');
  for(const h of [10,76,142])add('line',{x1:0,x2:900,y1:h,y2:h,stroke:'#d8e3de'});
  const indexOf=d=>series.findIndex(r=>r.date===d);
  if(!comparison.waiting) {
    for(const [period,fill] of [[comparison.before,'#bcceb8'],[comparison.after,'#6ac6b8']]){
      const i=indexOf(period.start),j=indexOf(period.end);
      if(i>=0 && j>=i)add('rect',{x:x(i),y:0,width:Math.max(2,x(j)-x(i)),height:152,fill,opacity:0.28});
    }
    legend.append(el('span','Earlier','sc-earlier'),el('span','Later','sc-later'));
  }
  const release=indexOf(launch);
  if(release>=0) {
    add('line',{x1:x(release),x2:x(release),y1:0,y2:152,stroke:'#a24d1d','stroke-width':2,'stroke-dasharray':'4 3'});
    legend.append(el('span','V2+ · Dec 26','sc-launch'));
  }
  let path='',join=false;
  series.forEach((row,i)=>{
    const n=row[key];
    if(n==null){join=false;return;}
    path+=(join?'L':'M')+x(i)+' '+y(n)+' ';
    if(!join && series[i+1]?.[key]==null)add('circle',{cx:x(i),cy:y(n),r:4,fill:'#176758'});
    join=true;
  });
  add('path',{d:path,stroke:'#136556','stroke-width':2.4,'stroke-linejoin':'round',fill:'none','vector-effect':'non-scaling-stroke'});
  const line=add('line',{y1:0,y2:152,stroke:'#274f47','stroke-width':2});
  const slider=el('input');
  slider.type='range';
  slider.min=0;
  slider.max=series.length-1;
  slider.setAttribute('aria-label','Inspect daily '+metrics[key].toLowerCase());
  function choose(i){
    const r=series[i];
    const detail=r.missing?'Missing day':!r.reported?'No reported row':value(key,r[key]);
    const text=date(r.date)+' · '+detail;
    reading.textContent=text;
    slider.value=i;
    slider.setAttribute('aria-valuetext',text);
    line.setAttribute('x1',x(i)); line.setAttribute('x2',x(i));
  }
  slider.oninput=()=>choose(Number(slider.value));
  svg.onpointermove=svg.onclick=e=>{
    const box=svg.getBoundingClientRect();
    const fraction=Math.max(0, Math.min(1,(e.clientX-box.left)/box.width));
    choose(Math.round(fraction*(series.length-1)));
  };
  choose(series.length-1);
  title.append(reading);
  wrap.append(el('small',key==='position'?'1':value(key,max),'sc-scale-top'),svg,
    el('small',key==='position'?value(key,max):'0','sc-scale-bottom'));
  const axis=el('div',null,'sc-axis');
  axis.append(el('span',date(series[0].date)),el('span',date(series.at(-1).date)));
  if(key==='position')legend.append(el('span','Higher on chart = better position'));
  parent.append(wrap,slider,axis,legend);
}

function rankings(container,label,placeholder,select) {
  const title=el('h4',label), filter=el('input'), stats=el('p',null,'sc-help'), list=el('ol');
  filter.placeholder=placeholder;
  filter.type='search';
  filter.spellcheck=false;
  filter.autocomplete='off';
  filter.setAttribute('aria-label',placeholder);
  const more=button('',()=>{count+=20;draw();},'sc-link');
  let rows=[], count=10, metric, selected;
  container.append(title,filter,stats,list,more);
  function draw(){
    const needle=filter.value.trim().toLocaleLowerCase('en-CA');
    const matches=rows.filter(r=>!needle || (r.name+' '+r.key).toLocaleLowerCase('en-CA').includes(needle));
    list.replaceChildren();
    stats.textContent=matches.length ? numeric.format(matches.length)+' matched · Earlier → later' : 'No matches. Try another filter or period.';
    const scale=Math.max(...matches.slice(0,count).map(r=>Math.abs(r.diff || 0)),0);
    for(const r of matches.slice(0,count)){
      const item=el('li');
      const action=button(null,()=>select(r.key));
      action.setAttribute('aria-pressed',String(selected===r.key));
      const name=el('span',r.name,'sc-item');
      const figures=el('span',value(metric,r.before[metric])+' → '+value(metric,r.after[metric]),'sc-pair');
      const diff=!r.seenAfter ? el('strong','No row') : !r.seenBefore ? el('strong','New') :
        difference(metric,r.before[metric],r.after[metric]);
      action.title='Reported days · '+r.before.reportedDays+' earlier, '+r.after.reportedDays+' later';
      action.append(name,figures,diff);
      if(scale && r.diff){
        const bar=el('span',null,'sc-bar');
        bar.style.width=(100*Math.abs(r.diff)/scale)+'%';
        bar.classList.add(gain(metric,r.diff)<0?'sc-loss':'sc-gain');
        action.append(bar);
      }
      item.append(action);
      list.append(item);
    }
    more.hidden=matches.length<=count;
    more.textContent='Show '+Math.min(20,Math.max(0,matches.length-count))+' more';
  }
  filter.oninput=()=>{count=10;draw();};
  return (data,key,mode,describe,current,heading)=>{
    title.textContent=heading||label;
    selected=current;
    metric=key;
    count=10;
    rows=data.map(r=>({...r,name:describe(r.key),diff:change(key,r.before[key],r.after[key])})).filter(r=>{
      if(mode==='missing')return !r.seenAfter;
      if(mode==='new')return !r.seenBefore;
      if(mode==='all')return true;
      return r.diff!=null && (mode==='down'?gain(key,r.diff)<0:gain(key,r.diff)>0);
    });
    const factor=key==='position'?-1:1;
    const order=r=>mode==='down' ? -factor*r.diff : mode==='up' ? factor*r.diff :
      (mode==='missing'?r.before:r.after)[key] ?? -1;
    rows.sort((a,b)=>order(b)-order(a)||b.before.impressions-a.before.impressions||a.name.localeCompare(b.name));
    draw();
  };
}

export function initializeSearchConsole(catalog,session) {
  const $=id=>document.getElementById('sc-'+id);
  const panel=$('panel'), status=$('status'), refresh=$('refresh');
  const period=$('days'), through=$('date'), mode=$('compare'), tool=$('tool'), movement=$('movement');
  const titles=new Map(catalog.filter(t=>t.access==='browser').map(t=>[t.id,t.title]));
  function name(key) {
    if (!key) return 'Whole site';
    if (key==='/') return 'Homepage';
    if (key==='other-pages') return 'Other pages';
    return titles.get(key)||'/'+key+'/';
  }
  let report, metric='impressions', term='', comparison, calendar;
  const drawTools=rankings($('tools'),'Tools and sections','Filter tools and sections',key=>{
    tool.value=tool.value===key?'':key;
    $('queries').querySelector('input').value='';
    update();
    $('queries').scrollIntoView({block:'nearest'});
    $('queries').querySelector('input').focus({preventScroll:true});
  });
  const drawTerms=rankings($('queries'),'Search terms','Find a search term',key=>{
    term=term===key?'':key;
    showRows();
    showPlot();
    const slider=$('plot').querySelector('input');
    if(slider)slider.focus({preventScroll:true});
    $('plot').scrollIntoView({block:'nearest'});
  });

  function showPlot(){
    let series=trendHistory(calendar,tool.value);
    let title=name(tool.value);
    if(term){
      title+=' · “'+term+'”';
      const daily=new Map(calendar.days.map(day=>{
        const match=tool.value ? day.pairs.find(r=>r[0]===tool.value && r[1]===term) : day.queries.find(r=>r[0]===term);
        if(!match)return [day.date,null];
        const [clicks,impressions,position]=match.slice(-3);
        return [day.date,{clicks,impressions,position,ctr:impressions?clicks/impressions:null}];
      }));
      series=series.map(r=>({date:r.date,missing:r.missing,reported:!!daily.get(r.date),...daily.get(r.date)}));
    }
    if(mode.value==='release'){
      const days=Number(period.value)+4;
      series=series.filter(row=>Math.abs(Date.parse(row.date)-Date.parse(launch))<=days*dayMs);
    } else series=series.slice(-Math.max(35,Number(period.value)*2+7));
    plot($('plot'),series,metric,comparison,title,term?()=>{
      term='';showRows();showPlot();
      $('metrics').querySelector('[aria-pressed=true]').focus({preventScroll:true});
    }:null);
  }

  function showRows(){
    $('drill').hidden=comparison.waiting;
    if(comparison.waiting)return;
    const lower=metrics[metric].toLowerCase();
    $('rank-label').textContent='Changes in '+(metric==='position'?'average position':lower);
    const missing=movement.value==='missing';
    $('detail').textContent=(missing?'A missing row can reflect low volume or privacy filtering. ':
      'Select a tool to see its queries. Select a query to chart it. ')+
      (metric==='position'?'A higher number means a worse position. ':metric==='ctr'?'Changes use percentage points (pp). ':'')+
      (['down','up'].includes(movement.value)?'Only rows reported in both periods are compared.':'');
    const lost=comparison.queries.filter(row=>!row.seenAfter).length;
    if(lost && movement.value!=='missing') {
      const missing=button('Inspect '+numeric.format(lost)+' terms no longer reported',()=>{
        movement.value='missing';
        $('queries').querySelector('input').value='';
        movement.onchange();
        $('queries').querySelector('input').focus();
      },'sc-link');
      $('detail').append(' ',missing);
    }
    drawTools(comparison.tools,metric,movement.value,name,tool.value);
    drawTerms(comparison.queries,metric,movement.value,s=>s,term,tool.value?'Terms for '+name(tool.value):'Search terms');
  }

  function showMetrics(){
    const holder=$('metrics');
    const {before,after,waiting}=comparison;
    holder.replaceChildren();
    for(const [key,label] of Object.entries(metrics)){
      const b=button(null,()=>{
        metric=key;
        for(const item of holder.children)item.setAttribute('aria-pressed',String(item===b));
        showRows();showPlot();
      });
      b.dataset.metric=key;
      b.setAttribute('aria-pressed',String(key===metric));
      b.append(el('span',label));
      if(!waiting){
        b.append(el('b',value(key,after[key])));
        const details=el('span',null,'sc-was');
        const diff=difference(key,before[key],after[key]);
        if(['impressions','clicks'].includes(key) && before[key]>0 && after[key]!=null){
          const percent=(after[key]/before[key]-1)*100;
          diff.append(' ('+(percent>0?'+':'')+percent.toFixed(1)+'%)');
        }
        details.append(diff,' from '+value(key,before[key]));
        b.append(details);
      }
      holder.append(b);
    }
  }

  function update(){
    if(!report)return;
    term='';
    const fixed=mode.value==='release', n=Number(period.value);
    $('date-field').hidden=fixed;
    calendar=fixed||!through.value ? report : {...report,days:report.days.filter(row=>row.date<=through.value)};
    comparison=compareHistory(calendar,n,mode.value,tool.value);
    const {before,after,waiting,limited,reason}=comparison;
    const final=report.days.at(-1).date;
    const done=Math.min(n,Math.max(0,(Date.parse(final)-Date.parse(launch))/dayMs));
    const note=$('release');
    note.replaceChildren(el('b','V2+ · Dec 26, 2026'),el('span',done===0?
      'Waiting for Google to finalize Dec 27, the first full day after launch.':
      done<n?done+' of '+n+' post-launch dates reached. Equal windows exclude launch day.':
      'Compare '+n+' days on each side, excluding launch day.'));
    const toggle=button(fixed?'Latest periods':'Compare launch',()=>{
      mode.value=fixed?'rolling':'release';
      through.value='';
      update();
      $('release').querySelector('button').focus({preventScroll:true});
    },'sc-link');
    note.append(toggle);
    const summary=$('period');
    if(waiting){
      summary.textContent=reason==='pending'?'The launch comparison will fill in automatically. The chart shows the available baseline.':
        reason==='gap'?'A date is missing. Try another window. The chart leaves a gap for missing days.':
        'There are too few dates for this window. Try a shorter period or a later end date.';
    } else {
      summary.replaceChildren(el('strong',name(tool.value)),' · '+span(before.start,before.end)+' → '+span(after.start,after.end)+' · Pacific');
      if(tool.value && (before.reportedDays<comparison.length||after.reportedDays<comparison.length)){
        summary.append(el('small','Reported on '+before.reportedDays+' of '+comparison.length+' earlier days and '+after.reportedDays+' of '+comparison.length+' later days. Only reported rows contribute.'));
      }
      if(limited.includes('tools')||limited.includes(tool.value?'pairs':'queries')){
        summary.append(el('small','Some detail rows are limited. Check the private archive before interpreting losses.','sc-warning'));
      }
    }
    showMetrics();
    showPlot();
    showRows();
  }
  for(const field of [period,mode,through])field.onchange=update;
  tool.onchange=()=>{$('queries').querySelector('input').value='';update();};
  movement.onchange=()=>{term='';showRows();showPlot();};

  let checked=0;
  async function load(){
    if(refresh.disabled || session.signal.aborted)return;
    checked=Date.now();
    refresh.disabled=true;
    status.textContent='Reading finalized Google results…';
    try {
      const result=await loadSearchHistory(session);
      if(session.signal.aborted)return;
      if(!result.days.length)throw Error('No final dates.');
      const oldDate=through.value,oldTool=tool.value;
      report=result;
      const {days}=result, latest=days.at(-1).date;
      through.replaceChildren(new Option('Latest · '+brief(latest),''),...days.slice().reverse().map(r=>new Option(date(r.date),r.date)));
      if(days.some(r=>r.date===oldDate))through.value=oldDate;
      const keys=new Set(days.flatMap(r=>r.tools.map(row=>row[0])));
      const options=Array.from(keys).sort((a,b)=>name(a).localeCompare(name(b),'en-CA'));
      tool.replaceChildren(new Option('Whole site',''),...options.map(k=>new Option(name(k),k)));
      if(keys.has(oldTool))tool.value=oldTool;
      $('body').hidden=false;
      status.textContent='Final through '+date(latest)+' PT · '+days.length+' dates saved · Refreshed '+result.generated.slice(0,16).replace('T',' ')+' UTC';
      if(Date.now()-Date.parse(result.generated)>2*dayMs)status.append(el('strong',' Collection overdue. Check the private run.','sc-warning'));
      update();
    } catch(error) {
      if(session.signal.aborted)return;
      if(error.status===401)return session.lock();
      status.textContent=(report?'Showing the last loaded report. ':'')+
        (error.message.startsWith('Check the daily')?error.message:'Could not load the saved search data. Check the daily collection and refresh.');
    } finally { refresh.disabled=false; }
  }
  refresh.onclick=load;
  // Pick up daily collections in long-lived tabs. Closed panels stay idle.
  const refreshInspection=initializeInspection(session);
  function refreshWhenVisible(){
    refreshInspection();
    if(panel.open && !document.hidden && (!report || Date.now()-checked>=6*3600000))load();
  }
  panel.addEventListener('toggle',refreshWhenVisible,{signal:session.signal});
  document.addEventListener('visibilitychange',refreshWhenVisible,{signal:session.signal});
  const timer=setInterval(refreshWhenVisible,3600000);
  refreshWhenVisible();
  session.signal.addEventListener('abort',()=>{
    clearInterval(timer);
    report=calendar=comparison=null;
    term='';
    $('body')?.replaceChildren();
  },{once:true});
}
