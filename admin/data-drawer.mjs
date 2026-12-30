import {aiPanel} from './ai-referrals.mjs';
import {rankingHistory} from './traffic-history.mjs';
import {dailyReports} from './growth-report.mjs';
import {browserCharts} from './field-model.mjs';
import {readBrowser} from './browser-source.mjs';
import {loadHttp} from './edge-requests.mjs';
import {drawerHttp, recent} from './edge-model.mjs';
import {isBreakdown} from './traffic-filter.mjs';
import {getMetrics, privateRequest} from './stats.mjs';
import {activityReport, renderActivity} from './drawer-tool-activity.mjs';
import {oldWebReport, renderOldWeb} from './drawer-old-web.mjs';
import {trafficEvidence,renderEvidence} from './drawer-traffic.mjs';
import {loadPublicRepos} from './drawer-repos.mjs';
import {loadHistory, historyModel} from './drawer-history.mjs';
import {website, catalogue, github, number} from './drawer-model.mjs';

function el(tag, text, cls) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (cls) node.className = cls;
  return node;
}
function button(text, action) {
  const node = el('button', text);
  node.type = 'button';
  node.onclick = action;
  return node;
}

function ranks(parent, rows, unit) {
  const max = Math.max(1, ...rows.map(r=>r.value));
  const list = el('ol', undefined, 'dd-ranks');
  for (const {label,value} of rows) {
    const row = el('li');
    const bar = el('span', '', 'dd-bar');
    bar.style.setProperty('--fill', 100*value/max+'%');
    row.append(el('span',label), bar, el('strong',number(value)));
    list.append(row);
  }
  parent.append(el('p',unit,'dd-unit'), list);
}

function svg(parent, tag, attrs) {
  const node = document.createElementNS('http://www.w3.org/2000/svg',tag);
  for (const [k,v] of Object.entries(attrs)) node.setAttribute(k,v);
  parent.append(node);
  return node;
}

function timeline(parent, {rows, unit, type, id, line:trend, milestones=[]}) {
  const last = rows.length-1, share = type==='share';
  const line = trend || share || id==='total' || id==='history';
  const min = Math.min(0,...rows.map(r=>r.value));
  const max = Math.max(1,...rows.map(r=>r.value));
  const x = i => 1000*(i+.5)/rows.length;
  const scaleY = value => 180-170*(value-min)/(max-min);
  const y = i => scaleY(rows[i].value);
  const zero = scaleY(0);
  const stamp = i => rows[i].label+(rows[i].partial?' · partial':'');
  const plot = el('div', undefined, 'dd-plot');
  const reading = el('div',undefined,'dd-reading');
  const current = el('strong'), label = el('span');
  reading.append(current,label);
  const graph = svg(plot,'svg',{viewBox:'0 0 1000 180',preserveAspectRatio:'none','aria-hidden':'true'});
  for (const h of [10,95,179]) svg(graph,'line',{x1:0,x2:1000,y1:h,y2:h,stroke:'#ccd5e9'});
  const path = rows.map((r,i)=>(i?'L':'M')+x(i)+' '+y(i)).join(' ');
  if (line && last>0) {
    svg(graph,'path',{d:path+' L'+x(last)+' 180 L'+x(0)+' 180 Z',fill:'#dfe6ff'});
    svg(graph,'path',{d:path,fill:'none',stroke:'#3649b7','stroke-width':3,'vector-effect':'non-scaling-stroke'});
    if (share) svg(graph,'line',{x1:0,x2:1000,y1:95,y2:95,stroke:'#177066','stroke-dasharray':'7 5','stroke-width':2});
  } else {
    const width = Math.min(104,850/rows.length);
    if (min<0) svg(graph,'line',{x1:0,x2:1000,y1:zero,y2:zero,stroke:'#132348'});
    rows.forEach((r,i)=>r.value===null?
      svg(graph,'rect',{x:x(i)-width/2,y:10,width,height:170,fill:'#e5e7ef'}):
      svg(graph,'rect',{x:x(i)-width/2,y:Math.min(zero,y(i)),width,height:Math.abs(zero-y(i)),
      fill:r.value<0?'#bc630b':r.partial?'#3b8f89':'#5365d8',rx:Math.min(4,width/4)}));
  }
  const pointer = el('span', '', 'dd-pointer'), marker = el('span','','dd-marker');
  plot.append(pointer,marker);
  const scale = el('div',undefined,'dd-scale');
  scale.append(el('span',rows[0].label),el('span',share?'50% line':'Scale '+number(min)+' to '+number(max)),el('span',last?rows[last].label:''));
  const slider=el('input');
  slider.id='dd-slider';
  Object.assign(slider,{type:'range',min:'0',max:String(last),step:'1',disabled:!last});
  slider.setAttribute('aria-label',share?'Number of leading tools':'Select a date');
  const controls = el('div',undefined,'dd-actions dd-controls');
  let index = share ? rows.findIndex(r=>r.value>=max/2) : last;
  let pinned = null;
  const change = el('p');
  change.id='dd-change';
  change.setAttribute('role','status');
  function choose(i) {
    index = Math.max(0,Math.min(last,i));
    slider.value=String(index);
    const row = rows[index];
    const labelUnit=row.value===1 && ['requests','error responses','events'].includes(unit)?unit.slice(0,-1):unit;
    current.textContent=row.value===null?'No capture':number(row.value)+' '+labelUnit;
    pointer.hidden=row.value===null;
    pin.disabled=row.value===null && pinned===null;
    label.textContent=stamp(index)+(share?' · '+number(row.value*100/max)+'%':'');
    slider.setAttribute('aria-valuetext',label.textContent+', '+current.textContent);
    pointer.style.left=x(index)/10+'%';
    pointer.style.setProperty('--at',y(index)/180*100+'%');
    marker.hidden=pinned===null;
    if (pinned!==null && row.value!==null) {
      marker.style.left=x(pinned)/10+'%';
      const delta=row.value-rows[pinned].value;
      change.textContent='Pinned '+stamp(pinned)+' · '+number(rows[pinned].value)+' → '+number(row.value)+
        ' ('+(delta>0?'+':'')+number(delta)+')';
    } else change.textContent='';
  }
  const pin = button(share?'Pin position':'Pin date',()=>{
    pinned=pinned===null?index:null;
    pin.textContent=pinned===null?(share?'Pin position':'Pin date'):'Unpin';
    pin.setAttribute('aria-pressed',String(pinned!==null));
    choose(index);
  });
  pin.id='dd-pin';
  pin.setAttribute('aria-pressed','false');
  slider.oninput=()=>choose(slider.valueAsNumber);
  plot.onclick=e=>{
    const rect=plot.getBoundingClientRect();
    choose(Math.floor((e.clientX-rect.left)*rows.length/rect.width));
  };
  controls.append(button('First',()=>choose(0)),pin,button(share?'All active':'Latest',()=>choose(last)));
  if (['daily','created','changes','commits','bot','unmarked','active','merges'].includes(id)) {
    const candidates = id==='daily'||rows[last].partial ? rows.slice(0,-1) : rows;
    const high = candidates.reduce((best,row,i)=>!row.partial && (best<0 || row.value>rows[best].value)?i:best,-1);
    if (candidates[high]?.value) controls.append(button('Peak',()=>choose(high)));
  }
  choose(index);
  parent.append(reading,plot,scale);
  if (last) parent.append(slider,controls,change);
  if (milestones.length) {
    const jumps=el('div',undefined,'dd-actions dd-milestones');
    jumps.append(el('span','First day at or above'));
    for (const {target,index} of milestones) {
      const jump=button(number(target),()=>choose(index));
      jump.setAttribute('aria-label','First date with at least '+number(target)+' listings, '+stamp(index));
      jumps.append(jump);
    }
    parent.append(jumps);
  }
}

function figures(target, chart) {
  const table = el('table');
  table.append(el('caption',chart.title));
  const head = table.createTHead().insertRow();
  for (const label of [chart.type==='time'?'Period (UTC)':'Group',chart.unit]) {
    const cell = el('th',label);
    cell.scope='col';
    head.append(cell);
  }
  const body=table.createTBody();
  for (const r of chart.rows) {
    const name=el('th',r.label+(r.partial?' (partial)':''));
    name.scope='row';
    body.insertRow().append(name,el('td',r.value===null?'No capture':number(r.value)));
  }
  target.replaceChildren(table);
}

export function initializeDrawer(catalog, session, initialMetrics, bindTraffic, showBudget) {
  const aiFilters={};
  const root=document.getElementById('dd-preview');
  const panel=root.closest('details');
  const $=id=>root.querySelector('#dd-'+id);
  const browserPeriod=$('browser-period'),httpPeriod=$('http-period'), filter=$('filter'), period=$('period'), status=$('status'), refresh=$('refresh');
  const windowDays=$('window'), series=$('series');
  const groups=root.querySelectorAll('[data-dd-group]');
  const deepLinks=new Map([['#dd-budget','budget'],['#dd-old-web','old-web'],['#dd-tool-activity','tool-activity'],
    ['#dd-ai-referrals','ai-referrals'],['#dd-growth','growth'],['#dd-search-referrals','search-referrals']]);
  const dailyView=dailyReports($('daily'),session,privateRequest,catalog,true);
  const ranges=new Map([['website','Website'],['ai-referrals','AI referrals'],['old-web','Old Web'],['tool-activity','Tool Activity']]);
  const activitySelection={};
  // Only Website can report rolling windows. The other two reports
  // accept UTC day counts only, so keep their last valid choice.
  const rolling=[24,48].map(hours=>new Option('Last '+hours+' hours · rankings',hours+'h'));
  let lastDaily=period.value;
  function websitePeriods(){
    if(group==='website'){
      for(const option of rolling)if(!option.parentNode)period.add(option);
    } else {
      if(period.value.endsWith('h'))period.value=lastDaily;
      for(const option of rolling)option.remove();
    }
  }
  function recentRanking(){
    const jump=button('IPs with a meaningful action · 48h',()=>{
      group='website';
      websitePeriods();
      period.value='48h';
      period.focus();
      load(true);
    });
    jump.id='dd-recent-actions';
    return jump;
  }
  let group=deepLinks.get(location.hash)||'website', selected, request=0, pending, opened=false, history;
  const saved=new Map();
  const savedRankings=rankingHistory(catalog,session,privateRequest);
  function websiteModel(report) {
    const evidence=trafficEvidence(report,catalog);
    if(report.hours){
      if(!evidence)throw Error('Recent tool rankings are unavailable. Refresh or try a daily period.');
      return {evidence,mode:evidence.mode,hours:report.hours};
    }
    // A quiet period for the selected filter can still have crawler activity.
    if (report.screening?.measured===0 && evidence?.rows.length) {
      return {evidence,notice:'No measured traffic for this filter. The tool comparison uses all recorded views.'};
    }
    return {...website(report,catalog),evidence};
  }
  // Capture only the reduced chart model from the seven-day owner check.
  try { saved.set('website',websiteModel(initialMetrics)); } catch { /* Retry on open. */ }
  initialMetrics=null;

  function show(base, choice) {
    selected=base;
    for (const b of $('tabs').children) b.setAttribute('aria-pressed',String(b.dataset.ddChart===base.id));
    windowDays.hidden=group!=='history' || !['commits','active'].includes(base.id);
    series.hidden=!base.choices?.length;
    $('options').hidden=series.hidden && windowDays.hidden;
    const options=[base,...(base.choices||[])];
    const chart=options.find(c=>c.id===choice)||base;
    series.replaceChildren(...(series.hidden?[]:options.map(c=>new Option(c.label||c.tab,c.id))));
    series.value=chart.id;
    series.onchange=()=>show(base,series.value);
    $('title').textContent=chart.title;
    $('insight').textContent=chart.insight;
    const plot=$('chart');
    plot.replaceChildren();
    const data=$('table');
    data.open=false;
    data.hidden=!chart.rows.length;
    data.querySelector('div').replaceChildren();
    data.ontoggle=()=>{
      if (data.open && !data.querySelector('table')) figures(data.querySelector('div'),chart);
    };
    if (!chart.rows.length) plot.append(el('p','There are no matching figures for this chart.'));
    else if (chart.type==='rank') ranks(plot,chart.rows,chart.unit);
    else timeline(plot,chart);
  }

  function display(model) {
    status.textContent=model.notice||'';
    $('evidence')?.remove();
    $('compare-tools')?.remove();
    $('recent-actions')?.remove();
    $('ai-referrals-report')?.remove();
    $('old-web-report')?.remove();
    $('tool-activity-report')?.remove();
    const results=$('results');
    for (const child of results.children) child.hidden=!model.charts;
    if (model.activity) {
      const panel=renderActivity(model.activity,activitySelection,catalog);
      if(!isBreakdown(filter.value))panel.querySelector('h4').after(recentRanking());
      results.append(panel);
    }
    if (model.ai) results.append(aiPanel(model.ai,true,aiFilters));
    if (model.oldWeb) results.append(renderOldWeb(model.oldWeb));
    if (model.evidence) {
      const panel=renderEvidence(model.evidence,catalog);
      panel.append(savedRankings);
      results.append(panel);
      if (model.charts) {
        const jump=button('Compare tools and crawlers ↓',()=>{
          panel.focus({preventScroll:true});
          panel.scrollIntoView({block:'start'});
        });
        jump.id='dd-compare-tools';
        jump.setAttribute('aria-controls',panel.id);
        $('shuffle').before(jump);
        if(!isBreakdown(model.mode))$('shuffle').before(recentRanking());
      }
    }
    if (!model.charts) {
      results.hidden=false;
      return;
    }
    $('metrics').replaceChildren(...model.metrics.map(([value,text])=>{
      const tile=el('div');
      tile.append(el('strong',number(value)),el('span',text));
      return tile;
    }));
    $('edition').textContent=model.period;
    $('source').textContent=model.source;
    $('tabs').replaceChildren(...model.charts.map(chart=>{
      const tab=button(chart.tab,()=>show(chart));
      tab.dataset.ddChart=chart.id;
      return tab;
    }));
    $('shuffle').onclick=()=>{
      const other=model.charts.filter(c=>c!==selected);
      show(other[Math.floor(Math.random()*other.length)]);
    };
    show(model.charts.find(c=>c.id===selected?.id) || model.charts[0],series.value);
    $('results').hidden=false;
  }

  async function load(fresh=false) {
    const serial=++request;
    pending?.abort();
    pending=new AbortController();
    const signal=AbortSignal.any([session.signal,pending.signal]);
    for (const b of groups) b.setAttribute('aria-pressed',String(b.dataset.ddGroup===group));
    websitePeriods();
    filter.hidden=group!=='website';
    period.hidden=!ranges.has(group);
    period.setAttribute('aria-label',(ranges.get(group)||'Website')+' date range');
    httpPeriod.hidden=group!=='http';
    browserPeriod.hidden=group!=='browser';
    const active=dailyView(group);
    $('budget-report').hidden=group!=='budget';
    refresh.hidden=active || group==='budget' || group==='catalogue';
    status.textContent='';
    refresh.disabled=false;
    if(active || group==='budget'){
      $('results').hidden=true;
      if(group==='budget')showBudget();
      return;
    }
    const current=saved.get(group);
    if (!fresh && current && !['http','browser'].includes(group) && (group!=='website'||((current.hours?current.hours+'h':String(current.days))===period.value && current.mode===filter.value)) &&
        (group!=='tool-activity'||current.activity.days===Number(period.value)) &&
        (group!=='ai-referrals'||current.ai.days===Number(period.value)) &&
        (group!=='old-web'||current.oldWeb.days===Number(period.value)) &&
        (group!=='history'||current.days===Number(windowDays.value))) return display(current);
    $('results').hidden=true;
    status.textContent=group==='github'?'Matching public repositories to the catalogue…':'Reading figures…';
    refresh.disabled=true;
    try {
      let model;
      if (group==='website') model=websiteModel(await getMetrics({...session,signal},period.value,filter.value));
      else if (group==='ai-referrals') {
        const {aiSources,from,through,days}=await getMetrics({...session,signal},period.value,'all');
        model={ai:{aiSources,from,through,days}};
      }
      else if (group==='tool-activity') {
        const days=Number(period.value);
        const report=await privateRequest('/admin/tool-activity?days='+days,{...session,signal});
        model={activity:activityReport(report,days)};
      }
      else if (group==='old-web') {
        const days=Number(period.value);
        const report=await privateRequest('/admin/old-web?days='+days,{...session,signal});
        model={oldWeb:await oldWebReport(report,days,signal)};
      }
      else if (group==='browser') {
        const range=recent(Number(browserPeriod.value));
        model=browserCharts(await readBrowser(range.start,range.end,session),range,catalog);
      }
      else if (group==='http') model=drawerHttp(await loadHttp(session,recent(Number(httpPeriod.value))),catalog);
      else if (group==='catalogue') model=catalogue(catalog);
      else if (group==='github') model=github(await loadPublicRepos(catalog,signal),new Date().toISOString().slice(0,10));
      else if (group==='history') {
        const input=(!fresh && history) || await loadHistory(session,signal);
        if (signal.aborted || serial!==request) return;
        model=historyModel(input,Number(windowDays.value));
        history=input;
      }
      if (signal.aborted || serial!==request) return;
      saved.set(group,model);
      status.textContent='';
      display(model);
    } catch (error) {
      if (session.signal.aborted) return;
      if ([401,403].includes(error.status)) return session.lock();
      if (signal.aborted || serial!==request) return;
      if (group==='history') { history=null; saved.delete(group); }
      if (group==='old-web' || group==='tool-activity') saved.delete(group);
      status.textContent=error.message || 'Figures are unavailable. Try refreshing.';
    } finally {
      if (!signal.aborted && serial===request) refresh.disabled=false;
    }
  }
  for (const b of groups) b.onclick=()=> {
    if (group===b.dataset.ddGroup) return;
    group=b.dataset.ddGroup;
    load();
  };
  window.addEventListener('hashchange',()=>{
    const requested=deepLinks.get(location.hash);
    if (requested && group!==requested) {
      group=requested;
      if (opened) load();
    }
  },{signal:session.signal});
  bindTraffic(filter,session.signal,()=>{
    if (group==='website' && opened) load();
  });
  period.onchange=()=>{
    if(!period.value.endsWith('h'))lastDaily=period.value;
    load();
  };
  httpPeriod.onchange=browserPeriod.onchange=()=>load();
  windowDays.onchange=()=>load();
  refresh.onclick=()=>load(true);
  function openDrawer() {
    if (!panel.open || opened || session.signal.aborted) return;
    opened=true;
    load();
  }
  panel.addEventListener('toggle',openDrawer,{signal:session.signal});
  // Fragment navigation may have expanded the drawer before sign-in finished.
  openDrawer();
  session.signal.addEventListener('abort',()=>{
    pending?.abort();
    saved.clear();
    history=null;
    selected=null;
    root.replaceChildren();
  },{once:true});
}
