import {catalogueLink} from './tool-link.mjs';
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
export function integrityData(report, catalog) {
  const data=report?.integrity;
  if(data?.version!==1 || !dateOK(data.checked_at) || data.checked_at!==report.checked_at ||
    !Array.isArray(data.tools) || !data.tools.length || data.tools.length>2000 ||
    typeof data.directory_warning!=='string' ||
    !Array.isArray(data.recovered) || !data.recovered.every(r=>text(r?.id)&&text(r.label)&&reasons(r.issues)&&dateOK(r.at)) ||
    !Array.isArray(data.changed_definitions) || !data.changed_definitions.every(r=>text(r?.id)&&text(r.label)))return null;
  const names=new Map(catalog.map(t=>[t.id,t])), seen=new Set(), keys=new Set();
  const rows=[], warnings=[], active=[];
  for(const row of data.tools) {
    if(!text(row?.id)||seen.has(row.id)||!Array.isArray(row.checks)||!row.checks.every(checkOK)||
      row.directory!==undefined&&!text(row.directory))return null;
    seen.add(row.id);
    const tool=names.get(row.id), title=tool?.title||row.id;
    for(const check of row.checks) {
      if(keys.has(check.key))return null;
      keys.add(check.key);
      if(check.issues)active.push(check.key+' '+check.issues.join(' '));
    }
    if(row.directory)active.push(row.id+' '+row.directory);
    const issues=row.checks.filter(c=>c.issues);
    rows.push({...row,tool,title,issues,flagged:!!row.directory||!!issues.length,counts:row.checks.some(c=>c.unit)});
  }
  if(keys.size!==data.expected_checks)return null;
  if(data.directory_warning)warnings.push(data.directory_warning);
  if(data.changed_definitions.length)warnings.push('Removed or redefined checks · '+data.changed_definitions.map(r=>r.id+' / '+r.label).join(', '));
  if(rows.length!==names.size||rows.some(r=>!r.tool))warnings.push('The directory and the saved report cover different tools. Check the latest deployment.');
  rows.sort((a,b)=>Number(b.flagged)-Number(a.flagged)||a.title.localeCompare(b.title,'en-CA'));
  return {checked_at:data.checked_at,rows,flagged:rows.filter(r=>r.flagged),active:[...active,...warnings],
    warnings,recovered:data.recovered,measured:rows.filter(r=>r.checks.length).length,
    counted:rows.filter(r=>r.counts).length,deep:rows.filter(r=>r.reconciled).length};
}

export function integritySummary(data,now=Date.now()) {
  const age=now-Date.parse(data.checked_at), n=data.flagged.length;
  const warning=age>7200000?'Overdue · Last check '+elapsed(data.checked_at,now)+' ago. Current status unknown.':
    age< -300000?'The report time is in the future. Check the clock.':'';
  const names=data.flagged.slice(0,3).map(r=>r.title+' — '+(r.directory||r.issues[0].issues[0]));
  const okay='No discrepancies found in the checks that ran.';
  return {level:warning?'review':n?'urgent':data.warnings.length?'review':'quiet',
    label:warning?'Unknown':n?n+' to review':data.warnings.length?'Check scope':'None flagged',
    text:[...data.warnings,...names,n>3?(n-3)+' more':'',!warning&&!data.active.length?okay:''].filter(Boolean).join('\n'),
    note:data.measured+' of '+data.rows.length+' tools with data checks · '+when(data.checked_at),warning};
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
function reading(check) {
  const li=node('li');
  li.append(node('b',check.label));
  if(check.issues) {
    li.dataset.flag='true';
    li.append(node('strong',check.issues.join(' · ')),node('small','First flagged '+when(check.since)+' · '+(check.runs===1?'First check':check.runs+' consecutive checks')));
    if(check.baseline.some(x=>x!==null) && JSON.stringify(check.baseline)!==JSON.stringify(check.observed))li.append(node('div','Comparison · '+display(check.baseline,check)));
  }
  if(!check.observed || check.observed[0] || check.undated || !check.notice)
    li.append(node('div','Latest · '+display(check.observed,check)));
  if(check.scope)li.append(node('div','Import checks cover '+check.scope+'.'));
  if(check.notice)li.append(node('div',check.notice));
  if(/^https:\/\/(?:coolcode\.ca\/|raw\.githubusercontent\.com\/jsdyer\/)[\w./%-]+$/.test(check.url))
    li.append(link('Published file',check.url));
  return li;
}
function toolCard(row) {
  const box=node('article');
  const title=node('h3');
  title.append(catalogueLink(row.tool,row.title));
  const what=[modes[row.mode],row.reconciled?'Import checks':'',row.counts?'Record counts':'',
    row.checks.some(c=>!c.undated)?'Dates':'',!row.checks.length?'Directory entry only':''].filter(Boolean);
  box.append(title,node('small',what.join(' · ')));
  if(row.directory)box.append(node('strong',row.directory),node('p','Compare the published directory with the latest Pages deployment.'));
  if(row.issues.length) {
    const ul=node('ul');
    ul.append(...row.issues.map(reading));
    box.append(ul);
    const cause=row.issues.flatMap(c=>c.issues).join(' ');
    const action=/previously numeric readings/i.test(cause)?
      'Check for withdrawals or suppression in the source. Compare the same period and series in both editions. A blank is different from zero.':
      row.id==='datadrawer'?
      'Open the collection status and check the affected IDs against the last good archive. Review the collection run before accepting a shorter history.':
      row.id==='deviceledger'?
      'Compare each identifier source with the duplicate, unmatched and retained counts. An archived identifier can belong to an active licence.':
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
    ul.append(...rest.map(reading));
    details.append(node('summary',rest.length===1?rest[0].label+' · '+display(rest[0].observed,rest[0]):'See '+rest.length+' other readings'),ul);
    box.append(details);
  }
  return box;
}

export function initializeIntegrity(session,catalog,notify) {
  const $=id=>document.getElementById(id);
  const panel=$('integrity-panel'), filter=$('integrity-filter'), search=$('integrity-find');
  const results=$('integrity-results'), status=$('integrity-status'), alert=$('integrity-alert');
  const reload=$('integrity-load'), listen=$('integrity-listen'), hint=$('integrity-hint');
  let data, last, listening=false, notice, loading, lastRead=0, limit=20;
  const filters={
    review:['Needs review',r=>r.flagged],deep:['Import checks',r=>r.reconciled],
    totals:['Record counts',r=>r.counts],dates:['Dates only',r=>!r.counts&&r.checks.length],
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
    const found=data.rows.filter(r=>filters[filter.value][1](r)&&[r.title,r.id,r.directory,...r.checks.flatMap(c=>[c.label,c.unit,c.notice,c.scope,c.issues])].join(' ').toLowerCase().includes(query));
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
    try {next=integrityData(report,catalog);} catch { /* Malformed data stays unknown. */ }
    if(next && data && next.checked_at===data.checked_at && next.warnings.join()===data.warnings.join()){summary();return;}
    data=next;notify(data);
    const recovery=$('integrity-recovered');
    recovery.replaceChildren();
    $('integrity-coverage').textContent='';
    alert.textContent='';
    for(const opt of filter.options) {
      const [name,test]=filters[opt.value];
      opt.textContent=name+(data?' ('+data.rows.filter(test).length+')':'');
    }
    if(!data) {
      status.textContent='Current integrity unknown. Load the report again or check the monitoring run.';
      signal(['unknown']);render();return;
    }
    summary();
    $('integrity-coverage').textContent=data.measured+' of '+data.rows.length+' tools have data checks. '+data.counted+' include record counts and '+data.deep+' have additional import checks. '+(data.rows.length-data.measured)+' have directory checks only.';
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
