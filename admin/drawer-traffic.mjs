import {productRows,combineEvidence,mergeMinutes,matchesName,breakdown,sectionNote,families} from './traffic-sections.mjs';
// The drawer can compare three independent series in the same time window.
// Retain only reviewed aggregates and public catalogue labels in its cache.
import {actionEstimates,weeklyAvailable,actionRank,signalScope,signalRank,weekNote,weekHeaders,burstScope,burstSorts,burstRows,burstHeaders,burstValues,actionHeaders,actionValues,actionExplanation,actionScope,actionCoverage,waitingForActions} from './action-reach.mjs';
import {isAutomationFamily} from './audience.mjs';
import {catalogueLink} from './tool-link.mjs';
import {wrappingChoice,burstLabels,rankingHelp,fieldButton,fieldHints,hintPrompt,burstComparison} from './ranking-help.mjs';
import {dailyMinutes,minuteSorts,minuteHeaders,minuteValues,minuteLabels,minuteNote} from './minute-rankings.mjs';
import {minutePulse,viewEstimates} from './tool-traffic.mjs';
import {number} from './drawer-model.mjs';
import {modeOf,isBreakdown,filterHelp} from './traffic-filter.mjs';

// These tools keep headline counts but skip diagnostic and interaction reports.
const privateTools=new Set(['noticeguide','pwncheck-kanon']);
const fields=['recorded','screened','flagged','known','opens','reloads','interactions','activeDays'];
const outcomes=new Map([['match','On list'],['outside','Outside list'],['unavailable','Unavailable'],
  ['unsupported','Unsupported'],['unchecked','Before checks']]);
const sorts=new Map([['opens','Filtered opens'],['actionIps',actionRank],['actionSignals',signalRank],['viewIps','Most unique IPs'],...burstSorts,['activeDays','Days with opens'],
  ['outsidePeak','Opens outside busiest day'],['interactions','First interactions'],
  ['recorded','All recorded views'],['clear','Unflagged views'],['flagged','Flagged automation'],['reloads','Unflagged refreshes'],
  ...minuteSorts,['claims','Crawler claims'],['match','Network matches']]);
const initialRank=new Map([['opens','opens'],['clear','clear'],['all','recorded'],['automation','flagged'],['reloads','reloads']]);
const count=n=>Number.isSafeInteger(n)&&n>=0;
const day=s=>typeof s==='string' && /^\d{4}-\d\d-\d\d$/.test(s) && Number.isFinite(Date.parse(s)) &&
  new Date(s).toISOString().slice(0,10)===s;
const date=s=>typeof s==='string'&&Number.isFinite(Date.parse(s))?new Date(s).toISOString().slice(0,16).replace('T',' '):'';
const order=(a,b)=>a.localeCompare(b,'en-CA');
const quantity=(n,term)=>number(n)+' '+term+(n===1?'':'s');

export function trafficEvidence(report,catalog) {
  if(!Array.isArray(report?.toolEvidence))return null;
  const rolling=report.hours!==undefined && report.days===undefined;
  let days=report.days;
  if(rolling){
    // A rolling 48-hour report can span three UTC dates. Exclude the
    // boundary minute when validating the number of distinct active days.
    const start=Date.parse(report.from),end=Date.parse(report.through);
    if(!count(report.hours)||!report.hours||report.hours>48||!date(report.from)||!date(report.through)||
       end-start!==report.hours*3600000||start%60000)return null;
    days=Math.ceil(end/86400000)-Math.floor(start/86400000);
  } else if (!day(report.from) || !day(report.through) || !count(days) || !days || days>365 ||
      Date.parse(report.through)-Date.parse(report.from)!==(days-1)*86400000) return null;
  const actions=actionEstimates(report),review=burstRows(report);
  const weekly=weeklyAvailable(report,actions);
  const dailyComparison=report.days>1 && !report.hours;
  const listings=new Map(catalog.filter(t=>t.access==='browser').map(t=>[t.id,t]));
  const tools=new Map();
  for(const item of report.toolEvidence) {
    const tool=item?.tool;
    if(!listings.has(tool) || tool==='site')continue;
    if(tools.has(tool) || !fields.every(k=>count(item[k])))return null;
    const {recorded,screened,known,opens,flagged,reloads,activeDays}=item;
    if(screened>recorded || known>screened || opens+reloads>known || opens+reloads+flagged>screened ||
        activeDays>Math.min(opens,days) || Boolean(activeDays)!==Boolean(opens))return null;
    const title=listings.get(tool).title||tool;
    const values=Object.fromEntries(fields.map(k=>[k,item[k]]));
    // Only screened loads can be classified. Unscreened history stays unknown.
    values.clear=screened ? screened-flagged : null;
    // Subtract exactly one peak date, even if several days tied. Older reports
    // cannot recover the peak from the active-day count alone.
    const peak=item.busiestDay;
    const validPeak=count(peak) && peak<=opens && (activeDays
      ? peak>=Math.ceil(opens/activeDays) && peak<=opens-activeDays+1 : peak===0);
    values.outsidePeak=dailyComparison && known && validPeak ? opens-peak : null;
    const detail=!privateTools.has(tool);
    if(!detail)values.interactions=0;
    tools.set(tool,{tool,title,...values,detail,signals:[]});
  }
  // Action time may be in this window while the page opened earlier.
  // In that case keep the action but withhold unrelated traffic estimates.
  if(actions)for(const [tool,values] of actions){
    if(!listings.has(tool))continue;
    if(!tools.has(tool))tools.set(tool,{tool,title:listings.get(tool).title||tool,
      ...Object.fromEntries(fields.map(k=>[k,0])),clear:null,outsidePeak:null,detail:true,signals:[]});
    Object.assign(tools.get(tool),values);
  }
  const selected=initialRank.get(modeOf(report));
  const samples=rolling||days===1?report.reach:days<=7?report.weekViews:null;
  for(const [tool,{measured,estimate}] of viewEstimates(samples)){
    const row=tools.get(tool);
    if(row?.detail&&measured<=row[selected])
      Object.assign(row,{viewIps:estimate,viewCovered:measured});
  }
  const declared=date(report.crawlerToolsBegan), checked=date(report.crawlerChecksBegan);
  let measured=Boolean(declared && declared.slice(0,10)<=report.through && Array.isArray(report.crawlerTools));
  if(measured) {
    const seen=new Set();
    for(const item of report.crawlerTools) {
      const tool=item?.tool;
      if(!listings.has(tool)||tool==='site')continue;
      const {family,status,views,days:claimDays}=item;
      if(!tools.get(tool)?.detail||!isAutomationFamily(family)||!outcomes.has(status)||
         !count(views)||!count(claimDays)||!claimDays||claimDays>Math.min(views,days)) {measured=false;break}
      const key=[tool,family,status].join('|');
      if(seen.has(key)){measured=false;break}
      seen.add(key);
      tools.get(tool).signals.push({family,status,views,days:claimDays});
    }
  }
  const rows=Array.from(tools.values()).filter(t=>t.recorded||t.interactions||t.actionSignals||t.actionOpens);
  const summaries=dailyMinutes(report);
  const maps=new Map((Array.isArray(report.breakdown)?report.breakdown:[]).map(item=>[item?.tool,item?.minutes]));
  function rollingSummary(row,minutes) {
    const pulse=minutePulse(minutes,row.opens,report);
    if(pulse)Object.assign(row,{activeMinutes:pulse.active,minutePeak:Math.max(...Object.values(minutes)),
      fiveViews:pulse.five,outsideFive:pulse.covered>5?row.opens-pulse.five:null});
  }
  for(const row of rows) {
    if(!row.detail||!row.opens||selected!=='opens')continue;
    if(rolling)rollingSummary(row,maps.get(row.tool));
    else {
      const sample=summaries.get(row.tool);
      if(sample&&sample.outsideFive+sample.fiveViews===row.opens)Object.assign(row,sample);
    }
  }
  if(review)for(const row of rows){
    const sample=review.get(row.tool);
    if(sample&&sample.kept+sample.held===row.opens)Object.assign(row,sample);
  }
  if(rows.some(t=>t.signals.reduce((n,r)=>n+r.views,0)>t.flagged))measured=false;
  if(!measured)for(const row of rows)row.signals=[];
  const grouped=productRows(rows,listings,'tool',parts=>{
    const product=combineEvidence(parts,selected);
    const active=parts.filter(r=>r.opens);
    if(rolling&&active.length>1&&active.every(r=>r.activeMinutes!=null))
      rollingSummary(product,mergeMinutes(active.map(r=>maps.get(r.tool))));
    return product;
  });
  const parents=families(listings);
  const sectionRows=parents.size ? rows.map(r=>parents.has(r.tool)?{...r,title:r.title+" · Main section"}:r) : null;
  return {rows:grouped,sectionRows,mode:modeOf(report),measured,declared,checked,hasPeak:rows.some(t=>t.outsidePeak!==null),
    minuteKeys:minuteSorts.map(([key])=>key).filter(key=>rows.some(r=>r[key]!=null)),
    hours:rolling?report.hours:null,from:rolling?date(report.from):report.from,through:rolling?date(report.through):report.through,
    hasViewIps:Array.isArray(samples),hasReview:rows.some(r=>r.kept!==undefined)||Boolean(days<=7&&modeOf(report)==='opens'&&Array.isArray(report.burstReview)),weeklyBegan:weekly?date(report.weeklyBegan):'',
    hasActionIps:Boolean(actions&&(rolling||days===1||weekly)),
    hasActions:Boolean(actions),actionBegan:actions?date(report.actionReachBegan):'',
    began:date(report.interactionsBegan),families:[...new Set(rows.flatMap(t=>t.signals.map(r=>r.family)))].sort(order)};
}

export function popularityRows(model,sort='opens',family='',query='') {
  const needle=query.trim().toLocaleLowerCase('en-CA');
  const rows=[];
  for(const t of model.rows){
    if(!matchesName(t,needle))continue;
    const signals=t.signals.filter(s=>!family||s.family===family)
      .sort((a,b)=>order(a.family,b.family)||order(a.status,b.status));
    if(family&&!signals.length)continue;
    const counts={claims:0,checked:0,match:0};
    for(const row of signals){
      counts.claims+=row.views;
      if(row.status==='match'||row.status==='outside')counts.checked+=row.views;
      if(row.status==='match')counts.match+=row.views;
    }
    rows.push({...t,signals,...counts});
  }
  const key=sorts.has(sort)?sort:'opens';
  const covered=t=>key==='flagged'?Number(t.screened>0):
    ['opens','activeDays','reloads'].includes(key)?Number(t.known>0):
    ['interactions','claims','match'].includes(key)?Number(t.detail):0;
  return rows.sort((a,b)=>(b[key]??-1)-(a[key]??-1) || covered(b)-covered(a) || b.activeDays-a.activeDays || b.opens-a.opens || order(a.title,b.title));
}

const percent=(m,n)=>m>0&&m/n<.0005?'<0.1%':m<n&&m/n>=.9995?'>99.9%':number(m*100/n)+'%';
function ratio({checked,match}) {
  return checked?number(match)+' of '+quantity(checked,'checked load')+' matched ('+percent(match,checked)+')':'None checked';
}

function csvCell(value) {
  if(typeof value==='number')return String(value);
  const text=String(value??'').replace(/[\p{Cc}\p{Zl}\p{Zp}]/gu,' ');
  return '"'+(/^[\s\p{Cf}]*[=+@-]/u.test(text.normalize('NFKC'))?"'":'')+text.replaceAll('"','""')+'"';
}
// Keep one line per tool in the popularity file. A second file lists the
// separate crawler outcomes, whose distinct day counts can overlap.
export function evidenceCsv(model,rows,family='',breakdown=false) {
  const scope=['From UTC',model.hours?'Until UTC (exclusive)':'Through UTC (including today)','Tool','Tool ID'];
  const head=breakdown?['Crawler','Outcome','Views','Distinct UTC days for this outcome','Crawler names by tool began UTC','Checks began UTC']:
    ['Recorded','Screened','Flagged automation','Navigation known','Filtered opens','Unflagged reloads','First interactions',
      'Days with filtered opens','Crawler selection','Claims','Checked','On list','Filtered opens began UTC','Crawler names by tool began UTC','Checks began UTC'];
  if(!breakdown&&model.hasActions)head.push(...actionHeaders.slice(model.hasActionIps?0:1));
  if(!breakdown&&model.weeklyBegan)head.push(...weekHeaders);
  if(!breakdown&&model.hasViewIps)head.push('View filter','Estimated unique IPs','Covered views');
  if(!breakdown&&model.hasReview)head.push(...burstHeaders);
  if(!breakdown&&model.minuteKeys.length)head.push(...minuteHeaders);
  if(!breakdown)head.push(sorts.get('outsidePeak'),sorts.get('clear'));
  const lines=[[...scope,...head]];
  for(const t of rows){
    const base=[model.from,model.through,t.title,t.tool];
    if(breakdown)for(const r of t.signals)lines.push([...base,r.family,outcomes.get(r.status),r.views,r.days,model.declared,model.checked]);
    else lines.push([...base,t.recorded,t.screened,t.screened?t.flagged:null,t.known,t.known?t.opens:null,
      t.known?t.reloads:null,model.began&&t.detail?t.interactions:null,t.known?t.activeDays:null,family||'All names',
      ...['claims','checked','match'].map(k=>model.measured&&t.detail?t[k]:null),model.began,model.declared,model.checked,
      ...(model.hasActions?actionValues(t,model.actionBegan).slice(model.hasActionIps?0:1):[]),
      ...(model.weeklyBegan?[t.weekCovered,model.weeklyBegan]:[]),...(model.hasViewIps?[model.mode,t.viewIps,t.viewCovered]:[]),
      ...(model.hasReview?burstValues(t):[]),...(model.minuteKeys.length?minuteValues(t):[]),t.outsidePeak,t.clear]);
  }
  return lines.map(line=>line.map(csvCell).join(',')).join('\r\n')+'\r\n';
}

function el(tag,text,cls) {
  const node=document.createElement(tag);
  if(text!==undefined)node.textContent=text;
  if(cls)node.className=cls;
  return node;
}
function button(text,action) {
  const node=el('button',text);
  node.type='button';
  node.onclick=action;
  return node;
}
// Unlike the main report, the drawer shows several traffic filters side by
// side. Define each one independently of the initially selected ranking.
export function evidenceHelp(model) {
  const {fields,sorts:common}=rankingHelp({hours:model.hours,screening:{mode:model.mode}},model);
  return {
    ...common, opens:filterHelp.get('opens'), clear:filterHelp.get('clear'),
    flagged:filterHelp.get('automation'), recorded:filterHelp.get('all'), reloads:filterHelp.get('reloads'),
    interactions:fields["First interactions"],viewIps:common.estimate,
    activeDays:"Number of separate UTC dates with at least one filtered open.",
    outsidePeak:"Filtered opens left after dropping one busiest UTC date, even when several dates tie.",
    activeMinutes:"Minutes with at least one filtered open. Each minute counts once.",
    fiveViews:"Most filtered opens in any five consecutive minutes.",
    minutePeak:"Highest number of filtered opens in one UTC minute.",
    outsideFive:"Filtered opens left after removing the busiest five consecutive minutes.",
    claims:"Flagged loads reporting a crawler name. The software supplies the name and can imitate another crawler.",
    match:"Crawler claims from an address on the named crawler’s published network list. A match supports the claim without proving its purpose.",
    bursts:fields["Outside suspicious bursts"],minutes:minuteNote,
    coverage:"Covered opens had an action counter. "+fields["First meaningful actions"]
  };
}

function evidenceCard(t,model,catalog,sort,hints) {
  const row=el('li'), heading=el('div',undefined,'dd-evidence-name');
  heading.append(catalogueLink({...catalog.get(t.tool), title:t.title},t.title));
  const stats=el('dl');
  const help=(title,key)=>fieldButton(title,hints[key]);
  function line(title,key,text,cls='') {
    const p=el('p',undefined,'dd-coverage '+cls);
    p.append(help(title,key),' · ',text);
    row.append(p);
    return p;
  }
  const second=sort==='reloads'?['Refreshes',t.known?t.reloads:null,'reloads']:
    sort==='clear'?['Unflagged views',t.clear,'clear']:
    model.hasActions && (sort==='actionSignals'||!model.hasActionIps)?['First meaningful actions',t.actionSignals??null,'actionSignals']:
    model.hasActionIps && sort!=='activeDays'?['IPs with a meaningful action',t.actionIps??null,'actionIps']:
    ['Days with opens',t.known?t.activeDays:null,'activeDays'];
  for(const [label,value,key] of [
    ['Filtered opens',t.known?t.opens:null,'opens'],second,
    ['First interactions',model.began&&t.detail?t.interactions:null,'interactions'],['Recorded views',t.recorded,'recorded'],
    ['Flagged',t.screened?t.flagged:null,'flagged'],['Crawler claims',model.measured&&t.detail?t.claims:null,'claims']
  ]) {
    const pair=el('div');
    const estimate=label==='IPs with a meaningful action';
    const title=el('dt');
    title.append(help(label,key));
    pair.append(title,el('dd',value===null?'—':(estimate&&value?'≈':'')+number(value)));
    stats.append(pair);
  }
  row.append(heading,stats);
  if(t.sections){
    const field=initialRank.get(model.mode)??'recorded';
    row.append(breakdown(t,catalog,field,sorts.get(field)));
  }
  if(model.hasActions) {
    if(model.hasActionIps&&second[2]!=='actionIps')
      line('IPs with a meaningful action','actionIps',t.actionIps==null?'—':t.actionIps?'≈'+number(t.actionIps):'0');
    line('Action coverage','coverage',t.actionOpens===undefined?'No meaningful action coverage.':
      quantity(t.actionOpens,'open')+' covered · '+quantity(t.actionSignals,'first meaningful action')+
      (t.weekCovered!==undefined&&t.weekCovered<t.actionSignals?' · '+number(t.weekCovered)+' actions with IP coverage':''));
  }
  if(model.hasViewIps)line('Estimated IPs for selected views','viewIps',(t.viewIps?'≈'+number(t.viewIps):'—')+
    (t.viewCovered?' · '+quantity(t.viewCovered,'view')+' covered':''));
  if(model.hasReview){
    const comparison=line('Outside suspicious bursts','bursts',t.kept===undefined?'Burst comparison unavailable.':'','dd-burst-counts');
    if(t.kept!==undefined){
      const [primary,...secondary]=burstLabels(t,sort);
      comparison.append(el('strong',primary),' · '+secondary.join(' · ')+' · '+quantity(t.held,'open')+' set aside');
    }
  }
  if(model.hasPeak)line(sorts.get('outsidePeak'),'outsidePeak',t.outsidePeak==null?'—':number(t.outsidePeak));
  if(model.minuteKeys.length) {
    const minutes=line('Minute counts','minutes',t.activeMinutes==null?'Minute counts unavailable.':'','dd-minute-counts');
    if(t.activeMinutes!=null) {
      const [primary,...secondary]=minuteLabels(t,sort);
      minutes.append(el('strong',primary),' · '+secondary.join(' · '));
    }
  }
  if(model.measured&&t.detail)line('Network matches','match',ratio(t));
  const more=el('details');
  const names=[...new Set(t.signals.map(s=>s.family))];
  more.append(el('summary',names.length ? names[0]+(names.length>1?' + '+number(names.length-1)+' more':'')+
    ' · '+ratio(t) : 'Check coverage and refreshes'));
  more.append(el('p',[
    number(t.screened)+' of '+number(t.recorded)+' screened for automation',
    t.clear!==null && sort!=='clear' && quantity(t.clear,'unflagged view'),
    number(t.known)+' with known navigation',
    t.known && sort!=='reloads' && quantity(t.reloads,'unflagged reload'),
    t.known && t.activeDays!=null && second[0]!=='Days with opens' && quantity(t.activeDays,'day')+' with opens'
  ].filter(Boolean).join(' · ')+'.'));
  if(!t.detail)more.append(el('p','For privacy, this tool skips interaction reports and crawler names.'));
  if(names.length) {
    const list=el('ul');
    for(const r of t.signals){
      const li=el('li');
      li.append(el('b',r.family),document.createTextNode(' · '+outcomes.get(r.status)+' · '+
        quantity(r.views,'load')+' on '+quantity(r.days,'UTC day')));
      list.append(li);
    }
    more.append(list,el('p','Each line counts distinct dates separately. The dates can overlap.'));
  }
  row.append(more);
  return row;
}

export function renderEvidence(model,catalog) {
  const panel=el('div',undefined,'dd-paper dd-evidence');
  panel.id='dd-evidence';
  panel.tabIndex=-1;
  panel.append(el('p',model.from+' to '+model.through+' UTC'+(model.hours?' · End exclusive':'')+' · Owner only','dd-kicker'),
    el('h4','Tool use and crawler visits'));
  if(model.hasActions)panel.append(el('p',actionExplanation),el('p',model.hasActionIps?actionScope:signalScope,'dd-coverage'));
  else if(model.hours)panel.append(el('p',isBreakdown(model.mode)?'Choose Filtered opens to see IPs with a meaningful action.':'IP estimates for meaningful actions are unavailable in this period.'));
  else panel.append(el('p','Look for filtered opens on several days. First interactions offer another clue, though automated browsers can also tap or press keys.'),
    el('p','The ranking starts with your traffic filter. Changing the ranking leaves the charts alone. Choose 7 days, 24 hours or 48 hours to compare IPs with a meaningful action where measured.','dd-coverage'));
  if(model.weeklyBegan)panel.append(el('p',weekNote(model.weeklyBegan),'dd-coverage'));
  if(model.minuteKeys.length)panel.append(el('p',minuteNote,'dd-coverage'));
  if(model.hasReview)panel.append(el('p',burstScope,'dd-coverage'));
  const selectors=el('div',undefined,'dd-evidence-controls');
  const picked=[];
  function select(title,options) {
    const label=el('label',title),node=el('select');
    for(const [key,text] of options)node.add(new Option(text,key));
    const choice=wrappingChoice(node);
    picked.push(choice);
    label.append(choice.box);
    selectors.append(label);
    return node;
  }
  const sort=select('Rank tools by',[...sorts].filter(([key])=>
    minuteSorts.some(([name])=>name===key)?model.minuteKeys.includes(key):
    key==='viewIps'?model.hasViewIps:key.startsWith('kept')?model.hasReview:key==='actionSignals'?model.hasActions:key==='actionIps'?model.hasActionIps:key==='outsidePeak'?model.hasPeak:model.measured||!['claims','match'].includes(key)));
  sort.value=model.hasActionIps?'actionIps':model.hasActions?'actionSignals':initialRank.get(model.mode)??'opens';
  const view=model.sectionRows?select('Group counts by',[['tools','Tool totals'],['sections','Individual sections']]):null;
  if(view){
    panel.append(el('p',sectionNote,'dd-coverage'));
    view.onchange=()=>draw();
  }
  const family=select('Crawler name',[['','All names'],...model.families.map(name=>[name,name])]);
  family.disabled=!model.families.length;
  const label=el('label','Find a tool'),query=el('input');
  query.type='search';
  query.autocomplete='off';
  label.append(query);selectors.append(label);
  const hints=evidenceHelp(model);
  const hint=el('p',undefined,'dd-rank-hint');
  hint.id='dd-rank-hint';
  hint.setAttribute('aria-live','polite');
  sort.setAttribute('aria-describedby',hint.id);
  const status=el('p',undefined,'dd-evidence-summary');
  status.setAttribute('role','status');
  const listings=new Map(catalog.map(t=>[t.id,t]));
  const list=el('ol'),actions=el('div',undefined,'dd-actions');
  let page=0,rows=[];
  const size=6;
  function download(detail) {
    const csv=evidenceCsv(model,rows,family.value,detail);
    const link=el('a');
    link.download='coolcode-'+(detail?'crawler-outcomes':'popularity')+'-'+(model.from+'-'+model.through).replaceAll(' ','T').replaceAll(':','')+'.csv';
    link.href=URL.createObjectURL(new Blob(['\uFEFF',csv],{type:'text/csv;charset=utf-8'}));
    try{link.click()}finally{setTimeout(()=>URL.revokeObjectURL(link.href),1000)}
  }
  const prev=button('Previous',()=>draw(page-1)),next=button('Next',()=>draw(page+1));
  const summary=button('Tool totals CSV',()=>download(false)),details=button('Crawler details CSV',()=>download(true));
  actions.append(prev,next,summary,details);
  function draw(index=0) {
    for(const choice of picked)choice.update();
    if(hint.textContent!==hints[sort.value])hint.textContent=hints[sort.value];
    page=index;
    const bySection=view?.value==='sections';
    const scope=bySection?{...model,rows:model.sectionRows}:model;
    rows=popularityRows(scope,sort.value,family.value,query.value);
    summary.textContent=bySection?'Section totals CSV':'Tool totals CSV';
    const batch=rows.slice(page*size,page*size+size);
    const totals=rows.reduce((out,t)=>{for(const k of Object.keys(out))out[k]+=t[k];return out},{claims:0,checked:0,match:0});
    const range=page*size;
    status.textContent=rows.length?(rows.length>size?'Showing '+number(range+1)+'–'+number(range+batch.length)+' of ':'')+quantity(rows.length,bySection?'section':'tool')+
      ' · Ranked by '+sorts.get(sort.value).toLowerCase()+
      (model.measured?' · '+quantity(totals.claims,'crawler claim')+' · '+ratio(totals):''):'No tools match this selection.';
    list.start=range+1;
    list.replaceChildren(...batch.map(t=>evidenceCard(t,model,listings,sort.value,hints)));
    prev.hidden=next.hidden=rows.length<=size;
    prev.disabled=!page;
    next.disabled=range+size>=rows.length;
    summary.disabled=!rows.length;
    details.disabled=!totals.claims;
  }
  sort.onchange=family.onchange=query.oninput=()=>draw();
  const help=el('details');
  help.append(el('summary','How to compare the columns'),
    el('p','The list covers current browser tools. Picking a crawler shows the tools where it was reported and narrows only the claim and check totals. Both CSV files cover every matching tool, including later pages.'),
    el('p','Unflagged views are the screened views left after excluding detected automation. They can include refreshes and loads with unknown navigation. Older views without screening appear only in the recorded total.'),
    el('p','Filtered opens exclude detected automation, reloads and unknown navigation. Days with opens count separate UTC dates with at least one filtered open. Several readers can share a date. The first press on a visible page within 30 minutes can include starting a swipe or pressing Tab. We count it when it happens, even if the open was yesterday. Equal totals cannot tell us that every open led to a press.'),
    el('p','Flagged includes other signals such as browser automation. The crawler name comes from software and can be imitated. A matching network supports the claim without proving the sender or purpose. Only on-list and outside-list results enter the percentage. Unavailable means the address or list could not be used. Unsupported means we have no list for that name.'),
    el('p','A dash means no measurement for that column. Open a row to see how much of its history had screening and navigation data. Zero means no reports in the measured portion. Today is still in progress.'));
  if(model.hasActions)help.append(el('p',actionCoverage+' One person can use several addresses. Avoid adding IP estimates across tools.'));
  if(model.hasPeak)help.append(el('p','Opens outside busiest day shows how many filtered opens remain after dropping each tool’s busiest UTC date. A low count can point to a single spike. If dates tie, we drop just one.'));
  const coverage=el('p',[
    model.actionBegan?'Meaningful action counting began '+model.actionBegan+' UTC.':model.hasActions?waitingForActions:'',
    model.began?'Open and interaction counting began '+model.began+' UTC.':'Open and interaction start time unavailable.',
    model.measured?'Crawler names by tool began '+model.declared+' UTC.':'Crawler breakdown unavailable for this period.',
    model.checked?'Network checks began '+model.checked+' UTC.':''
  ].filter(Boolean).join(' '),'dd-coverage');
  panel.append(coverage,selectors,hint,status,el('p',(model.hasReview?burstComparison+' ':'')+hintPrompt,'dd-coverage'),list,actions,help);
  draw();
  fieldHints(panel);
  return panel;
}
