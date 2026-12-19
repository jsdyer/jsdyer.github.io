// Fixed first-party receipts only. Never attach the owner's token to a probe.
const states={
  rejected:['Access rejected','Check the key, product subscription and permissions.'],
  missing:['Secret missing','Check its exact name, value and deployment scope.'],
  quota:['Limit reached','Check the reset time and request budget before retrying.'],
  upstream:['Provider unavailable','Check the upstream service before replacing the key.'],
  invalid:['Unexpected data','Inspect the feed format and required fields.'],
  stale:['Check overdue','Inspect the refresh schedule and last completed run.'],
  rollback:['Older receipt','Check for a previous deployment or stale cached file.'],
  unreadable:['Receipt unavailable','Check the published status file or failed deployment.'],
  pending:['Check pending','No confirmed response for this configuration yet.'],
  setup:['Setup needed','Add this secret to the indicated Worker.'],
  optional:['Optional key','Using public limits until a key is added.'],
  ok:['Passed','A provider response passed validation.']
};
const faults=['missing','rejected','quota','upstream','invalid'];
const when=t=>Number.isFinite(Date.parse(t))?new Date(t).toISOString().slice(0,16).replace('T',' ')+' UTC':'No record';
const statusOf=(row,now)=>row.blocked || (row.status==='ok' && (now-Date.parse(row.checkedAt))>row.hours*3600000?'stale':row.status);
const rank=s=>['rejected','missing','quota','upstream','invalid','rollback','unreadable','stale','pending','setup','optional','ok'].indexOf(s);
const fail=s=>faults.includes(s);
const needs=s=>!['ok','optional'].includes(s);
const host=h=>'coolcode-'+h+'-api';
const url=(tool,h)=>h==='github'?'https://coolcode.ca/'+tool+'/api-health.json':'https://'+host(h)+'.jeffdyer.workers.dev/api-health.json';
const stamp=t=>typeof t==='string'&&/^\d{4}-\d\d-\d\dT.+(Z|[+-]\d\d:\d\d)$/.test(t)&&Number.isFinite(Date.parse(t))?new Date(t).toISOString():null;
const category=s=>['missing','rejected'].includes(s)?'credentials':s==='setup'||s==='pending'?'setup':s==='ok'?'pass':'other';
const src=['ok','missing','rejected','quota','upstream','invalid','pending'];

export function readReceipt(spec,received,prior,now=Date.now(),saved=false){
  const [tool,label,key,hours,location]=spec;
  const matches=Array.isArray(received)?received.filter(r=>r?.key===key):[];
  const raw=matches.length===1?matches[0]:{};
  const checked=stamp(raw.checkedAt),last=stamp(raw.lastSuccessAt);
  let status=raw.status,blocked=prior?.blocked||null;
  const bad=(raw.checkedAt!=null&&!checked)||(raw.lastSuccessAt!=null&&!last)||
    (!checked&&!['missing','pending','unreadable','setup','optional','stale'].includes(status))||
    Date.parse(checked)>now+300000||Date.parse(last)>now+300000||Date.parse(last)>Date.parse(checked)||
    (status==='ok'&&(!last||checked!==last));
  if(bad||!(saved?Object.hasOwn(states,status):src.includes(status)))status='unreadable';
  else if(Date.parse(checked)<Date.parse(prior?.checkedAt)||
    (blocked&&status==='ok'&&Date.parse(checked)<=Date.parse(prior?.checkedAt)))status='rollback';
  const ignored=['rollback','unreadable'].includes(status);
  const checkedAt=(!ignored&&checked)||prior?.checkedAt||(saved?checked:null);
  const lastSuccessAt=((!ignored||saved)&&last&&!(Date.parse(last)<Date.parse(prior?.lastSuccessAt)))?last:prior?.lastSuccessAt||null;
  if(status==='ok'&&now-Date.parse(checkedAt)>hours*3600000)status='stale';
  if(status==='ok')blocked=null;
  else if(saved&&faults.includes(raw.blocked))blocked=raw.blocked;
  if(status==='missing'&&location!=='github'&&!lastSuccessAt&&!blocked)status=key==='OPENFIGI_API_KEY'?'optional':'setup';
  if(fail(status)&&(category(blocked)!=='credentials'||category(status)==='credentials'))blocked=status;
  return {tool,label,key,hours,location,status,checkedAt,lastSuccessAt,blocked};
}

export function providerSummary(data,now=Date.now()){
  const {rows,at}=data, late=!stamp(at)||now-Date.parse(at)>7200000||Date.parse(at)>now+300000;
  const ordered=rows.slice().sort((a,b)=>rank(statusOf(a,now))-rank(statusOf(b,now)));
  const failures=ordered.filter(r=>fail(statusOf(r,now)));
  const waiting=ordered.filter(r=>needs(statusOf(r,now)));
  const warning=late?'Monitor overdue or unavailable. Last recorded results are shown.':'';
  return {level:failures.length?'urgent':late||waiting.length?'review':'quiet',
    label:failures.length?failures.length+' failed':late?'Unknown':waiting.length?waiting.length+' to review':'Clear',
    text:waiting.slice(0,3).map(r=>r.label+' · '+states[statusOf(r,now)][0]+' · '+r.key).join('\n')||
      (late?'No current verification.':'No credential failures in the recorded checks.'),
    note:rows.length+' credentials · '+(waiting.length-failures.length)+' need setup or review · '+when(at),warning};
}

function child(tag,txt,cls=''){
  const n=document.createElement(tag);n.textContent=txt;if(cls)n.className=cls;return n;
}
function link(name,href){
  const a=child('a',name);a.href=href;a.target='_blank';a.rel='noopener noreferrer';return a;
}
async function request(path,session){
  try{
    const signal=AbortSignal.any([session.signal,AbortSignal.timeout(10000)]);
    const r=await fetch(path,{cache:'no-store',credentials:'omit',referrerPolicy:'no-referrer',redirect:'error',signal});
    if(!r.ok)return null;
    const raw=await r.text();
    if(raw.length<=32768)return JSON.parse(raw);
  }catch{/* No response details, URLs with tokens or exception messages in the UI. */}
  return null;
}
export function initializeProviders(session,catalog,notify){
  const el=id=>document.getElementById('api-'+id);
  const latest=el('latest'),search=el('search'),filter=el('filter');
  const titles=new Map(catalog.map(t=>[t.id,t.title]));
  const manifest=request('./provider-keys.json',session);
  let data=null,seq=0;
  function paint(){
    if(session.signal.aborted)return;
    if(!data){
      el('summary').textContent='No usable API monitor results.';
      el('alert').textContent='API health is unknown. Check the monitor or read the latest receipts.';
      el('results').replaceChildren();return;
    }
    const now=Date.now(),summary=providerSummary(data,now);
    el('summary').textContent=(data.direct?'Read directly · ':'Saved monitor · ')+summary.note;
    const failures=data.rows.filter(r=>fail(statusOf(r,now))).length;
    el('alert').textContent=[summary.warning,failures?failures+(failures===1?' provider check failed.':' provider checks failed.')+' Review the cause below before replacing a key.':''].filter(Boolean).join(' ');
    const list=document.createDocumentFragment(),q=search.value.trim().toLowerCase();
    const rows=data.rows.slice().sort((a,b)=>rank(statusOf(a,now))-rank(statusOf(b,now)));
    for(const r of rows){
      const s=statusOf(r,now),github=r.location==='github';
      if(filter.value!=='all'&&!(filter.value==='attention'&&needs(s))&&filter.value!==category(s))continue;
      const title=titles.get(r.tool)||r.tool,location=github?'jsdyer/'+r.tool:host(r.location);
      if(![title,r.key,location,r.label,s].join(' ').toLowerCase().includes(q))continue;
      const row=child('article',''),identity=child('div',''),message=child('div',''),actions=child('div','');
      row.dataset.level=fail(s)?'urgent':needs(s)?'review':'quiet';
      identity.append(child('strong',states[s][0]),child('b',r.label+' · '+title),child('code',r.key),child('small',location));
      const extra=s!==r.status?' Latest receipt · '+states[r.status][0]+'.':'';
      message.append(child('div',states[s][1]+extra),
        child('small','Last attempt · '+when(r.checkedAt)),child('small','Last success · '+when(r.lastSuccessAt)));
      if(r.checkedAt&&now-Date.parse(r.checkedAt)>r.hours*3600000&&s!=='stale')message.append(child('b','Check also overdue'));
      const repo='https://github.com/jsdyer/'+r.tool;
      if(github){
        const flow=({lakeprofiles:'api-refresh',unexplainedfiles:'api-refresh'})[r.tool]||'pages';
        actions.append(link('Secret settings',repo+'/settings/secrets/actions'),link('Collector runs',repo+'/actions/workflows/'+flow+'.yml'));
      }else actions.append(link('Worker settings','https://dash.cloudflare.com/?to=/:account/workers/services/view/'+host(r.location)+'/production/settings'));
      actions.append(link('Status file',url(r.tool,r.location)));
      const trace=child('a','Verification map');trace.href='?tool='+r.tool+'#verification';trace.dataset.verifyTool=r.tool;
      actions.append(trace);row.append(identity,message,actions);list.append(row);
    }
    if(!list.childNodes.length)list.append(child('p','No providers match this filter.'));
    el('results').replaceChildren(list);
  }
  async function update(report,direct=false){
    const id=++seq, specs=await manifest;
    if(id!==seq||session.signal.aborted)return;
    if(!Array.isArray(specs)||!specs.length||!specs.every(a=>Array.isArray(a)&&a.length===5&&/^[a-z0-9-]+$/.test(a[0])&&['github','mobility','reference'].includes(a[4]))){
      data=null;notify(null);paint();return;
    }
    const v=report?.verification;
    const saved=v?.version===1&&v.checked_at===report?.checked_at&&Array.isArray(v.credentials);
    const docs=new Map();
    if(direct){
      const paths=new Set(specs.map(([tool,,,,h])=>url(tool,h)));
      await Promise.all([...paths].map(async path=>docs.set(path,await request(path,session))));
      if(id!==seq||session.signal.aborted)return;
    }
    const now=Date.now(),at=direct?new Date(now).toISOString():saved?v.checked_at:null;
    const rows=specs.map(spec=>{
      const [tool,,key,,h]=spec;
      const old=data?.rows.find(r=>r.key===key);
      return readReceipt(spec,direct?docs.get(url(tool,h)):saved?v.credentials:null,old,now,!direct);
    });
    data={rows,at,direct};notify(data);paint();
  }
  latest.onclick=async()=>{latest.disabled=true;try{await update(null,true);}finally{latest.disabled=false;}};
  filter.onchange=paint;search.oninput=paint;
  const timer=setInterval(()=>{if(data&&el('key-panel').open)paint();},60000);
  session.signal.addEventListener('abort',()=>clearInterval(timer),{once:true});
  return {update};
}
