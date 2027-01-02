import {recordingStatus} from './errors.mjs';
import {explainLookup,groupLookups} from './lookup-diagnosis.mjs';
import {elapsed,sampleDetail} from './report-time.mjs';
import {lateOnly,reportAge,reviewCounts,diagnosis} from './tool-outcomes.mjs';
import {integritySummary} from './integrity.mjs';
import {sharedConnections} from './scheduled-checks.mjs';

import {providerSummary} from './provider-health.mjs';
import {verificationSummary} from './verification.mjs';

const names = {
  credentials:['API keys','api-keys','Check keys'],
  verification:['Verification map','verification','Trace a tool'],
  integrity:['Data integrity','integrity','Review data'],
  samples:['Hourly lookups','errors','Check samples'],
  worker:['Worker requests','worker-log','Inspect log'],
  outcomes:['Tool updates','outcomes','Review updates'],
  inbox:['Visitor reports','feedback','Read inbox'],
};
const priority = {urgent:0,review:1,waiting:2,quiet:3};
const count = (n,one,many=one+'s') => n+' '+(n===1?one:many);
const when = value => new Date(value).toISOString().slice(0,16).replace('T',' ')+' UTC';
const examples = values => values.slice(0,3).join('\n')+(values.length>3?'\n'+(values.length-3)+' more':'');
const result = (level,label,text,note='',warning='') => ({level,label,text,note,warning});
function warning(age,at,now) {
  if(age==='future')return 'Check the clock. The saved time is in the future.';
  return age==='stale'?'Overdue · Last check '+elapsed(at,now)+' ago. Counts are from that check.':'';
}

// Summarize evidence independently. A later 200 is a clue, never proof that
// the original search recovered. Old observations must not appear all clear.
export function describe(key,data,now=Date.now()) {
  if (data === undefined) return result('waiting','Checking','Reading the saved report…');
  if (data === null) return result('review','Unknown','Could not read this report. Open the details or refresh.');
  if (key==='credentials') return providerSummary(data,now);
  if (key==='verification') return verificationSummary(data,now);
  if (key==='integrity') return integritySummary(data,now);
  if (key==='samples') {
    const bad=data.checks.filter(x=>!x.ok);
    const age=now-Date.parse(data.checked_at);
    const alert=warning(age>7200000?'stale':age< -300000?'future':'recent',data.checked_at,now);
    const detail=bad.length ? examples(bad.map(x=>x.name+' ('+sampleDetail(x)+')')) :
      'All examples passed at the last check.';
    return result(alert?'review':bad.length?'urgent':'quiet',bad.length+' failed',[sharedConnections(bad),detail].filter(Boolean).join('\n'),
      count(data.checks.length,'lookup')+' tested · '+when(data.checked_at),alert);
  }
  if (key==='worker') {
    const open=data.rows.filter(x=>!x.last_ok_at || Date.parse(x.last_ok_at)<=Date.parse(x.last_at));
    const tests=data.tests?.length ? ' · '+count(data.tests.length,'retained test')+' in Live errors' : '';
    const note=(data.days===1?'Today UTC':data.days+' UTC days')+' · Read '+when(data.generated_at)+tests;
    const total=data.rows.reduce((sum,x)=>sum+x.count,0);
    const groups=groupLookups(data.rows),unresolved=groups.filter(g=>g.open);
    const summary=(data.truncated?'At least ':'')+count(total,'failed request')+' across '+count(groups.length,'route')+'.';
    const label=(data.truncated?'≥ ':'')+count(unresolved.length,'route')+' to check';
    const detail=open.length ? count(open.length,'failure group')+' without a later success.\n'+
      examples(unresolved.map(g=>g.route+' · '+explainLookup(g.rows[0]).title)) :
      total?'All listed routes answered later. A different search may have succeeded.':'No failures recorded in this period.';
    const stats=recordingStatus(data);
    const attention=stats?.missed || stats?.overdue || stats?.unavailable;
    const messages=[data.truncated?'Partial log. Try a shorter period.':'',
      stats?.missed?count(stats.missed,'failed statistics operation')+'. See recording history.':'',
      stats?.unavailable?stats.summary:stats?.overdue?'Check archive schedule. '+stats.summary:''].filter(Boolean);
    return result(open.length?'urgent':attention||data.truncated?'review':'quiet',
      attention&&!open.length?'Check statistics':label,
      attention&&!total?'No recorded lookup failures.':detail,(total?summary+' ':'')+note,messages.join(' '));
  }
  if (key==='outcomes') {
    const bad=data.rows.filter(x=>x.status==='attention');
    const issues=bad.filter(x=>!lateOnly(x)), late=bad.length-issues.length;
    const limited=data.rows.filter(x=>x.status==='limited').length;
    const running=data.rows.filter(x=>x.status==='running').length;
    const age=reportAge(data,now);
    const alert=warning(age,data.checked_at,now);
    const review=bad.length+limited;
    const note=[review+' in the full review list',count(data.rows.length,'workflow'),
      running && running+' running',when(data.checked_at)].filter(Boolean).join(' · ');
    const c=reviewCounts(data.rows);
    const detail=issues.length ? examples(issues.map(x=>(x.titles?.[0] || x.repo?.split('/')[1] || 'Workflow')+' — '+diagnosis(x).why)) :
      late ? 'The published checks are still recent. Allow time for delayed runs and watchdog retries.' : '';
    const summary=review ? [c.inspect && c.inspect+' to inspect',c.source && c.source+' with source trouble',
      c.retained && c.retained+' using older copies',c.delay && c.delay+' late with recent data',
      c.proof && c.proof+' with incomplete evidence'].filter(Boolean).join(' · ') :
      'No workflows needed review at the last check.';
    return result(alert?'review':issues.length?'urgent':review?'review':'quiet',issues.length?count(issues.length,'issue'):limited?'Check evidence':late?'Timing only':'None flagged',
      [summary,detail].filter(Boolean).join('\n'),note,alert);
  }
  const open=data.filter(x=>x.status!=='resolved');
  return result(open.length?'review':'quiet',open.length+' open',
    open.length ? 'Read the open submissions and mark resolved items.' : 'No open submissions in the loaded inbox.',
    count(data.length,'recent report')+' loaded');
}

// Keep existing deep links and keyboard access even in the compact strip.
function reportFinder(signal) {
  const nav=document.getElementById('admin-links'),field=document.getElementById('find-report');
  const toggle=document.getElementById('toggle-reports'),empty=document.getElementById('find-empty');
  const synonyms={
    '#statistics':'traffic visitors views opens activity ips stats feedback inbox spikes',
    '#growth':'daily chart traffic burst trends meaningful actions action ips',
    '#my-traffic':'mark this browser as mine hide my traffic visits device ip address rules',
    '#sharing':'referrers sources domains referrals facebook links landing pages records spike URLs AI assistants country countries ChatGPT Claude Gemini Copilot DeepSeek Grok Perplexity Mistral Le Chat tool actions',
    '#search-referrals':'referrer google duckduckgo bing reconciliation traffic clicks gsc returning browsers second tools visits',
    '#cloudflare':'d1 database rows read writes quota limits safeguard low usage reserve budget',
    '#vps':'sqlite qps queries per second peak query history server database rows returned changed storage disk queue backup apache docker watchdog memory uptime browser errors diagnostics javascript exceptions bot signals',
    '#errors':'hourly worker requests failures log',
    '#integrity':'data visitor checks tests issues',
    '#outcomes':'tool checks updates workflows failures',
    '#api-keys':'credentials tokens inventory access',
    '#search-console':'google gsc rankings queries clicks',
    '#url-inspection':'google gsc indexed indexing',
    '#search-crawl':'indexing progress queue inspections rechecks crawl googlebot',
    '#verification':'sources evidence data checks',
    '#homepage':'settings polls'
  };
  const links=[...nav.querySelectorAll('a')].map(link=>[link,
    (link.textContent+' '+(synonyms[link.hash]||'')).toLowerCase()]);
  function set(expand) {
    const terms=field.value.toLowerCase().trim().split(/\s+/);
    const searching=Boolean(terms[0]);
    for(const [link,text] of links) link.hidden=searching && !terms.every(term=>text.includes(term));
    nav.dataset.expanded=String(expand);
    toggle.setAttribute('aria-expanded',String(expand));
    toggle.textContent=searching?'Clear':expand?'Collapse':'All reports';
    empty.hidden=links.some(([link])=>!link.hidden);
    nav.scrollLeft=0;
  }
  function clear() {field.value='';set(false);}
  field.addEventListener('input',()=>set(Boolean(field.value.trim())),{signal});
  field.addEventListener('keydown',event=>{
    if(event.key==='Escape')clear();
    if(event.key==='Enter' && !event.isComposing && field.value.trim()){
      event.preventDefault();
      nav.querySelector('a:not([hidden])')?.click();
    }
  },{signal});
  toggle.addEventListener('click',()=>{
    if(field.value.trim()){clear();field.focus();}
    else set(nav.dataset.expanded!=='true');
  },{signal});
  nav.addEventListener('click',event=>{
    if(event.target.closest('a[href^="#"]') && !event.ctrlKey && !event.metaKey)clear();
  },{signal});
  clear();
}

export function initializeOverview(session) {
  const list=document.getElementById('attention-list'), status=document.getElementById('attention-status');
  const refresh=document.getElementById('refresh-overview');
  reportFinder(session.signal);
  const evidence={}, rows={};
  function node(tag,text) {
    const n=document.createElement(tag);
    if (text) n.textContent=text;
    return n;
  }
  for (const [key,[name,anchor,action]] of Object.entries(names)) {
    const li=node('li'), body=node('details'), link=node('a',action);
    link.href='#'+anchor;
    link.dataset.source=key;
    const alert=node('div');
    alert.className='report-warning';
    const summary=node('summary');
    summary.append(node('b',name),node('em'));
    body.append(summary,alert,node('span'),node('small'));
    li.append(node('strong'),body,link);
    list.append(li);
    rows[key]=li;
  }
  function render() {
    if (session.signal.aborted) return;
    const keys=Object.keys(names);
    let delayed=false;
    for (const key of keys) {
      const {level,label,text,note,warning}=describe(key,evidence[key]);
      if ((key==='samples' || key==='outcomes' || key==='integrity') && warning && Date.parse(evidence[key]?.checked_at)<Date.now()) delayed=true;
      const row=rows[key];
      const alert=row.querySelector('.report-warning');
      if(row.dataset.level===level && alert.textContent===warning && row.querySelector('span').textContent===text && row.querySelector('small').textContent===note && row.querySelector('strong').textContent===label)continue;
      row.dataset.level=level;
      alert.textContent=warning;
      row.querySelector('em').textContent=warning?(warning.startsWith('Overdue')?'Overdue':'Check report'):'';
      row.querySelector('strong').textContent=label;
      row.querySelector('span').textContent=text;
      row.querySelector('small').textContent=note;
    }
    keys.sort((a,b)=>priority[rows[a].dataset.level]-priority[rows[b].dataset.level]);
    const focused=list.contains(document.activeElement) ? document.activeElement : null;
    keys.forEach((key,i)=>{if(list.children[i]!==rows[key])list.insertBefore(rows[key],list.children[i]);});
    if(focused && document.activeElement!==focused)focused.focus({preventScroll:true});
    const pending=keys.filter(k=>rows[k].dataset.level==='waiting').length;
    const issues=keys.filter(k=>priority[rows[k].dataset.level]<=1).length;
    const message=issues ? count(issues,'area')+' to review' : pending ? 'Reading saved reports' : 'Nothing flagged in the loaded reports';
    const summary=message+(pending?' · '+pending+' pending':'');
    document.getElementById('monitor-delay').hidden=!delayed;
    if(status.textContent!==summary)status.textContent=summary;
  }
  const timer=setInterval(render,60000);
  session.signal.addEventListener('abort',()=>clearInterval(timer),{once:true});
  render();
  return {
    observe:key=>data=>{evidence[key]=data;render();},
    bind(loaders) {
      refresh.addEventListener('click',async()=>{
        refresh.disabled=true;
        try { await Promise.allSettled(loaders.map(load=>Promise.resolve().then(load))); }
        finally { refresh.disabled=false;render(); }
      });
    },
  };
}

export function openSection(hash) {
  if(hash==='#v2-home'){
    hash='#main-home';
    history.replaceState(history.state,'',hash);
  }
  const id=hash.slice(1);
  const target=document.getElementById(id) || (id==='feedback' && document.getElementById('statistics'));
  if(!target || !target.closest('#dashboard'))return false;
  // Select the matching report before focusing it, including on sign-in and Back.
  target.closest('#statistics')?.dispatchEvent(new CustomEvent('reportnavigate',{detail:id}));
  for(let parent=target;parent;parent=parent.parentElement)if(parent.tagName==='DETAILS')parent.open=true;
  const panel=target.querySelector(':scope > details:first-child');
  if(panel)panel.open=true;
  const focus=panel?.querySelector('summary') || target;
  if(!focus.matches('summary,button,a,input,select'))focus.tabIndex=-1;
  focus.focus({preventScroll:true});
  (focus.closest('.report-links') || focus).scrollIntoView({block:'start'});
  return true;
}
