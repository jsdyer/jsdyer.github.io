// Owner-only aggregates. The report controls operate on the response in memory.
import {number} from './drawer-model.mjs';

const reports=['Most used features','Tool breakdown','Completion rates','Popular selections','Hidden gems'];
const validDate=s=>typeof s==='string' && /^\d{4}-\d\d-\d\d$/.test(s) &&
  Number.isFinite(Date.parse(s)) && new Date(s).toISOString().slice(0,10)===s;
const count=n=>Number.isSafeInteger(n) && n>=0;
const text=x=>typeof x==='string' && x.trim().length>0;
const alpha=(a,b)=>a.localeCompare(b,'en-CA');
const ranked=(a,b)=>b.count-a.count || alpha(a.label,b.label);
const qty=(n,label)=>number(n)+' '+label+(n===1?'':'s');
const percent=ratio=>number(100*ratio)+'%';
function check(condition) {
  if (!condition) throw Error('The Tool Activity report did not match the requested dates or format. Try refreshing.');
}
function rows(data,read) {
  check(Array.isArray(data));
  const ids=new Set();
  return data.map(row=>{
    check(row && text(row.id) && !ids.has(row.id));
    ids.add(row.id);
    return read(row);
  });
}

export function activityReport(data,days) {
  check(data && [7,30,90,365].includes(days) && data.days===days);
  const {from,through,availableFrom}=data;
  check(validDate(from) && validDate(through) && Date.parse(through)-Date.parse(from)===(days-1)*86400000);
  check(availableFrom===null || (validDate(availableFrom) && availableFrom<=through));
  const tools=rows(data.tools,t=>{
    check(text(t.title) && count(t.opens) && count(t.uses));
    const features=rows(t.features,f=>{
      check(text(f.label) && count(f.count));
      const choices=rows(f.choices,c=>{
        check(text(c.label) && count(c.count));
        return {id:c.id,label:c.label,count:c.count};
      }).sort(ranked);
      return {id:f.id,label:f.label,count:f.count,finishes:f.finishes??null,choices};
    }).sort(ranked);
    for (const f of features) {
      if (f.finishes!==null) check(features.some(start=>start.id===f.finishes && start.finishes===null));
    }
    return {id:t.id,title:t.title,opens:t.opens,uses:t.uses,features};
  }).sort((a,b)=>alpha(a.title,b.title));
  const series=data.questions,questions=[];
  if(series&&Array.isArray(series.rows)){
    check(series.began===null||validDate(series.began)&&series.began<=through);
    const valid=id=>typeof id==='string' && /^[a-z0-9]+(?:-[a-z0-9]+)*$/.test(id);
    for(const {tool,target,shown,followed} of series.rows){
      check(valid(tool)&&valid(target)&&tool!==target&&count(shown)&&count(followed));
      questions.push({tool,target,shown,followed});
    }
    return {from,through,availableFrom,days,tools,questions,questionsBegan:series.began};
  }
  return {from,through,availableFrom,days,tools};
}

// Starts and finishes can straddle UTC dates. Keep the counts even when
// the selected period cannot support a meaningful percentage.
export function share(n,total) {
  return total>0 && n<=total ? n/total : null;
}
export function completions(tools) {
  return tools.flatMap(t=>t.features.filter(f=>f.finishes).map(f=>{
    const start=t.features.find(s=>s.id===f.finishes);
    return {title:t.title,label:start.label+' → '+f.label,starts:start.count,ends:f.count,rate:share(f.count,start.count)};
  })).sort((a,b)=>b.starts-a.starts || alpha(a.title,b.title) || alpha(a.label,b.label));
}

export function gems(tools) {
  const eligible=tools.filter(t=>t.opens>=5 && t.uses<=t.opens).sort((a,b)=>a.opens-b.opens);
  if (eligible.length<2) return {median:null,items:[]};
  const mid=Math.floor(eligible.length/2);
  const median=(eligible[mid].opens+eligible[Math.floor((eligible.length-1)/2)].opens)/2;
  const items=eligible.filter(t=>t.opens<median && t.uses/t.opens>=.5)
    .sort((a,b)=>b.uses/b.opens-a.uses/a.opens || b.opens-a.opens || alpha(a.title,b.title));
  return {median,items};
}

function el(tag,label,cls) {
  const node=document.createElement(tag);
  if (label!==undefined) node.textContent=label;
  if (cls) node.className=cls;
  return node;
}
const note=label=>el('p',label,'ta-note');
function bar(ratio) {
  const node=el('span','','dd-bar');
  node.style.setProperty('--fill',percent(ratio));
  node.setAttribute('aria-hidden','true');
  return node;
}
function field(title,options,chosen) {
  const label=el('label',title);
  const select=el('select');
  for (const [key,name] of options) select.add(new Option(name,key));
  if (options.some(([key])=>key===chosen)) select.value=chosen;
  label.append(select);
  return {label,select};
}
function ranking(title,items,empty) {
  if (!items.length) return note(empty);
  const node=el('div');
  const list=el('ol',undefined,'dd-ranks');
  list.setAttribute('aria-label',title);
  const size=10;
  let page=0;
  const actions=el('div',undefined,'dd-actions');
  const prev=el('button','Previous'),next=el('button','Next');
  prev.type=next.type='button';
  const status=el('span');
  status.setAttribute('role','status');
  function draw() {
    const start=page*size, visible=items.slice(start,start+size);
    list.start=start+1;
    list.replaceChildren();
    for (const item of visible) {
      const row=el('li'),label=el('span',item.label);
      if (item.title) label.prepend(el('small',item.title));
      row.append(label,bar(item.count/Math.max(1,items[0].count)),el('strong',number(item.count)));
      list.append(row);
    }
    prev.disabled=!page;
    next.disabled=start+size>=items.length;
    status.textContent=number(start+1)+'–'+number(start+visible.length)+' of '+number(items.length);
  }
  prev.onclick=()=>{page--; draw();};
  next.onclick=()=>{page++; draw();};
  actions.append(prev,status,next);
  actions.hidden=items.length<=size;
  node.append(list,actions);
  draw();
  return node;
}

function toolCard(t,expand) {
  const box=el('div',undefined,'ta-card');
  const ratio=share(t.uses,t.opens);
  box.append(el('h6',t.title),el('strong',ratio===null?'No rate':percent(ratio)),
    note(qty(t.uses,'active load')+' · '+qty(t.opens,'filtered open')));
  if (ratio!==null) box.append(bar(ratio));
  if (expand) {
    const details=el('details');
    details.append(el('summary',qty(t.features.length,'feature')),
      ranking(t.title+' features',t.features,'No features configured.'));
    box.append(details);
  } else {
    const top=t.features[0];
    if (top?.count) box.append(note('Leading feature · '+top.label+' ('+number(top.count)+')'));
  }
  return box;
}
function cards(container,items) {
  const grid=el('div',undefined,'ta-grid');
  grid.append(...items);
  container.append(grid);
}
function choices(container,features,state) {
  const groups=features.filter(f=>f.choices.length)
    .sort((a,b)=>alpha(a.title,b.title)||alpha(a.label,b.label));
  if (!groups.length) return container.append(note('No preset choices recorded for this selection.'));
  const options=groups.map(f=>[f.key,f.title+' · '+f.label]);
  const {label,select}=field('Compare choices within',options,state.field);
  const body=el('div');
  function show() {
    state.field=select.value;
    const f=groups[select.selectedIndex];
    body.replaceChildren(el('h6',f.title+' · '+f.label),
      note(qty(f.choices.length,'option')+' selected. Each different choice counts once per page load.'),
      ranking('Selected options',f.choices));
  }
  select.onchange=show;
  container.append(label,body);
  show();
}

export function renderActivity(model,state={},catalog=[]) {
  const available=model.questions?[...reports,'Related questions']:reports;
  const {tools,from,through,availableFrom}=model;
  const panel=el('div',undefined,'dd-paper');
  panel.id='dd-tool-activity-report';
  const coverage=availableFrom ? 'First data from '+availableFrom+' UTC.'+
    (availableFrom>from?' Earlier dates have no coverage.':'') : 'Waiting for the first activity data.';
  panel.append(el('p',from+' to '+through+' UTC · Today is partial','dd-kicker'),
    el('h4','Tool Activity'),note(coverage+' One active load means at least one feature was used. Actions add no pageviews.'));
  const nav=el('div',undefined,'dd-switch');
  nav.setAttribute('role','group');
  nav.setAttribute('aria-label','Activity reports');
  const {label,select}=field('Filter by tool',[['','All tools'],...tools.map(t=>[t.id,t.title])],state.tool);
  const summary=el('dl',undefined,'ta-summary');
  const content=el('div',undefined,'ta-content');
  content.id='dd-activity-content';
  const heading=el('h5');
  heading.setAttribute('role','status');
  const notes=el('details',undefined,'dd-notes');
  notes.append(el('summary','Sources and counting rules'),
    el('p','This report includes only opens with the new activity counter, so totals can differ from Website. Filtered opens exclude detected automation, reloads and unknown navigation. Reading alone may be useful too.'),
    el('p','Each action counts at most once on a page load. One load can include several different actions. Only predefined choices are ranked. No typed searches, financial amounts or personal activity histories appear here.'),
    el('p','The report compares daily totals, without matching people or sessions. An action may arrive after its open or start falls outside the selected dates. Missing counts and small samples can distort rates. Rates above 100% or with no denominator are withheld.'));
  panel.append(nav,label,summary,heading,content,notes);
  for (const title of available) {
    const b=el('button',title);
    b.type='button';
    b.setAttribute('aria-controls',content.id);
    b.onclick=()=>show(title);
    nav.append(b);
  }
  function show(title) {
    state.report=title;
    state.tool=select.value;
    for (const b of nav.children) b.setAttribute('aria-pressed',String(b.textContent===title));
    label.hidden=title==='Hidden gems'||title==='Related questions';
    if(title==='Related questions'){
      const titles=new Map(catalog.map(t=>[t.id,t.title]));
      const shown=model.questions.reduce((s,r)=>s+r.shown,0);
      const clicks=model.questions.reduce((s,r)=>s+r.followed,0);
      heading.textContent='Related questions · All tools';
      summary.replaceChildren();
      const rate=share(clicks,shown);
      for(const [term,value] of [['Shown',number(shown)],['Link clicks',number(clicks)],['Click rate',rate===null?'—':percent(rate)]]){
        const box=el('div');
        box.append(el('dt',term),el('dd',value));
        summary.append(box);
      }
      const items=model.questions.map(r=>({
        title:(titles.get(r.tool)||r.tool)+' → '+(titles.get(r.target)||r.target),
        label:number(r.shown)+' shown'+(share(r.followed,r.shown)===null?'':' · '+percent(r.followed/r.shown)+' clicked'),count:r.followed}));
      content.replaceChildren(note((model.questionsBegan?'First report on '+model.questionsBegan+' UTC. ':'')+
        'A question counts once when at least half is visible or its link is activated. Clicks add no pageviews or meaningful actions. The destination counts its own open. These totals cannot tell us what the same person did next.'),
        ranking(title,items,'No questions recorded for these dates.'));
      return;
    }
    const shown=tools.filter(t=>label.hidden || !state.tool || t.id===state.tool);
    const features=shown.flatMap(t=>t.features.map(f=>({...f,title:t.title,key:t.id+'/'+f.id})));
    const used=features.filter(f=>f.count>0).sort(ranked);
    heading.textContent=title+(label.hidden?' · All tools':state.tool?' · '+shown[0].title:'');
    summary.replaceChildren();
    for (const [term,n] of [['Filtered opens',shown.reduce((v,t)=>v+t.opens,0)],
      ['Active loads',shown.reduce((v,t)=>v+t.uses,0)],['Features used',used.length]]) {
      const box=el('div');
      box.append(el('dt',term),el('dd',number(n)));
      summary.append(box);
    }
    content.replaceChildren();
    if (title==='Most used features') {
      content.append(note('Page loads with each action. A single page can contribute to several rows.'),
        ranking(title,used,'No feature uses recorded yet. Try a longer date range or a different tool.'));
    } else if (title==='Tool breakdown') {
      content.append(note('Active loads as a share of filtered opens. Expand any tool to see every supported action.'));
      cards(content,[...shown].sort((a,b)=>b.uses-a.uses || b.opens-a.opens).map(t=>toolCard(t,true)));
    } else if (title==='Completion rates') {
      const pairs=completions(shown);
      if (!pairs.length) return content.append(note('No paired activities for this selection.'));
      content.append(note('Finishes divided by starts in this period. These are aggregate estimates. A few starts can move the rate sharply.'));
      cards(content,pairs.map(p=>{
        const box=el('div',undefined,'ta-card');
        const rate=p.rate!==null ? percent(p.rate) : (p.starts || p.ends ? 'No rate' : 'No starts');
        box.append(el('small',p.title),el('h6',p.label),el('strong',rate),
          note(number(p.ends)+' finished · '+number(p.starts)+' started'));
        if (p.rate!==null) box.append(bar(p.rate));
        return box;
      }));
    } else if (title==='Popular selections') {
      choices(content,features,state);
    } else {
      const {median,items}=gems(tools);
      content.append(note('Tools with fewer opens than the median and at least half as many active loads as opens. Only tools with five or more filtered opens and a valid rate enter the comparison. Small samples can change quickly.'));
      if (median===null) return content.append(note('Waiting for at least two qualifying tools.'));
      content.append(note('Median · '+number(median)+' filtered opens'));
      if (!items.length) return content.append(note('No tools meet both conditions in this period.'));
      cards(content,items.map(t=>toolCard(t,false)));
    }
  }
  select.onchange=()=>show(state.report);
  show(available.includes(state.report)?state.report:reports[0]);
  return panel;
}
