import {initializeInventory} from './credential-inventory.mjs';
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
const category=s=>['missing','rejected'].includes(s)?'credentials':s==='setup'||s==='pending'?'setup':s==='ok'?'pass':s==='upstream'?'upstream':'other';
const src=['ok','missing','rejected','quota','upstream','invalid','pending'];

const expiryLabels={
  within60:'within 60 days',within30:'within 30 days',within14:'within 14 days',
  within7:'within 7 days',expired:'expired',over60:'more than 60 days remaining',unknown:'unknown'
};
const expiring=r=>r.key==='AEMET_API_KEY' && ['within60','within30','within14','within7','expired'].includes(r.expiryWindow);
const missingText=(row,keys)=>'Missing '+keys.join(', ')+'. Check the '+((row.location??row.host)==='github'?'repository':'Worker')+' secrets.';

export function readReceipt(spec,received,prior,now=Date.now(),saved=false,specs=[spec]){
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
  if(status==='ok'){
    // A partial or mismatched response cannot clear a failed pair.
    for(const [id,product,peer,,where] of specs){
      if(id!==tool||product!==label||where!==location||peer===key)continue;
      const other=received.filter(r=>r?.key===peer);
      if(other.length!==1||other[0].status!=='ok'||stamp(other[0].checkedAt)!==checked||
          stamp(other[0].lastSuccessAt)!==checked)status='unreadable';
    }
  }
  const ignored=['rollback','unreadable'].includes(status);
  const checkedAt=(!ignored&&checked)||prior?.checkedAt||(saved?checked:null);
  const lastSuccessAt=((!ignored||saved)&&last&&!(Date.parse(last)<Date.parse(prior?.lastSuccessAt)))?last:prior?.lastSuccessAt||null;
  if(status==='ok'&&now-Date.parse(checkedAt)>hours*3600000)status='stale';
  if(status==='ok')blocked=null;
  else if(saved&&faults.includes(raw.blocked))blocked=raw.blocked;
  if(status==='missing'&&location!=='github'&&!lastSuccessAt&&!blocked)status=key==='OPENFIGI_API_KEY'?'optional':'setup';
  if(fail(status)&&(category(blocked)!=='credentials'||category(status)==='credentials'))blocked=status;
  const hint=(ignored&&prior?prior:raw).expiryWindow;
  const expiryWindow=key==='AEMET_API_KEY'&&typeof hint==='string'&&Object.hasOwn(expiryLabels,hint)?hint:null;
  const httpStatus=fail(status)&&Number.isInteger(raw.httpStatus)&&raw.httpStatus>=400&&raw.httpStatus<=599?raw.httpStatus:null;
  const reason=tool==='exportneighbours'&&key==='WTO_API_KEY'&&status==='invalid'&&
    ['old_series','missing_series','insufficient_pairs','coverage_regression'].includes(raw.reason)?raw.reason:null;
  return {tool,label,key,hours,location,status,checkedAt,lastSuccessAt,blocked,expiryWindow,httpStatus,...(reason?{reason}:{})};
}

// Each pair authenticates one request. Keep every name searchable without counting the error twice.
export function providerRows(rows,now=Date.now()){
  const grouped=new Map();
  for(const row of rows){
    const id=JSON.stringify([row.tool,row.label,row.location??row.host]);
    if(!grouped.has(id))grouped.set(id,[]);
    grouped.get(id).push(row);
  }
  return [...grouped.values()].map(group=>{
    if(group.length===1)return group[0];
    const missing=group.filter(r=>r.status==='missing').map(r=>r.key);
    const first=group.slice().sort((a,b)=>rank(statusOf(a,now))-rank(statusOf(b,now)))[0];
    const row=group.find(r=>r.status==='missing')||first;
    const last=group[0].lastSuccessAt;
    const detail=missing.length?missingText(row,missing):row.detail;
    return {...row,key:group.map(r=>r.key).join(' + '),missing,detail,
      lastSuccessAt:group.every(r=>r.lastSuccessAt===last)?last:null};
  });
}

function guidance(row,s){
  if(s==='invalid'&&row.reason&&row.key==='WTO_API_KEY'){
    const why={old_series:'The newest matched year is too old.',missing_series:'A required trade series is missing.',
      insufficient_pairs:'Too few annual pairs matched.',coverage_regression:'Matched coverage dropped below the previous edition.'};
    if(Object.hasOwn(why,row.reason))return why[row.reason]+' Both WTO queries returned data. Check coverage in the status file before changing the key.';
  }
  if(row.missing?.length)return missingText(row,row.missing);
  if(s==='rejected'&&row.key==='SWISS_GTFS_RT_TOKEN')return 'Check the Swiss GTFS-RT trip updates token for tedp_gtfs_rt_plan in the mobility Worker. Use the raw token without its hash or Bearer prefix.';
  if(s==='rejected'&&row.key==='SPTRANS_API_TOKEN')return 'Check the São Paulo Olho Vivo application token. The collector signs in to SPTrans before fetching positions.';
  if(s==='rejected'&&row.key==='IDFM_PRIM_API_KEY')return 'Check the Île-de-France Mobilités PRIM dynamic API token. The dataset token is separate.';
  if(s==='rejected'&&row.key==='TRAFIKLAB_REALTIME_API_KEY')return 'Use the Trafiklab Realtime APIs product for Gothenburg. The GTFS and KoDa keys serve different products.';
  if(s==='ok'&&row.key==='GOLEMIO_API_TOKEN')return 'The Prague request included the token. This public feed can also work anonymously, so the response alone cannot confirm token validity.';
  if(s==='rejected'&&row.key==='AT_NZ_API_KEY')return 'Check the Auckland Transport Realtime subscription. Use one raw key without the header name.';
  if(s==='rejected'&&row.key==='GOLEMIO_API_TOKEN')return 'Check the Golemio PID token for public transport. Use the token without X-Access-Token.';
  if(s==='rejected'&&row.key==='WMATA_API_KEY')return 'Check the Washington Metrobus GTFS Realtime subscription and use one WMATA key.';
  if(s==='rejected'&&row.key==='TFNSW_API_KEY')return 'Check the Transport for NSW bus position subscription. The collector adds apikey. Water and fuel use separate services.';
  if(s==='ok'&&row.key==='DATA_GOV_SG_API_KEY')return 'The request included a key and returned valid metadata. Check the API Keys dashboard for the tier and expiry in Singapore time.';
  if(s==='ok'&&row.key==='IFIXIT_API_KEY')return 'The request included a key and the appliance checks passed. Public reads may also work without authentication until 1 January 2027.';
  if(s==='rejected'&&row.key==='AIRNOW_API_KEY')return 'Check the AirNow web service key in Air Pair. Taiwan MOENV uses a separate key.';
  if(s==='rejected'&&row.key==='DATA_GOV_SG_API_KEY')return 'Check the data.gov.sg API Keys dashboard for expiry and the selected key. Enter the key without a header name.';
  if(s==='rejected'&&row.key==='IFIXIT_API_KEY')return 'Check the iFixit API key in your profile. Store only the key. The collector adds the Bearer prefix.';
  if(s==='rejected'&&row.key==='CINII_APP_ID')return 'Check the CiNii Research application ID. Store only the ID, without appid= or the request URL.';
  if(s==='rejected'&&row.key==='BCCH_API_TOKEN')return 'Check the BDE token in My Account and its expiry date. Extend a valid token or renew an expired one and update the GitHub secret.';
  if(s==='rejected'&&row.key==='TCMB_EVDS_API_KEY')return 'Check the EVDS3 API key in your profile. Save the key alone. BankRate Lab adds the request header.';
  if(s==='rejected'&&row.key==='CANLII_API_KEY')return 'Check CanLII caseBrowse access in the Reference Worker. Save the API key alone. The survey remains available independently.';
  if(s==='rejected'&&row.key==='FREESOUND_API_KEY')return 'Check the Freesound API key in the Reference Worker. Use the API key from the same application. The Worker adds the Token prefix.';
  if(s==='rejected'&&row.key==='GEOAPIFY_API_KEY')return 'Check the Geoapify geocoding key and its permitted origins in the Reference Worker. Requests come from the Worker.';
  if(s==='rejected'&&row.key==='BOT_STATS_TOKEN')return 'Check the Statistics Plan token in datadrawer. Interest Rates and Exchange Rates use separate subscriptions.';
  if(s==='upstream'&&row.key==='BOT_STATS_TOKEN'&&Date.parse(row.checkedAt)>=Date.parse('2026-12-31T03:00:00Z')&&Date.parse(row.checkedAt)<Date.parse('2027-01-04T01:00:00Z'))return 'This check fell inside the Bank of Thailand maintenance window ending 4 January 2027 at 01:00 UTC. Check the next run before replacing the token. The saved table remains available.';
  if(s==='rejected'&&row.key==='BOT_RATES_TOKEN')return 'Check the Interest Rates Plan token in bankrates. The Exchange Rates Plan uses a separate token.';
  if(s==='rejected'&&row.key==='BOT_FX_TOKEN')return 'Check the Exchange Rates Plan token in fxreceipt. The Interest Rates Plan uses a separate token.';
  if(s==='rejected'&&row.key==='IATI_API_KEY')return 'Confirm the IATI Datastore subscription is active and use one subscription key from the API Gateway.';
  if(s==='rejected'&&row.key==='SOLAR_SYSTEM_API_KEY')return 'Use the Solar System OpenData token alone. The collector adds the Bearer prefix.';
  if(s==='rejected'&&row.key==='TRAFIKLAB_REGIONAL_STATIC_KEY')return 'Check the GTFS Regional Static key. This check uses the regional timetable product.';
  if(s==='rejected'&&row.key==='TRAFIKLAB_REGIONAL_RT_KEY')return 'Check the GTFS Regional Realtime key and operator access. The KoDa and Sweden 3 products use separate subscriptions.';
  if(s==='rejected'&&row.key==='TRIMET_APP_ID')return 'Check the Portland developer appID and access to the Arrivals web service.';
  if(s==='rejected'&&row.key==='DIGITRANSIT_SUBSCRIPTION_KEY')return 'Check that the Digitransit subscription key is active for HSL routing queries.';
  if(s==='rejected'&&row.key==='TRAFIKLAB_SWEDEN3_STATIC_KEY')return 'Use the GTFS Sweden 3 Static subscription for the national timetable. GTFS Regional and KoDa use different keys.';
  if(s==='rejected'&&row.key==='TRAFIKLAB_SWEDEN3_RT_KEY')return 'Check the GTFS Sweden 3 Realtime subscription for SL trip updates. The Regional subscription covers a different feed.';
  if(s!=='rejected'||!row.missing)return states[s][1];
  if(row.key.includes('MONTEVIDEO_TRANSPORT_CLIENT_ID'))return 'Check that both fields come from the Montevideo Transporte Público application in Transit Receipt. The Playas application has separate credentials.';
  if(row.key.includes('BARENTSWATCH_CLIENT_ID'))return 'Copy the full Client ID shown on MyPage, including any prefix, and its matching client secret. Polar lows require the general api scope. The AIS client is separate.';
  if(row.key.includes('MONTEVIDEO_BEACHES_CLIENT_ID'))return 'Check that both fields come from the Montevideo Playas application in Beach Sheet. The bus collector uses separate credentials.';
  if(row.key.includes('RTE_CLIENT_ID'))return 'Use the raw client ID and secret from the same RTE application. Check its Actual Generation subscription. Leave out Basic and base64 encoding.';
  if(row.key.includes('NSW_FUEL_API_KEY'))return 'Use the API key and secret from the same NSW Fuel application. Leave out the combined Authorization Header and WaterInsights credentials.';
  if(row.key.includes('NSW_WATER_API_KEY'))return 'Use the API key and secret from the same WaterInsights application. Leave out the combined Authorization Header.';
  if(row.key.includes('DB_CLIENT_ID'))return 'Check both Deutsche Bahn application fields and the FaSta subscription in the mobility Worker.';
  if(row.key.includes('SCHIPHOL_CLIENT_ID'))return 'Check both Schiphol OAuth application fields and Public Flight API access in the mobility Worker.';
  return 'Access refused for the pair. Check both credentials and the product subscription.';
}

function statusLabel(row,state){
  if(state==='invalid'&&row.reason&&row.key==='WTO_API_KEY')return 'WTO coverage incomplete';
  return states[state][0]+(row.httpStatus&&row.status===state?' (HTTP '+row.httpStatus+')':'');
}

export function providerSummary(data,now=Date.now()){
  const {rows,at}=data, late=!stamp(at)||now-Date.parse(at)>7200000||Date.parse(at)>now+300000;
  const ordered=providerRows(rows,now).sort((a,b)=>rank(statusOf(a,now))-rank(statusOf(b,now)));
  const failures=ordered.filter(r=>fail(statusOf(r,now)));
  const waiting=ordered.filter(r=>needs(statusOf(r,now))||expiring(r));
  const info=data.inventory;
  const pagesWarning=info?.pagesFailed?(info.pagesFailed===1?'A Pages production check failed.':info.pagesFailed+' Pages production checks failed.')+' Review the Cloudflare entries in the private inventory.':'';
  const renewal=info?.unavailable?'Private inventory unavailable.'+(info.reason?' '+info.reason:''):info?.gaps?'Inventory incomplete.':
    info&&now-Date.parse(info.at)>48*3600000?'Private renewal report overdue.':
    info?.alerts?info.alerts+' inventory entries flagged.':'';
  const warning=late?'Monitor overdue or unavailable. Last recorded results are shown.':'';
  const failed=failures.length+(info?.pagesFailed||0);
  const onlyOutages=failed>0&&!info?.pagesFailed&&failures.every(r=>statusOf(r,now)==='upstream');
  const breakdown=[failures.length&&failures.length+' failed',waiting.length>failures.length&&(waiting.length-failures.length)+' need setup or review'].filter(Boolean).join(' · ');
  return {level:info?.urgent||failed||ordered.some(r=>expiring(r)&&r.expiryWindow==='expired')?'urgent':late||renewal||waiting.length?'review':'quiet',
    label:onlyOutages?failed+(failed===1?' provider issue':' provider issues'):failed?failed+' failed':late?'Unknown':waiting.length?waiting.length+' to review':renewal?'Check inventory':'Clear',
    text:waiting.slice(0,3).map(r=>r.label+' · '+(expiring(r)&&!needs(statusOf(r,now))?'Expiry '+expiryLabels[r.expiryWindow]:statusLabel(r,statusOf(r,now)))+' · '+r.key).join('\n')||
      (pagesWarning?'Check the production deployment and reported cause.':late?'No current verification.':'No credential failures in the recorded checks.'),
    note:(info?.confirmed?info.confirmed+' confirmed locations · ':'')+rows.length+' credentials · '+ordered.length+' provider check'+(ordered.length===1?'':'s')+(breakdown?' · '+breakdown:'')+' · '+when(at),warning:[pagesWarning,warning,renewal].filter(Boolean).join(' ')};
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
  let data=null,seq=0,register;
  const inventory=initializeInventory(session,titles,info=>{
    register=info;
    if(data){notify({...data,inventory:info});paint();}
  });
  const manifest=request('./provider-keys.json',session);
  function paint(){
    if(session.signal.aborted)return;
    inventory.setChecks((data?.rows||[]).map(row=>{
      const state=statusOf(row,Date.now());
      return {...row,state,display:statusLabel(row,state),failed:fail(state),attention:needs(state)};
    }));
    if(!data){
      el('summary').textContent='No usable API monitor results.';
      el('alert').textContent='API health is unknown. Check the monitor or read the latest receipts.';
      el('results').replaceChildren();return;
    }
    const now=Date.now(),summary=providerSummary({...data,inventory:register},now);
    el('summary').textContent=(data.direct?'Direct provider tests · ':'Saved monitor · ')+summary.note;
    const checks=providerRows(data.rows,now);
    const failures=checks.filter(r=>fail(statusOf(r,now))).length;
    const renewal=checks.find(expiring);
    el('alert').textContent=[summary.warning,renewal?'Review AEMET renewal. Last expiry estimate · '+expiryLabels[renewal.expiryWindow]+'.':'',failures?failures+(failures===1?' provider check failed.':' provider checks failed.')+' Review the cause below before replacing a key.':''].filter(Boolean).join(' ');
    const list=document.createDocumentFragment(),q=search.value.trim().toLowerCase();
    const rows=checks.sort((a,b)=>rank(statusOf(a,now))-rank(statusOf(b,now)));
    for(const r of rows){
      const s=statusOf(r,now),github=r.location==='github';
      if(filter.value!=='all'&&!(filter.value==='attention'&&(needs(s)||expiring(r)))&&filter.value!==category(s))continue;
      const title=titles.get(r.tool)||r.tool,location=github?'jsdyer/'+r.tool:host(r.location);
      if(![title,r.key,location,r.label,s].join(' ').toLowerCase().includes(q))continue;
      const row=child('article',''),identity=child('div',''),message=child('div',''),actions=child('div','');
      row.dataset.level=fail(s)||r.expiryWindow==='expired'?'urgent':needs(s)||expiring(r)?'review':'quiet';
      identity.append(child('strong',statusLabel(r,s)),child('b',r.label+' · '+title),child('code',r.key),child('small',location));
      const extra=s!==r.status?' Latest receipt · '+statusLabel(r,r.status)+'.':'';
      const help=guidance(r,s);
      message.append(child('div',help+extra),
        child('small','Last attempt · '+when(r.checkedAt)),child('small','Last success · '+when(r.lastSuccessAt)));
      if(r.expiryWindow)message.append(child(expiring(r)?'b':'small','Expiry estimate at last check · '+expiryLabels[r.expiryWindow]));
      if(r.checkedAt&&now-Date.parse(r.checkedAt)>r.hours*3600000&&s!=='stale')message.append(child('b','Check also overdue'));
      const repo='https://github.com/jsdyer/'+r.tool;
      if(github){
        const flow=({lakeprofiles:'api-refresh',unexplainedfiles:'api-refresh','census-lens':'api-refresh',exportneighbours:'wto',fuelwindow:'fuelcheck','inflation-basket':'inegi',beachsheet:'montevideo'})[r.tool]||'pages';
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
      const old=data?.rows.find(r=>r.key===key&&r.tool===tool&&r.location===h);
      return readReceipt(spec,direct?docs.get(url(tool,h)):saved?v.credentials:null,old,now,!direct,specs);
    });
    data={rows,at,direct};notify({...data,inventory:register});paint();
  }
  latest.onclick=async()=>{latest.disabled=true;try{await update(null,true);}finally{latest.disabled=false;}};
  filter.onchange=paint;search.oninput=paint;
  const timer=setInterval(()=>{if(data&&el('key-panel').open)paint();},60000);
  session.signal.addEventListener('abort',()=>clearInterval(timer),{once:true});
  return {update,refreshInventory:inventory.refresh};
}
