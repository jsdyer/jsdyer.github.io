// Data lives only in the private report. No credential input or persistent cache.
import {ownerFetch} from './session.mjs';

const origin='https://api.github.com/repos/jsdyer/coolcode-admin/contents/reports/inventory.json?ref=main';
const locations=['All','GitHub','Cloudflare','VPS'];
const pages=scope=>scope==='pages:production'||scope==='pages:preview';
const platform=scope=>scope==='vps'?'VPS':scope==='worker'||pages(scope)?'Cloudflare':'GitHub';
const project=/^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?$/;
const day=s=>typeof s==='string'&&/^\d{4}-\d\d-\d\d$/.test(s)&&Number.isFinite(Date.parse(s))&&new Date(s).toISOString().startsWith(s);
const messages=a=>Array.isArray(a)&&a.length<=24&&a.every(t=>typeof t==='string'&&t.length<=180&&!/[<>\r\n]/.test(t));
const sizeLimit=512*1024;

export function readInventory(value,now=Date.now()){
  const invalid=()=>{throw Error('Invalid inventory');};
  if(value?.schema!==1||!day(value.asOf)||typeof value.gaps!=='boolean'||
    !/^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$/.test(value.checkedAt)||!Number.isFinite(Date.parse(value.checkedAt))||
    Date.parse(value.checkedAt)>now+300000||value.asOf>value.checkedAt.slice(0,10)||
    !Array.isArray(value.bindings)||!value.bindings.length||value.bindings.length>1500)invalid();
  const seen=new Set();
  const rows=value.bindings.map(row=>{
    const {scope,name,service,confirmed,saved,created,review,alerts,facts,urgent}=row;
    const id=JSON.stringify([service,scope,name]);
    if(seen.has(id)||!['service','scope','name','review','confirmed','urgent','alerts','facts'].every(k=>Object.hasOwn(row,k))||
      Object.keys(row).some(k=>!['service','scope','name','review','confirmed','urgent','alerts','facts','saved','created'].includes(k))||
      typeof service!=='string'||typeof name!=='string'||typeof scope!=='string'||
      (!pages(scope)&&!/^(repository|environment:[\w.-]+|workflow-reference|worker|vps)$/.test(scope))||
      !(pages(scope)?project:platform(scope)==='GitHub'?/^jsdyer\/[a-zA-Z0-9_][\w.-]{0,99}$/:/^[a-zA-Z0-9_][\w.-]{0,99}$/).test(service)||
      !/^[a-zA-Z_][\w-]{0,254}$/.test(name)||!day(review)||(saved!==undefined&&!day(saved))||(created!==undefined&&(!day(created)||created>value.asOf||(saved&&created>saved)))||
      typeof confirmed!=='boolean'||(scope==='workflow-reference'&&confirmed)||
      typeof urgent!=='boolean'||!messages(facts)||!messages(alerts))invalid();
    seen.add(id);
    return {scope,name,service,confirmed,saved,created,review,alerts,facts,urgent,platform:platform(scope)};
  });
  return {checkedAt:value.checkedAt,asOf:value.asOf,gaps:value.gaps,rows};
}

export function matchCheck(row,checks,late=false){
  // Only the private production report can attest to a Pages deployment.
  // Never infer preview health from production or a same-named GitHub key.
  if(row.confirmed&&row.scope==='pages:production'){
    const failed=row.facts.includes('Pages production check failed');
    if(failed||row.facts.includes('Pages production check passed')){
      return {label:'Daily production check',failed,attention:failed||late,
        display:failed?'Production check failed':late?'Check overdue':'Passed at last check'};
    }
  }
  if(!row.confirmed||!['repository','worker'].includes(row.scope))return;
  return checks.find(c=>c.key===row.name&&(row.scope==='repository'
    ?c.location==='github'&&row.service==='jsdyer/'+c.tool
    :c.location!=='github'&&row.service==='coolcode-'+c.location+'-api'));
}

function settings(r){
  if(pages(r.scope))return ['Pages settings','https://dash.cloudflare.com/?to=/:account/pages/view/'+r.service+'/settings/environment-variables'];
  if(r.scope==='vps')return r.service==='harbournow'
    ?['Deployment guide','https://github.com/jsdyer/harbournow/blob/main/docs/VPS.md']
    :['Watchdog guide','https://github.com/jsdyer/jsdyer.github.io/tree/main/services/refresh-watchdog#readme'];
  if(r.scope==='worker')return ['Worker settings','https://dash.cloudflare.com/?to=/:account/workers/services/view/'+r.service+'/production/settings'];
  return ['GitHub settings','https://github.com/'+r.service+'/settings/'+(r.scope.startsWith('environment:')?'environments':'secrets/actions')];
}

function node(tag,text){
  const el=document.createElement(tag);
  if(text)el.textContent=text;
  return el;
}

// Keep error bodies, exception strings and credentials out of the dashboard.
export function inventoryFailure(status, saved=false){
  if(status===401)return 'The dashboard session was refused. Sign in again.';
  if(status===403||status===404)return 'HTTP '+status+'. Check Contents read access to jsdyer/coolcode-admin.'+
    (saved?' The saved session uses its original token.':'')+
    ' See Access and coverage to reconnect or open a downloaded report.';
  if(status===429)return 'HTTP 429. Wait for the request limit to reset before refreshing.';
  if(status>=500&&status<=599)return 'HTTP '+status+'. The inventory request failed. Retry later.';
  if(status===200)return 'The file did not pass the inventory checks. Verify the latest daily report.';
  return 'The request did not finish. Retry or open the downloaded report.';
}

export function initializeInventory(session,titles,notify=()=>{}){
  const el=id=>document.getElementById('inventory-'+id);
  const refresh=el('refresh'),file=el('file'),query=el('query'),filter=el('filter');
  let active='All',index=0,checks=[],snapshot=null,version=0,local=false;
  let pending,retryAt=0;
  const sort=el('sort'),size=el('size');
  let pageSize=6;
  const context=el('context');
  const jump=(filterName,oldest=false)=>{
    if(snapshot){
      active=oldest?'GitHub':'All';
      query.value='';filter.value=filterName;sort.value=oldest?'old':'attention';index=0;
      pageSize=25;size.value='25';render();
      query.focus({preventScroll:true});
    } else el('help').open=true;
    document.getElementById('inventory').scrollIntoView({block:'start'});
  };
  el('all').onclick=()=>jump('all');
  el('older').onclick=()=>jump('all',true);
  el('other').onclick=()=>jump('other');
  size.onchange=()=>{pageSize=Number(size.value);reset();};
  sort.onchange=reset;
  const chips=locations.map(host=>{
    const button=node('button',host);
    button.type='button';
    button.onclick=()=>{active=host;reset();};
    el('hosts').append(button);
    return button;
  });
  function reset(){index=0;render();}
  function render(){
    if(!snapshot||session.signal.aborted)return;
    const {checkedAt,asOf,gaps,rows}=snapshot;
    const confirmed=rows.filter(r=>r.confirmed);
    const late=Date.now()-Date.parse(checkedAt)>48*3600000;
    el('status').textContent=(local?'Local snapshot · ':'')+confirmed.length+' confirmed locations · '+(rows.length-confirmed.length)+' unconfirmed · Names checked '+asOf+' · Renewals checked '+checkedAt.slice(0,16).replace('T',' ')+' UTC.'+
      (late?' Renewal report over 48 hours old. Check the daily workflow.':'')+(gaps?' Some locations still need checking.':'');
    el('status').dataset.warning=String(late||gaps);
    chips.forEach((button,i)=>{
      const label=locations[i];
      button.textContent=label+' '+rows.filter(r=>i===0||r.platform===label).length;
      button.setAttribute('aria-pressed',String(label===active));
    });
    const github=confirmed.filter(r=>r.platform==='GitHub');
    const tested=confirmed.filter(r=>matchCheck(r,checks,late)).length;
    const oldest=github.map(r=>r.created).filter(Boolean).sort()[0];
    el('coverage').textContent=github.length+' confirmed GitHub locations'+(oldest?' · Earliest creation '+oldest:'')+
      ' · '+tested+' locations with matching provider checks · '+(confirmed.length-tested)+' without a matching check.';
    context.textContent='This monitor covers a subset. The full inventory has '+confirmed.length+' confirmed locations. A key pair can share one test. The inventory also includes locations with no automated test.';
    const search=query.value.trim().toLowerCase();
    const entries=[];
    for(const r of rows){
      if(active!=='All'&&active!==r.platform)continue;
      const check=matchCheck(r,checks,late);
      const title=titles.get(check?.tool||r.service.replace(/^jsdyer\//,''))||'';
      const score=r.urgent||check?.failed?3:r.alerts.length||check?.attention?2:!r.confirmed?1:0;
      if(!({all:true,attention:score>0,monitored:!!check,other:!check&&r.confirmed,unknown:!r.confirmed})[filter.value])continue;
      if(![r.name,r.platform,r.service,r.scope,title,check?.label,check?.display,...r.facts,...r.alerts].join(' ').toLowerCase().includes(search))continue;
      entries.push({r,check,score,title});
    }
    const byName=(a,b)=>a.r.name.localeCompare(b.r.name)||a.r.service.localeCompare(b.r.service);
    if(sort.value==='old')entries.sort((a,b)=>(a.r.created||'z').localeCompare(b.r.created||'z')||byName(a,b));
    else if(sort.value==='new')entries.sort((a,b)=>(b.r.saved||'').localeCompare(a.r.saved||'')||byName(a,b));
    else if(sort.value==='name')entries.sort(byName);
    else entries.sort((a,b)=>b.score-a.score||a.r.review.localeCompare(b.r.review)||a.r.service.localeCompare(b.r.service)||a.r.name.localeCompare(b.r.name));
    if(index>=entries.length)index=0;
    el('prev').disabled=!index;
    el('next').disabled=index+pageSize>=entries.length;
    el('count').textContent=entries.length?(index+1)+'–'+Math.min(index+pageSize,entries.length)+' of '+entries.length+' entries':'No matches';
    const list=document.createDocumentFragment();
    for(const {r,check,score,title} of entries.slice(index,index+pageSize)){
      const card=node('article'),identity=node('div'),status=node('div'),deadline=node('div');
      card.dataset.level=score===3?'urgent':score?'review':'quiet';
      const [label,href]=settings(r),link=node('a',label);
      Object.assign(link,{href,target:'_blank',rel:'noopener noreferrer'});
      const location=pages(r.scope)?'Cloudflare Pages · '+r.service+' · '+r.scope.slice(6):
        r.scope==='worker'?'Cloudflare Worker · '+r.service:r.platform+' · '+r.service+(r.platform==='GitHub'?' · '+r.scope:'');
      identity.append(node('b',r.name),node('small',location));
      if(title||check)identity.append(node('small',[title,check?.label].filter(Boolean).join(' · ')));
      const summary=!r.confirmed?'Unconfirmed':check?check.display:r.scope==='vps'?'Feed health only':'Inventory only';
      status.append(node('strong',summary));
      for(const msg of r.alerts)status.append(node('b',msg));
      for(const msg of r.facts){
        if(check&&pages(r.scope)&&/^Pages production check (passed|failed)$/.test(msg))continue;
        if(!r.alerts.includes(msg))status.append(node('small',msg));
      }
      if(r.created)deadline.append(node('small','Created '+r.created));
      deadline.append(node('span','Review by '+r.review),node('small',r.saved?'Saved '+r.saved:'Save date unknown'),link);
      card.append(identity,status,deadline);list.append(card);
    }
    el('rows').replaceChildren(list);
  }
  async function load(selected){
    const seq=++version;
    let status;
    refresh.disabled=true;
    el('status').textContent='Reading private inventory…';
    try{
      let raw;
      if(selected){
        if(selected.size>sizeLimit)throw Error();
        raw=await selected.text();
      }else{
        if(!session.saved&&!session.token)throw Error();
        const res=await ownerFetch(session,'/admin/saved/credential-inventory',origin,{
          method:'GET',headers:{Accept:'application/vnd.github.raw+json',Authorization:'Bearer '+session.token},
          credentials:'omit',cache:'no-store',referrerPolicy:'no-referrer',redirect:'error',
          signal:AbortSignal.any([session.signal,AbortSignal.timeout(20000)])
        });
        status=res.status;
        if (status===403 && (res.headers.get('X-RateLimit-Remaining')==='0'||res.headers.has('Retry-After'))) status=429;
        if(!res.ok)throw Error();
        status=undefined;
        raw=await res.text();
        status=200;
      }
      if(raw.length>sizeLimit)throw Error();
      const report=readInventory(JSON.parse(raw));
      if(seq!==version||session.signal.aborted)return;
      snapshot=report;local=!!selected;retryAt=0;
      el('help').open=false;el('body').hidden=false;reset();
      notify({confirmed:report.rows.filter(r=>r.confirmed).length,
        pagesFailed:report.rows.filter(r=>r.scope==='pages:production'&&matchCheck(r,[])?.failed).length,
        alerts:report.rows.filter(r=>r.alerts.length||r.urgent).length,
        urgent:report.rows.some(r=>r.urgent),at:report.checkedAt,gaps:report.gaps});
    }catch{
      if(seq!==version||session.signal.aborted)return;
      snapshot=null;el('body').hidden=true;el('rows').replaceChildren();el('help').open=true;
      el('coverage').textContent='';el('count').textContent='';
      el('status').dataset.warning='true';
      const reason=selected?'Choose the private inventory.json report.':inventoryFailure(status,session.saved);
      el('status').textContent=(selected?'Invalid inventory. ':'Private inventory unavailable. ')+reason+' Provider checks remain available below.';
      const refused=status===403||status===404;
      if(refused||status===429)retryAt=Date.now()+5*60*1000;
      context.textContent='Automated checks remain available independently of access to the private inventory.';
      const summary=refused?'HTTP '+status+'. Review private report access under API keys.':reason;
      notify({unavailable:true,reason:summary});
    }finally{if(seq===version&&!session.signal.aborted)refresh.disabled=false;}
  }
  query.oninput=filter.onchange=reset;
  el('prev').onclick=()=>{index=Math.max(0,index-pageSize);render();};
  el('next').onclick=()=>{index+=pageSize;render();};
  // A simultaneous overview refresh and panel read share one in-flight request.
  // Only the explicit refresh button should retry a recent access refusal.
  function request(force=false){
    if(session.signal.aborted)return;
    if(!force && ((local && snapshot)||Date.now()<retryAt))return render();
    if(pending)return pending;
    const task=load().finally(()=>{if(pending===task)pending=undefined;});
    pending=task;
    return task;
  }
  refresh.onclick=()=>request(true);
  file.onchange=()=>{
    const selected=file.files[0];file.value='';
    if(selected){
      const task=load(selected).finally(()=>{if(pending===task)pending=undefined;});
      pending=task;
    }
  };
  session.signal.addEventListener('abort',()=>{
    version++;snapshot=null;checks=[];query.value='';file.value='';
    context.textContent='';document.getElementById('inventory')?.replaceChildren();
  },{once:true});
  if(session.saved||session.token)void request();
  else el('status').textContent='Sign in to load the inventory.';
  // Overview refreshes must not discard a manually opened snapshot in a
  // session that cannot read the private repo. Refresh inventory still retries.
  return {refresh:()=>request(),setChecks(rows){checks=rows;render();}};
}
