import {renderTraffic,trafficNote,validTotals} from './lookup-totals.mjs';
import {explainLookup,groupLookups,lookupKinds,lookupState} from './lookup-diagnosis.mjs';
import {catalogueLink} from './tool-link.mjs';
import {privateRequest} from './stats.mjs';

const el = id => document.getElementById(id);
const number = value => value.toLocaleString('en-CA');
const validTime = value => typeof value === 'string' && Number.isFinite(Date.parse(value));
const time = value => new Date(value).toISOString().slice(0,16).replace('T',' ') + ' UTC';
function node(tag, text, className) {
  const element = document.createElement(tag);
  if (text !== undefined) element.textContent = text;
  if (className) element.className = className;
  return element;
}

export function validateErrors(data, days) {
  if (!data || data.days !== days || !validTime(data.generated_at) || typeof data.truncated !== 'boolean' ||
      !Array.isArray(data.rows) || data.rows.some(row => !row ||
        typeof row.route !== 'string' || !row.route || /[?#]/.test(row.route) ||
        typeof row.code !== 'string' || !row.code ||
        !Number.isInteger(row.status) || !(row.status === 429 || (row.status >= 500 && row.status < 600) ||
          ([401,403].includes(row.status) && row.code === "loc_http_" + row.status)) ||
        !Number.isSafeInteger(row.count) || row.count < 1 || !validTime(row.first_at) || !validTime(row.last_at) ||
        Date.parse(row.first_at) > Date.parse(row.last_at) || (row.last_ok_at !== null && !validTime(row.last_ok_at)))) {
    throw Error('The Worker returned an unexpected error report. Refresh to try again.');
  }
  if (data.tests !== undefined && (!Array.isArray(data.tests) || data.tests.some(row =>
      !row || !['worker','local'].includes(row.origin) || row.route !== '/api/inspectiontrail/search' ||
      row.status !== 502 || row.code !== 'inspection_source_changed' || !validTime(row.tested_at) ||
      (row.recovered_at !== null && !validTime(row.recovered_at))))) throw Error('Invalid test history');
  if (data.recording!==undefined && (!Array.isArray(data.recording) ||
      !(data.archive_at===null || validTime(data.archive_at)) ||
      data.recording.some(r=>!r || !/^[A-Za-z ]{1,32}$/.test(r.stage) || !validTime(r.last_at) ||
        r.day!==r.last_at.slice(0,10) || !Number.isSafeInteger(r.failures) || r.failures<1)))
    throw Error('Invalid statistics recording history');
  return data;
}

export function recordingStatus(data) {
  if(!data.recording)return null; // Older Workers do not report this check.
  const missed=data.recording.reduce((n,r)=>n+r.failures,0);
  const place=data.archive_source==='vps'?'VPS':'D1';
  if(data.archive_unavailable)return {missed,overdue:false,unavailable:true,
    summary:place+' archive status unavailable. The last run could not be checked.'};
  const age=Date.parse(data.generated_at)-Date.parse(data.archive_at);
  const overdue=!data.archive_at || age>45*60000 || age< -300000;
  const summary=data.archive_at?'Last completed archive run · '+place+' · '+time(data.archive_at):'No completed archive run recorded yet.';
  return {missed,overdue,summary};
}

function recordingHistory(box,data) {
  const state=recordingStatus(data);
  if(!state)return;
  const {missed,overdue,summary}=state;
  const details=node('details');
  details.open=Boolean(overdue || missed || state.unavailable);
  const label=overdue?'Check the archive schedule':summary;
  details.append(node('summary',label+(missed?' · '+number(missed)+' failed statistics operations':'')));
  if(overdue)details.append(node('p',summary+(data.archive_source==='vps'
    ?' Check the last review under VPS overview.':' Check the 15-minute Visitor API schedule in Cloudflare.')));
  details.append(node('p','Counts below cover failed statistics operations recorded separately from failed searches. One visit can affect several operations. A later archive run cannot recreate lost visitor data.','muted'));
  if(missed){
    const list=node('ul');
    for(const row of data.recording)list.append(node('li',row.stage+' × '+number(row.failures)+' · Last failure '+time(row.last_at)));
    details.append(list);
  }else details.append(node('p','No recorded statistics failures in the selected period.'));
  box.append(details);
}

function routeCard(group,entry,title,catalog,records,visible) {
  const card=node('article',undefined,'lookup-card');
  const head=node('div',undefined,'lookup-head'),heading=node('h4');
  if(group.route==='/api/newspapers/search'){
    for(const [i,id] of ['headlinevault','oldnews-oddities'].entries()){
      if(i)heading.append(' and ');
      heading.append(catalogueLink(catalog.find(t=>t.id===id),i?'Old News Oddities':'Headline Vault'));
    }
  }else heading.append(catalogueLink(entry,title));
  head.append(heading,node('strong',number(group.count)+(group.count===1?' failure':' failures')+' on this route'));
  const ok=group.rows.map(r=>r.last_ok_at).filter(Boolean).sort((a,b)=>Date.parse(b)-Date.parse(a))[0];
  const state=group.open?'No confirmed success after the latest failure':'Later success recorded';
  card.append(head,node('code',group.route),node('strong',state,group.open?'signal watch':'signal quiet'),
    node('p','Last failure '+time(group.last_at)+' · Last route success '+(ok?time(ok):'unrecorded in this period'),'muted'));
  for(const row of visible){
    const {kind,title,why,next}=explainLookup(row);
    const box=node('details',undefined,'lookup-reason');
    const summary=node('summary');
    summary.append(node('b',number(row.count)+' × '+title),node('span',lookupKinds[kind]+' · HTTP '+row.status));
    const state=lookupState(row);
    if(state==='tied')summary.append(node('span','Success in the same minute. Order unknown.'));
    if(state==='open' && group.rows.length>1)summary.append(node('span','No later success recorded'));
    box.append(summary,node('p',why),node('p',next),node('code',row.code),
      node('p','First '+time(row.first_at)+' · Last '+time(row.last_at),'muted'));
    const split=trafficNote(records,row);
    if(split)box.append(node('p',split,'muted'));
    box.open=state!=='later' || group.rows.length===1;
    card.append(box);
  }
  return card;
}

function testHistory(rows) {
  const box=el('errors-tests');
  const heading=node('h4','Recorded tests · '+number(rows.length));
  const note=node('p','Tests stay here across all time ranges. They are excluded from the request failure counts.');
  const item=row=>{
    const local=row.origin==='local';
    const card=node('article',undefined,'error-row');
    const what=node('div');
    what.append(node('strong','Inspection Trail · HTTP 502 · Test'),node('p',local?'Imported local replay':'Deployed Worker test'),
      node('code',row.route),node('p',row.code));
    const when=node('div');
    when.append(node('p',time(row.tested_at)));
    if(row.recovered_at) when.append(node('p','Replay succeeded at '+time(row.recovered_at)));
    card.append(what,when,node('p',local?'The previous parser rejected shared report IDs. The corrected parser accepted the same listings.':
      'The live Worker rejected a deliberately incomplete sample as expected. Public searches continued normally.'));
    return card;
  };
  box.replaceChildren(heading,note,...rows.slice(0,2).map(item));
  if(rows.length>2) {
    const older=node('details');
    older.append(node('summary','Earlier tests ('+number(rows.length-2)+')'),...rows.slice(2).map(item));
    box.append(older);
  }
}

export function initializeErrors(session, catalog, samples, notify=()=>{}, refreshNames=()=>{}) {
  const panel = el('errors-panel'), days = el('errors-days'), button = el('errors-refresh');
  const status = el('errors-status'), filters = el('errors-filters'), find = el('errors-find');
  const show = el('errors-show'), count = el('errors-count'), list = el('errors-list');
  const entry = row => row.route==='/api/newspapers/search' ? null : catalog.find(t=>t.access==='browser' && t.id===row.route.split('/')[2]);
  const title = row => row.route==='/api/newspapers/search' ? 'Headline Vault and Old News Oddities' : entry(row)?.title || 'Worker route';
  const tests=el('errors-tests'),cause=el('errors-cause'),totals=el('errors-totals');
  for(const [key,label] of Object.entries(lookupKinds))cause.add(new Option(label,key));
  const controls=node('details'), run=node('button','Run and record a 502 test'), result=node('p');
  result.setAttribute('role','status');
  run.type='button';
  controls.append(node('summary','Test Inspection Trail error logging'),node('p',
    'The Worker will read a deliberately incomplete listing and keep the resulting 502 in the test history. This does not change the public search.'),run,result);
  tests.after(controls);
  run.addEventListener('click',async()=>{
    run.disabled=true;
    result.textContent='Running the test…';
    try {
      const receipt=await privateRequest('/admin/errors',session,{method:'POST'});
      if(receipt.recorded!==true || receipt.status!==502 || receipt.code!=='inspection_source_changed') throw Error();
      result.textContent='Recorded the expected HTTP 502. See the test history above.';
      await load();
    } catch(error) {
      if(error.status===401 || error.status===403) return session.lock();
      result.textContent='Could not confirm the test. Refresh the history before trying again.';
    } finally { run.disabled=false; }
  });
  const traffic=el('errors-traffic'),recording=el('errors-recording');
  let rows = [], daily=[], started = false;
  function render() {
    const query = find.value.trim().toLowerCase();
    // Keep the full route history when filtering individual reasons. A search
    // for an older failure must never hide a newer failure in the route status.
    const groups=groupLookups(rows).filter(g=>show.value==='open'?g.open:show.value==='later'?!g.open:true);
    const visible=new Map();
    for(const g of groups){
      const reasons=g.rows.filter(row=>{
        const why=explainLookup(row);
        return (show.value!=='limited'||row.status===429) && (!cause.value||cause.value===why.kind) &&
        [title(row),row.route,'HTTP '+row.status,row.code,lookupKinds[why.kind],why.title,why.why,why.next].join(' ').toLowerCase().includes(query);
      });
      if(reasons.length)visible.set(g,reasons);
    }
    const matches=Array.from(visible.values()).flat();
    count.textContent=matches.length?'Showing '+number(matches.reduce((sum,r)=>sum+r.count,0))+
      ' matching failures across '+visible.size+(visible.size===1?' route':' routes')+
      '. Routes without a confirmed later success come first. Expand any reason for the code and next step.':'No groups match these filters.';
    list.replaceChildren(...Array.from(visible,([g,reasons])=>routeCard(g,entry(g),title(g),catalog,daily.filter(r=>r.route===g.route),reasons)));
    for(const button of totals.querySelectorAll('button'))button.setAttribute('aria-pressed',String(button.value===show.value));
  }
  function breakdown() {
    totals.replaceChildren();
    for(const [value,label] of [['all','All recorded'],['open','No later success'],['later','Route answered later']]){
      const set=groupLookups(rows).filter(g=>value==='all'||Boolean(g.open)===(value==='open'));
      const button=node('button');button.type='button';button.value=value;
      const n=set.length;
      button.append(node('span',label),node('b',number(n)+(n===1?' route':' routes')),
        node('small',number(set.reduce((sum,r)=>sum+r.count,0))+' failed requests'));
      button.addEventListener('click',()=>{show.value=value;cause.value='';find.value='';render();});
      totals.append(button);
    }
  }
  async function load() {
    if (button.disabled || session.signal.aborted) return;
    started = true;
    button.disabled = days.disabled = true;
    status.textContent = 'Loading the private error log…';
    rows = [];daily=[];traffic.replaceChildren();recording.replaceChildren();
    filters.hidden = true;totals.replaceChildren();
    count.textContent = '';
    list.replaceChildren();
    try {
      const [payload] = await Promise.all([privateRequest('/admin/errors?days=' + days.value,session),refreshNames()]);
      const data = validateErrors(payload, Number(days.value));
      if (session.signal.aborted) return;
      rows = data.rows;daily=validTotals(data.daily)&&!data.daily_truncated?data.daily:[];
      recordingHistory(recording,data);
      renderTraffic(traffic,data,title);
      testHistory(data.tests || []);
      notify(data);
      const total = rows.reduce((sum,row) => sum + row.count,0);
      const summary = total ? (data.truncated ? 'At least ' : '') + number(total) +
        (total === 1 ? ' recorded failure.' : ' recorded failures.') :
        'No failures recorded in this period. Quiet or unmonitored routes may have no entries.';
      status.textContent = (data.tests?.length && !rows.length ?
        'No non-test Worker failures in this period. '+number(data.tests.length)+' recorded test'+(data.tests.length===1?'':'s')+' below.' : summary) + ' Checked ' + time(data.generated_at) + '.' +
        (data.truncated ? ' Only the latest groups are shown. Choose a shorter period for more detail.' : '');
      if (rows.length) {
        filters.hidden = false;breakdown();
        render();
      }
    } catch (error) {
      if (session.signal.aborted) return;
      if (error.status === 401 || error.status === 403) return session.lock();
      notify(null);
      tests.replaceChildren(node('p','Test history unavailable. Refresh to try again.'));
      status.textContent = 'Error log unavailable. The number of failures is unknown. Try refreshing.';
    } finally {
      if (!session.signal.aborted) button.disabled = days.disabled = false;
    }
  }
  cause.addEventListener('change',render);
  find.addEventListener('input', render);
  show.addEventListener('change', render);
  button.addEventListener('click', () => { samples(true); load(); });
  days.addEventListener('change', load);
  panel.addEventListener('toggle', () => {
    if (!panel.open) return;
    samples();
    if (!started) load();
  });
  document.querySelectorAll('a[href="#errors"]').forEach(link => link.addEventListener('click', () => { panel.open = true; }));
  if (location.hash === '#errors') panel.open = true;
  return load;
}
