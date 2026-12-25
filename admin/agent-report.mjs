import {filterHelp,filterLabel,isBreakdown,modeOf} from './traffic-filter.mjs';
import {isAutomationFamily} from './audience.mjs';

const grouped='Other products combined';
const n=value=>value.toLocaleString('en-CA');
const valid=value=>Number.isSafeInteger(value)&&value>=0;
const labelPattern=/^[A-Za-z][A-Za-z0-9._-]{0,39}(?:\/(?:0|[1-9]\d{0,2}))?$/;
const notes=new Map([
  ['Unknown','No browser description supplied'],
  ['Other','Software name unrecognised'],
  [grouped,'Outside the 100 largest labels']
]);

// Labels reflect what software reported. Never infer a bot verdict from the
// product list or substitute counts from the sitewide daily crawler names.
export function agentReport(metrics,mode=modeOf(metrics)) {
  if (!metrics || !filterLabel(mode) || mode!==modeOf(metrics) || !valid(metrics.totalViews) ||
      !Array.isArray(metrics.agents) || metrics.agents.length>101 ||
      typeof metrics.agentsBegan!=='string' || !Number.isFinite(Date.parse(metrics.agentsBegan))) return null;
  const seen=new Set(), rows=[];
  let measured=0;
  for (const row of metrics.agents) {
    if (!row || typeof row.label!=='string' || seen.has(row.label) || !valid(row.views) || !row.views ||
        (row.label===grouped ? rows.length!==100 : !labelPattern.test(row.label))) return null;
    seen.add(row.label);
    measured+=row.views;
    if (measured>metrics.totalViews) return null;
    rows.push({label:row.label,views:row.views});
  }
  if (rows.length>100 && !seen.has(grouped)) return null;
  return {rows,measured};
}

export function agentRows(rows,combine,search='') {
  const totals=new Map(), needle=search.trim().toLowerCase();
  for (const row of rows) {
    const label=combine?row.label.split('/')[0]:row.label;
    if (!row.label.toLowerCase().includes(needle)) continue;
    totals.set(label,(totals.get(label)||0)+row.views);
  }
  return [...totals].map(([label,views])=>({label,views})).sort((a,b)=>
    Number(a.label===grouped)-Number(b.label===grouped)||b.views-a.views||a.label.localeCompare(b.label,'en-CA'));
}

function el(tag,text,cls) {
  const node=document.createElement(tag);
  if (text)node.textContent=text;
  if (cls)node.className=cls;
  return node;
}

const outcomes=new Map([
  ['match','On list'],['outside','Outside list'],['unavailable','Unavailable'],['unsupported','Unsupported']
]);

// One outcome per reported crawler load. Only the first two outcomes used a
// source list. This series is independent of filtered traffic and software rows.
export function crawlerReport(rows) {
  if (!Array.isArray(rows))return null;
  const families=new Map();
  let reported=0,compared=0,matched=0;
  for(const r of rows) {
    if(!isAutomationFamily(r?.family) || !outcomes.has(r.status) || !valid(r.views) || !r.views) return null;
    const {family,status,views}=r;
    if (!families.has(family)) families.set(family,{family,total:0,match:0,outside:0,unavailable:0,unsupported:0});
    const item=families.get(family);
    if (item[status]) return null;
    item[status]=views;
    item.total+=views;
    reported+=views;
    if (status==='match'||status==='outside') compared+=views;
    if (status==='match') matched+=views;
  }
  if(!valid(reported))return null;
  return {reported,compared,matched,rows:[...families.values()].sort((a,b)=>
    b.total-a.total||a.family.localeCompare(b.family,'en-CA'))};
}

export function renderCrawlerRows(box,{reported,compared,matched,rows}) {
  const summary=el('p',null,'ua-verdict');
  summary.append(el('strong',compared ? n(matched)+' of '+n(compared)+' checked '+(compared===1?'load':'loads')+
    ' came from a listed address.' : 'No addresses could be checked.'),
    el('span',' Crawler claims · '+n(reported)+'. Unchecked · '+n(reported-compared)+'.'));
  const table=el('table',null,'ua-check-table');
  table.setAttribute('aria-label','Network check results by reported crawler name');
  const header=el('thead'),heading=el('tr'),body=el('tbody');
  for (const text of ['Crawler name','Loads',...outcomes.values()]) {
    const th=el('th',text);
    th.scope='col';
    heading.append(th);
  }
  header.append(heading);
  for(const r of rows) {
    const tr=el('tr'),th=el('th',r.family);
    th.scope='row';
    tr.append(th);
    for(const [key,text] of [['total','Loads'],...outcomes]) {
      const td=el('td',n(r[key]));
      td.setAttribute('data-heading',text);
      tr.append(td);
    }
    body.append(tr);
  }
  table.append(header,body);
  const guide=el('details');
  guide.append(el('summary','How to read the checks'),
    el('p','On list means the connection used an address published for that crawler. A match supports its claim but cannot establish who sent the request or why. Outside list means the address was absent. Lists can change, so this alone cannot prove impersonation.'),
    el('p','Unavailable means the counter lacked a usable address or current list. Unsupported means CoolCode has no check for that name.'),
    el('p','Cloudflare’s separate verified bot signal can recognise a bot without confirming the particular name it claims. We keep totals without saving the addresses.'));
  box.append(summary,table,guide);
}

const checkDate=value=>typeof value==='string' && Number.isFinite(Date.parse(value))
  ? new Date(value).toISOString().slice(0,16).replace('T',' ') : '';

// Only allowlisted family names, counts, scope and normalized dates leave
// this panel. Do not serialize API objects or mix in the main traffic filter.
export function crawlerCsv(metrics) {
  const report=crawlerReport(metrics.crawlerChecks);
  const began=checkDate(metrics.crawlerChecksBegan);
  if(!report?.reported || !began)return '';
  const lines=[['Crawler name','Loads',...outcomes.values(),'From UTC',
    metrics.hours?'Until UTC (exclusive)':'Through UTC date (inclusive)','Checks began UTC','Scope']];
  for(const row of report.rows)lines.push([row.family,row.total,...[...outcomes.keys()].map(key=>row[key]),
    checkDate(metrics.from),checkDate(metrics.through).slice(0,metrics.hours?16:10),began,'All recorded crawler claims across CoolCode']);
  return lines.map(line=>line.join(',')).join('\r\n')+'\r\n';
}

function listStatus(root,metrics) {
  const sources=metrics.crawlerSources;
  if(!Array.isArray(sources)||!sources.length||sources.length>80)return;
  const stamp=minute=>Number.isSafeInteger(minute)&&minute>=0&&minute<4e9?
    new Date(minute*60000).toISOString().slice(0,16).replace('T',' '):'—';
  const states=new Map([['direct','Publisher'],['reference','Publisher via Pages'],['retry','Retrying'],['pending','Awaiting first check']]);
  if(sources.some(r=>!r||typeof r.name!=='string'||!states.has(r.state)||!valid(r.ranges)||typeof r.ready!=='boolean'))return;
  const box=el('details',null,'ua-sources'),ready=sources.filter(r=>r.ready).length;
  box.append(el('summary',ready+' of '+sources.length+' network lists usable now · How detection changes'));
  box.append(el('p','The counter downloads known lists every six hours. It retries failures every 15 minutes and stops using a list after 24 hours. These are current checks, independent of your report dates. Times are UTC.'));
  const ul=el('ul');
  for(const r of [...sources].sort((a,b)=>Number(a.ready)-Number(b.ready)||a.name.localeCompare(b.name))){
    const line=el('li');
    line.append(el('b',r.name),el('span',r.ready?n(r.ranges)+' ranges':'Unavailable'),
      el('small',states.get(r.state)+' · Last download '+stamp(r.fetched)+' · Last attempt '+stamp(r.attempt)));
    ul.append(line);
  }
  box.append(ul,el('p','New crawler names need review. A new version number usually needs no change. The counter groups unfamiliar names with explicit versioned endings such as “ExampleCrawler/1.0” under Other crawler. It discards the full description. A bot that claims to be an ordinary browser may pass screening.'));
  const other=metrics.crawlerChecks?.find?.(r=>r.family==='Other crawler'&&r.status==='unsupported');
  if(other&&valid(other.views))box.append(el('p',n(other.views)+' loads were grouped under Other crawler in this period. Compare those counts with the incident archive before changing the rules.'));
  root.append(box);
}

function sitewideChecks(root,metrics,period) {
  const box=el('div',null,'ua-checks');
  const heading=el('div',null,'ua-heading');
  heading.append(el('h4','Crawler network checks'),el('span',['All recorded views',period].filter(Boolean).join(' · ')));
  box.append(heading,el('p','When software claims a crawler name, does its connection match the address list published for that crawler?'),
    el('p','Includes claims on site pages and tools, even those excluded by the traffic filter. Searching the user agent list does not change these counts.','ua-scope'));
  const report=crawlerReport(metrics.crawlerChecks);
  const began=checkDate(metrics.crawlerChecksBegan);
  if(!report || !began) {
    box.append(el('p','Network check data is unavailable. Earlier crawler names cannot be checked retroactively.'));
  } else {
    if (report.reported) {
      renderCrawlerRows(box,report);
      const download=el('button','Download crawler checks CSV');
      download.type='button';
      download.onclick=()=>{
        const file=new Blob(['\uFEFF',crawlerCsv(metrics)],{type:'text/csv;charset=utf-8'});
        const a=el('a');
        a.href=URL.createObjectURL(file);
        a.download='coolcode-crawler-checks-'+checkDate(metrics.through).slice(0,10)+'.csv';
        try { a.click(); } finally { setTimeout(()=>URL.revokeObjectURL(a.href),1000); }
      };
      box.append(download);
    } else box.append(el('p','No crawler claims were recorded by these checks during this period.'));
    box.append(el('small','Checks began '+began+' UTC. Earlier loads have no result.'));
  }
  listStatus(box,metrics);
  root.append(box);
}

function ranking(panel,{rows,measured}) {
  const controls=el('div',null,'ua-controls');
  const find=el('input'), search=el('label','Find software ');
  find.type='search';
  find.autocomplete='off';
  search.append(find);
  const box=el('input'), combine=el('label');
  box.type='checkbox';
  combine.append(box,el('span','Combine major versions'));
  const result=el('small'), list=el('ol',null,'ua-ranking');
  result.setAttribute('role','status');
  list.setAttribute('aria-label','Reported software and share of covered traffic');
  controls.append(search,combine);
  panel.append(controls,result,list);
  function draw(){
    const selected=agentRows(rows,box.checked,find.value);
    result.textContent=selected.length?'Shares use all '+n(measured)+' covered '+(measured===1?'load':'loads')+
      (find.value.trim()?', including labels outside this search.':'.'):'No matching software. Clear the search to see all labels.';
    list.replaceChildren();
    for (const {label,views} of selected) {
      const item=el('li'), name=el('span',label), bar=el('i');
      if(notes.has(label))name.append(el('small',notes.get(label)));
      const share=views/measured;
      const pct=share<.0005?'<0.1%':share<1&&share>.9995?'>99.9%':
        share.toLocaleString('en-CA',{style:'percent',maximumFractionDigits:1});
      bar.style.setProperty('--ua-share',share*100+'%');
      bar.setAttribute('aria-hidden','true');
      item.append(name,bar,el('strong',n(views)+' · '+pct));
      list.append(item);
    }
    list.scrollTop=0;
  }
  find.oninput=box.onchange=draw;
  draw();
}

export function renderAgents(root,metrics) {
  const mode=modeOf(metrics), report=agentReport(metrics);
  const panel=el('div',null,'agent-report'), header=el('div',null,'ua-heading');
  const period=metrics.hours?'Last '+metrics.hours+(metrics.hours===1?' hour':' hours'):
    metrics.days===1?'Today (UTC)':metrics.days?'Last '+metrics.days+' days':'';
  sitewideChecks(root,metrics,period);
  header.append(el('h4','User agents'),el('span',[filterLabel(mode),period].filter(Boolean).join(' · ')));
  panel.append(header,el('p','A user agent is how software describes itself. We keep the recognised name and major version when available, then discard the full description.'));
  const filter=el('p',isBreakdown(mode)?filterHelp.get(mode):mode==='all'?'“All recorded views” includes detected bots and refreshes.':
    'Choose “All recorded views” in the traffic filter to include detected bots. Automated browsers can still appear here.','ua-filter');
  panel.append(filter);
  if (!report) {
    panel.append(el('p',mode==='reloads'?'Separate software counts for refreshes are unavailable for this period. Older views may lack this breakdown.':
      'Software counts are unavailable for this report. Older views can have a bot flag even when the software name was never saved.'));
  } else {
    const began=new Date(metrics.agentsBegan).toISOString().slice(0,16).replace('T',' ');
    const unit=mode==='opens'?'open':'view';
    const coverage=el('p');
    coverage.append(el('strong',n(report.measured)+' of '+n(metrics.totalViews)+' site and tool '+unit+
      (metrics.totalViews===1?'':'s')+' covered. '));
    if(mode!=='reloads')coverage.append(el('span','Counting began '+began+' UTC.'));
    panel.append(coverage);
    if (report.measured) {
      ranking(panel,report);
      if (report.rows.length>100) panel.append(el('small','Only the 100 leading labels can be searched or combined. Remaining labels share a single count.'));
    } else panel.append(el('p','No software counts for this period and filter.'));
  }
  const info=el('details');
  info.append(el('summary','How can we detect a bot without keeping the full user agent?'),
    el('p','When a load arrives, the counter checks the user agent for crawler names, script libraries and automated browsers. The browser may also report WebDriver control, a sign that software is operating it. When available, Cloudflare can flag a verified bot.'),
    el('p','For example, Chrome/159 means the browser reported Chrome version 159. It can still be under automated control. Software can imitate names, and even a verified bot signal does not establish the exact operator.'));
  const footer=el('p','These counts cover all participating pages together. ');
  const link=el('a','See the incident archive');
  link.href='#incidents';
  footer.append(link,' for software recorded during specific bursts.');
  panel.append(info,footer);
  root.append(panel);
}
