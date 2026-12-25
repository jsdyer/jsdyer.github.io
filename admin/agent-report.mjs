import {filterLabel,modeOf} from './traffic-filter.mjs';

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
  header.append(el('h4','User agents'),el('span',[filterLabel(mode),period].filter(Boolean).join(' · ')));
  panel.append(header,el('p','A user agent is how software describes itself. We keep the recognised name and major version when available, then discard the full description.'));
  const filter=el('p',mode==='all'?'“All recorded views” includes detected bots and refreshes.':
    'Choose “All recorded views” in the traffic filter to include detected bots. Automated browsers can still appear here.','ua-filter');
  panel.append(filter);
  if (!report) {
    panel.append(el('p','Software counts are unavailable for this report. Older views can have a bot flag even when the software name was never saved.'));
  } else {
    const began=new Date(metrics.agentsBegan).toISOString().slice(0,16).replace('T',' ');
    const unit=mode==='opens'?'open':'view';
    const coverage=el('p');
    coverage.append(el('strong',n(report.measured)+' of '+n(metrics.totalViews)+' site and tool '+unit+
      (metrics.totalViews===1?'':'s')+' covered. '),el('span','Counting began '+began+' UTC.'));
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
