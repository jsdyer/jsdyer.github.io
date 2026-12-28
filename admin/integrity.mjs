import {catalogueLink,verificationLink,measuredFeatures} from './tool-link.mjs';
import {elapsed} from './report-time.mjs';

const dateOK = value => typeof value==='string' && Number.isFinite(Date.parse(value));
const text = value => typeof value==='string' && value.length>0;
const when = value => new Date(value).toISOString().slice(0,16).replace('T',' ')+' UTC';
const validPair = pair => Array.isArray(pair) && pair.length===2 && (pair[0]===null || text(pair[0])) &&
  (pair[1]===null || Number.isSafeInteger(pair[1]) && pair[1]>=0);
const reasons = xs => Array.isArray(xs) && xs.length && xs.every(text);
const modes = {local:'Local inputs',installed:'Installed tool',reference:'Reference',live:'Live lookups',mixed:'Mixed sources',snapshot:'Saved dataset'};
const runs = 'https://github.com/jsdyer/jsdyer.github.io/actions/workflows/service-monitor.yml';

function checkOK(c) {
  return c && text(c.label) && text(c.key) && text(c.url) && validPair(c.baseline) &&
    (c.scope===undefined || text(c.scope)) && (c.unit===undefined || text(c.unit)) && (!c.notice || text(c.notice)) &&
    (c.observed===null || validPair(c.observed)) && (c.issues===undefined
      ? c.observed && (c.undated || c.observed[0]) && (!c.unit || c.observed[1]!==null)
      : reasons(c.issues) && dateOK(c.since) && Number.isSafeInteger(c.runs) && c.runs>0);
}

// Never infer a good reading from a partial report or an old report format.
const stages={pass:'Passed',retry:'Passed on retry',load:'Page did not load',task:'Unexpected result',
  timeout:'Timed out',layout:'Content wider than screen',unavailable:'Browser unavailable'};

// A merger can land between the daily visitor run and the hourly integrity run.
// Only the site's registered, unambiguous sections may bridge those snapshots.
function registeredSections(catalog,measured) {
  const sections=new Map(),hosts=new Set(catalog.filter(t=>t.access==='browser').map(t=>t.id));
  const ids=new Set(catalog.map(t=>t.id));
  for(const t of measured) {
    if(!hosts.has(t.parent)||ids.has(t.id)||t.path||t.url!=='/'+t.parent+'/'+t.id+'/')continue;
    sections.set(t.id,sections.has(t.id)?null:t);
  }
  return sections;
}

function visitorChecks(report,ids,warnings,sections) {
  const saved=report.visitor_checks;
  if(saved===undefined)return null; // Older reports contain only the data checks.
  const invalid=()=>{
    warnings.push('Visitor checks are incomplete. Review the service run.');
    return null;
  };
  if(saved?.version!==1||!dateOK(saved.checked_at)||!saved.cases||typeof saved.cases!=='object'||
    Array.isArray(saved.cases)||!Number.isSafeInteger(saved.expected)||saved.expected<1||
    saved.expected!==Object.keys(saved.cases).length||saved.expected>ids.size+sections.size)return invalid();
  const checks=new Map(),byOwner=new Map();
  const age=Date.parse(report.checked_at)-Date.parse(saved.checked_at);
  const stale=age>30*3600000||age< -300000;
  let unavailable=0;
  for(const [id,row] of Object.entries(saved.cases)){
    const pair=row?.screens;
    const section=sections.get(id);
    const owner=ids.has(id)?id:section?.parent;
    if(!ids.has(owner)||!text(row?.task)||row.task.length>300||!pair||Object.keys(pair).length!==2||
      ![360,1280].every(w=>text(pair[w])&&Object.hasOwn(stages,pair[w])))return invalid();
    const missing=Object.values(pair).includes('unavailable');
    if(missing)unavailable++;
    const failed=Object.values(pair).some(v=>!['pass','retry','unavailable'].includes(v));
    const result={task:row.task,screens:pair,id,section,failed,missing,at:saved.checked_at,stale};
    checks.set(id,result);
    if(!byOwner.has(owner))byOwner.set(owner,[]);
    byOwner.get(owner).push(result);
  }
  // A runner outage is a single monitoring problem, not dozens of broken tools.
  if(unavailable)warnings.push('Browser unavailable for '+unavailable+' visitor checks. Review the service run.');
  if(stale)warnings.push('The saved visitor checks are overdue or have an invalid clock. Check the next service run.');
  return {checks,byOwner,at:saved.checked_at,stale,unavailable};
}

export function integrityData(report, catalog, measured=[]) {
  const data=report?.integrity;
  if(data?.version!==1 || !dateOK(data.checked_at) || data.checked_at!==report.checked_at ||
    !Array.isArray(data.tools) || !data.tools.length || data.tools.length>2000 ||
    typeof data.directory_warning!=='string' ||
    !Array.isArray(data.recovered) || !data.recovered.every(r=>text(r?.id)&&text(r.label)&&reasons(r.issues)&&dateOK(r.at)) ||
    !Array.isArray(data.changed_definitions) || !data.changed_definitions.every(r=>text(r?.id)&&text(r.label)))return null;
  const names=new Map(catalog.map(t=>[t.id,t])), seen=new Set(), keys=new Set();
  // A tool can have several workflows and several readings of one file.
  // Count it once. An older report may not identify scheduled tools.
  const scheduled=Array.isArray(report.rows) && report.rows.length &&
      report.rows.every(r=>Array.isArray(r?.tool_ids) && r.tool_ids.every(text))
    ? new Set(report.rows.flatMap(r=>r.tool_ids)) : null;
  const rows=[], warnings=[], active=[];
  const sections=registeredSections(catalog,measured);
  const visitors=visitorChecks(report,new Set(data.tools.map(row=>row?.id)),warnings,sections);
  for(const row of data.tools) {
    if(!text(row?.id)||seen.has(row.id)||!Array.isArray(row.checks)||!row.checks.every(checkOK)||
      row.directory!==undefined&&!text(row.directory))return null;
    if(row.reconciled!==undefined && (typeof row.reconciled!=='boolean'||(row.reconciled&&!row.checks.length)))return null;
    seen.add(row.id);
    // Only this known directory feature has a source check outside the
    // catalogue. Keep the destination local and reject arbitrary report paths.
    if(row.section!==undefined) {
      if(row.section!=='directory'||row.id!=='doctorcompass'||!row.checks.length)return null;
      const [guide]=measuredFeatures(catalog,[{id:'doctorcompass',parent:'directory',title:'Doctor Compass · Community Directory'}]);
      if(guide)names.set(guide.id,guide);
    }
    // Keep distinct historical readings visible under the original section ID.
    // A missing host or unrelated ID must still trigger a scope warning.
    const section=sections.get(row.id);
    if(section)names.set(row.id,section);
    const tool=names.get(row.id), title=tool?.title||row.id;
    for(const check of row.checks) {
      if(keys.has(check.key))return null;
      keys.add(check.key);
      if(check.issues)active.push(check.key+' '+check.issues.join(' '));
    }
    if(row.directory)active.push(row.id+' '+row.directory);
    const tasks=visitors?.byOwner.get(row.id)||[];
    const visitor=tasks.find(v=>v.failed)||tasks[0];
    for(const task of tasks)if(task.failed)active.push('visitor '+task.id+' '+task.screens[360]+' '+task.screens[1280]);
    const issues=row.checks.filter(c=>c.issues);
    const pending=!!row.checks.length&&!row.reconciled;
    const files=new Set(row.checks.map(c=>c.url));
    const covered=new Set(row.checks.filter(c=>c.scope).map(c=>c.url));
    const verificationTool=section?names.get(section.parent):tool;
    rows.push({...row,tool,title,verificationTool,issues,visitor,tasks,flagged:!!row.directory||!!issues.length||!!visitor?.failed,counts:row.checks.some(c=>c.unit),
      pending,scheduled:scheduled?.has(row.id),files:files.size,covered:covered.size,
      partial:!!covered.size&&row.checks.some(c=>!c.scope)});
  }
  if(keys.size!==data.expected_checks)return null;
  if(data.directory_warning)warnings.push(data.directory_warning);
  if(data.changed_definitions.length)warnings.push('Removed or redefined checks · '+data.changed_definitions.map(r=>r.id+' / '+r.label).join(', '));
  if(rows.length!==names.size||rows.some(r=>!r.tool))warnings.push('The directory and the saved report cover different tools. Check the latest deployment.');
  rows.sort((a,b)=>Number(b.flagged)-Number(a.flagged)||a.title.localeCompare(b.title,'en-CA'));
  return {checked_at:data.checked_at,rows,subjects:rows.some(r=>r.tool?.parent&&r.tool.parent!=='directory')?'tools, guides and sections':rows.some(r=>r.section)?'tools and guides':'tools',flagged:rows.filter(r=>r.flagged),active:[...active,...warnings],
    visitors,warnings,recovered:data.recovered,measured:rows.filter(r=>r.checks.length).length,
    counted:rows.filter(r=>r.counts).length,deep:rows.filter(r=>r.reconciled).length,
    pending:rows.filter(r=>r.pending).length,partial:rows.filter(r=>r.partial).length,
    scheduledPending:scheduled ? rows.filter(r=>r.pending&&r.scheduled).length : null};
}

export function integritySummary(data,now=Date.now()) {
  const age=now-Date.parse(data.checked_at), n=data.flagged.length;
  const warning=age>7200000?'Overdue · Last check '+elapsed(data.checked_at,now)+' ago. Current status unknown.':
    age< -300000?'The report time is in the future. Check the clock.':'';
  const names=data.flagged.slice(0,3).map(r=>r.title+' — '+(r.directory||r.issues[0]?.issues[0]||'Visitor check · '+r.visitor.task));
  const okay='No discrepancies found in the checks that ran.';
  return {level:warning?'review':n?'urgent':data.warnings.length?'review':'quiet',
    label:warning?'Unknown':n?n+' to review':data.warnings.length?'Check scope':'None flagged',
    text:[...data.warnings,...names,n>3?(n-3)+' more':'',!warning&&!data.active.length?okay:''].filter(Boolean).join('\n'),
    note:data.measured+' of '+data.rows.length+' '+data.subjects+' with data checks · '+when(data.checked_at),warning};
}

function node(tag,label) {
  const el=document.createElement(tag);
  if(label!==undefined)el.textContent=label;
  return el;
}
function link(label,url) {
  const a=node('a',label);
  a.href=url;
  if(!url.startsWith('#')) {a.rel='noopener noreferrer';a.target='_blank';}
  return a;
}
function display(pair,check) {
  if(!pair)return 'Reading unavailable';
  const [date,count]=pair;
  return [check.unit ? (count===null?'No count':count.toLocaleString('en-CA')+' '+check.unit) : '',
    date||(check.undated?'Fixed edition':'Date unavailable')].filter(Boolean).join(' · ');
}
function reading(...checks) {
  const li=node('li'), first=checks[0];
  if(first.issues) {
    li.dataset.flag='true';
    li.append(node('strong',first.issues.join(' · ')),node('small','First flagged '+when(first.since)+' · '+(first.runs===1?'First check':first.runs+' consecutive checks')));
  }
  for(const check of checks) {
    li.append(node('b',check.label));
    if(check.issues && check.baseline.some(x=>x!==null) && JSON.stringify(check.baseline)!==JSON.stringify(check.observed))
      li.append(node('div','Comparison · '+display(check.baseline,check)));
    if(!check.observed || check.observed[0] || check.undated || !check.notice)
      li.append(node('div','Latest · '+display(check.observed,check)));
    if(check.notice)li.append(node('div',check.notice));
  }
  if(first.scope)li.append(node('div','Import checks cover '+first.scope+'.'));
  if(/^https:\/\/(?:coolcode\.ca\/|raw\.githubusercontent\.com\/jsdyer\/)[\w./%-]+$/.test(first.url))
    li.append(link('Published file',first.url));
  if(/^https:\/\/coolcode\.ca\/[a-z0-9-]+\/(?:[\w-]+\/)*[\w.-]+\.json$/.test(first.index_url))
    li.append(' · ',link(first.index_url.endsWith('/index.json') ? 'Check the index' : 'Related data file',first.index_url));
  return li;
}
function toolCard(row) {
  const box=node('article');
  const title=node('h3');
  title.append(catalogueLink(row.tool,row.title));
  const imports=row.partial?(row.covered<row.files?'Import checks on '+row.covered+' of '+row.files+' monitored files':
    'Import checks on some fields in the same file'):
    row.reconciled?'Import checks':row.pending?'No import check':'';
  const what=[modes[row.mode],row.scheduled?'Scheduled':'',imports,row.counts?'Record counts':'',
    row.checks.some(c=>!c.undated)?'Dates':'',!row.checks.length?'Directory entry only':''].filter(Boolean);
  box.append(title,node('small',what.join(' · ')));
  if(!row.section) {
    const map=node('div');map.append(verificationLink(row.verificationTool));box.append(map);
  }
  if(row.directory)box.append(node('strong',row.directory),node('p','Compare the published directory with the latest Pages deployment.'));
  for(const {task,screens,at,stale,failed,missing,section,id} of row.tasks) {
    const item=node('li'), list=node('ul');
    if(failed||missing||stale)item.dataset.flag='true';
    if(section&&id!==row.id)item.append(catalogueLink(section,id),' · ');
    item.append(node('b','Visitor check · '+when(at)),node('p',task),
      node('span','Phone (360 px) · '+stages[screens[360]]+' / Desktop (1280 px) · '+stages[screens[1280]]));
    if(stale)item.append(node('p','Last observation only. A new check is overdue.'));
    else if(failed)item.append(node('p','Open the tool and repeat the task. Check whether the controls, data or destination changed.'));
    list.append(item);box.append(list);
  }
  if(row.issues.length) {
    const ul=node('ul');
    // Two independent readings of one document can carry the same warning.
    // Keep both dates and counts visible without repeating the entire warning.
    const groups=new Map();
    for(const check of row.issues) {
      const key=JSON.stringify([check.url,check.issues,check.since,check.runs,check.scope]);
      if(!groups.has(key))groups.set(key,[]);
      groups.get(key).push(check);
    }
    for(const group of groups.values())ul.append(reading(...group));
    box.append(ul);
    const cause=row.issues.flatMap(c=>c.issues).join(' ');
    const action=/previously numeric readings/i.test(cause)?
      'Check for withdrawals or suppression in the source. Compare the same period and series in both editions. A blank is different from zero.':
      row.id==='datadrawer'?
      'Open the collection status and check the affected IDs against the last good archive. Review the collection run before accepting a shorter history.':
      row.id==='deviceledger'?
      'Compare each identifier source with the duplicate, unmatched and retained counts. An archived identifier can belong to an active licence.':
      row.id==='atipdecisions'?'Check for duplicate listings across pages. Compare missing decision IDs with the official final reports index.':
      row.id==='harbournow'&&/Source date could not be verified/.test(cause)?
      'The cruise schedule comes from Port Window. Check the same port there. This warning does not cover live vessel positions.':
      row.id==='portwindow'?'Compare the last verified date for each port with its latest attempt. A missing schedule cannot tell us how many ships will visit.':
      row.id==='carecompass'&&/Manitoba returned/.test(cause)?
      'Compare the province’s full search with the previous facility IDs before replacing the directory.':
      row.id==='strikewatch'?'Review the latest direct statements. A failed check or a change of wording cannot establish a service disruption.':
      /document refresh/i.test(cause)?'The list still includes the affected documents. Check which pages failed before relying on the saved editions.':
      /Source date could not be verified/.test(cause)?'A missing date leaves coverage unknown. Check the operator’s schedule before interpreting a zero.':
      row.issues.some(c=>!c.observed)?
      'Open the published file and check the last update. A failed read can leave the previous data online.':
      'Compare the source edition, fields and coverage. A change in scope can explain a difference.';
    const help=node('p',action);
    if(/^https:\/\/github\.com\/jsdyer\/[a-zA-Z0-9_.-]+$/.test(row.tool?.source))
      help.append(' ',link('View tool runs',row.tool.source+'/actions'));
    box.append(help);
  }
  const rest=row.checks.filter(c=>!c.issues);
  if(rest.length) {
    const details=node('details'), ul=node('ul');
    ul.append(...rest.map(check=>reading(check)));
    details.append(node('summary',rest.length===1?rest[0].label+' · '+display(rest[0].observed,rest[0]):'See '+rest.length+' other readings'),ul);
    box.append(details);
  }
  return box;
}

export function initializeIntegrity(session,catalog,notify,measured=[]) {
  const $=id=>document.getElementById(id);
  const panel=$('integrity-panel'), filter=$('integrity-filter'), search=$('integrity-find');
  const results=$('integrity-results'), status=$('integrity-status'), alert=$('integrity-alert');
  const reload=$('integrity-load'), listen=$('integrity-listen'), hint=$('integrity-hint');
  let data, last, listening=false, notice, loading, lastRead=0, limit=20;
  const filters={
    review:['Needs review',r=>r.flagged],visitors:['Tools with visitor checks',r=>!!r.visitor],deep:['Import checks',r=>r.reconciled],
    pending:['No import check',r=>r.pending], priority:['Scheduled without import checks',r=>r.pending&&r.scheduled],
    partial:['Partial import checks',r=>r.partial],
    totals:['Record counts',r=>r.counts],dates:['Dates only',r=>!r.counts&&!r.reconciled&&r.checks.length],
    gaps:['Directory only',r=>!r.checks.length],all:['All tools',()=>true]
  };
  for(const [key,[name]] of Object.entries(filters))filter.add(new Option(name,key));

  function summary() {
    if(!data)return;
    const info=integritySummary(data);
    const warnings=[info.warning,...data.warnings].filter(Boolean).join(' ');
    if(alert.textContent!==warnings)alert.textContent=warnings;
    const message=data.flagged.length+(data.flagged.length===1?' tool':' tools')+' flagged · Checked '+when(data.checked_at)+' ('+elapsed(data.checked_at)+' ago)';
    if(status.textContent!==message)status.textContent=message;
    signal(info.warning?['overdue']:data.active);
  }
  function signal(keys) {
    const fresh=keys.filter(key=>!last?.has(key));
    if(listening && last && fresh.length) {
      try {
        notice?.close();
        notice=new Notification('CoolCode data integrity',{body:'New checks need review. Open Admin for details.',tag:'coolcode-integrity'});
        notice.onclick=()=>{window.focus();location.hash='integrity';panel.open=true;};
      } catch { listening=false;hint.textContent='Desktop alerts unavailable. Review changes here.'; }
    }
    last=new Set(keys);
  }
  function render() {
    results.replaceChildren();
    if(!data)return;
    const query=search.value.trim().toLowerCase();
    const found=data.rows.filter(r=>filters[filter.value][1](r)&&[r.title,r.id,r.directory,...r.tasks.flatMap(t=>[t.id,t.section?.title,t.task]),...r.checks.flatMap(c=>[c.label,c.unit,c.notice,c.scope,c.issues])].join(' ').toLowerCase().includes(query));
    if(!found.length) {
      results.append(node('p',query||filter.value!=='review'?'No tools match this filter.':'No individual tools flagged in this report. Choose All tools to inspect coverage.'));
      return;
    }
    results.append(...found.slice(0,limit).map(toolCard));
    if(found.length>limit) {
      const more=node('button','Show more · '+(found.length-limit)+' remaining');
      more.type='button';
      more.onclick=()=>{const end=limit;limit+=20;render();const next=results.children[end];next.tabIndex=-1;next.focus();};
      results.append(more);
    }
  }
  function update(report) {
    lastRead=Date.now();
    let next=null;
    try {next=integrityData(report,catalog,measured);} catch { /* Malformed data stays unknown. */ }
    if(next && data && next.checked_at===data.checked_at && next.warnings.join()===data.warnings.join()){summary();return;}
    data=next;notify(data);
    const recovery=$('integrity-recovered');
    recovery.replaceChildren();
    $('integrity-coverage').replaceChildren();
    alert.textContent='';
    for(const opt of filter.options) {
      const [name,test]=filters[opt.value];
      opt.disabled=opt.value==='priority'&&data?.scheduledPending==null;
      if(opt.disabled&&filter.value==='priority')filter.value='pending';
      opt.textContent=name+(data?' ('+data.rows.filter(test).length+')':'');
    }
    if(!data) {
      status.textContent='Current integrity unknown. Load the report again or check the monitoring run.';
      signal(['unknown']);render();return;
    }
    summary();
    const coverage=$('integrity-coverage');
    coverage.append(node('span',data.measured+' of '+data.rows.length+' '+data.subjects+' have data checks. '+data.counted+
      ' include counts. '+(data.rows.length-data.measured)+' have directory checks only.'));
    if(data.visitors) {
      const {checks,at,stale}=data.visitors;
      const passed=[...checks.values()].filter(v=>!v.failed&&!v.missing).length;
      const button=node('button');
      button.className='visitor-results';
      button.type='button';
      button.append(node('b','Visitor checks · '+(stale?'Overdue':passed+' of '+checks.size+' passed on both screens')),
        node('span','Daily · '+when(at)+' · View phone and desktop results →'));
      button.onclick=()=>{filter.value='visitors';search.value='';reset();filter.focus();};
      coverage.append(button);
    }
    const choices=[['deep',data.deep,'With import checks'],['partial',data.partial,'Of those, partial'],
      ['pending',data.pending,'Without import checks']];
    for(const [value,count,label] of choices) {
      if(count===null)continue;
      const button=node('button');
      button.type='button';
      button.append(node('b',count),node('span',label));
      button.onclick=()=>{filter.value=value;search.value='';reset();filter.focus();};
      coverage.append(button);
    }
    if(data.scheduledPending) {
      const scheduled=node('button',data.scheduledPending+' scheduled tools without import checks');
      scheduled.type='button';
      scheduled.onclick=()=>{filter.value='priority';search.value='';reset();filter.focus();};
      coverage.append(scheduled);
    }
    coverage.append(node('span','Partial means some monitored files or fields lack an import check. Open a tool to see exactly what is tested.'));
    for(const old of data.recovered)recovery.append(node('li',when(old.at)+' · '+(catalog.find(t=>t.id===old.id)?.title||old.id)+' · '+old.label+' · '+old.issues.join(', ')));
    if(!data.recovered.length)recovery.append(node('li','No cleared flags recorded yet.'));
    render();
  }
  const reset=()=>{limit=20;render();};
  search.oninput=filter.onchange=reset;
  document.querySelector('[data-source="integrity"]')?.addEventListener('click',()=>{filter.value='review';search.value='';reset();});
  listen.hidden=!('Notification' in window);
  listen.onclick=async()=>{
    try {
      listening=!listening && await Notification.requestPermission()==='granted';
      if(session.signal.aborted)return;
      listen.textContent=listening?'Turn off tab alerts':'Alert me in this tab';
      hint.textContent=listening?'Desktop alerts are on while this Admin tab stays unlocked.':'Desktop alerts are off. The overview still updates.';
    } catch {hint.textContent='Desktop alerts unavailable in this browser.';}
  };
  function bind(load) {
    function read() {
      if(loading || session.signal.aborted)return;
      reload.disabled=true;
      loading=Promise.resolve().then(load).finally(()=>{loading=null;reload.disabled=false;});
    }
    reload.onclick=read;
    const tick=()=>{
      summary();
      if((listening || !document.hidden) && Date.now()-lastRead>=300000)read();
    };
    const timer=setInterval(tick,60000);
    document.addEventListener('visibilitychange',tick,{signal:session.signal});
    session.signal.addEventListener('abort',()=>{clearInterval(timer);notice?.close();},{once:true});
  }
  $('integrity-links').append(link('Monitoring runs',runs),' · ',link('Past data changes','#activity'),' · ',link('Delayed updates and older copies','#outcomes'));
  return {update,bind};
}
