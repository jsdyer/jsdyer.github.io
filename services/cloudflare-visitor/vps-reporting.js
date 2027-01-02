// This switch is deliberately all-or-nothing. An invalid secret is an error,
// never a reason to increment the old database after an ambiguous response.
function vpsConfig(env) {
  const [url,key,extra]=String(env.REPORTING_VPS).split('#');
  if(extra!==undefined||!/^https:\/\/[a-z0-9.-]+\/coolcode-intake\/v1$/.test(url)||!/^[0-9a-f]{64}$/.test(key))
    throw Error('Invalid reporting configuration');
  return {url,key};
}
async function vpsCall(env,payload,timeout=0) {
  const {url,key}=vpsConfig(env);
  const raw=JSON.stringify({v:1,...payload});
  const stamp=String(Date.now());
  const signature=ownerHex(await crypto.subtle.sign('HMAC',await cohortKey(key),encoder.encode(stamp+'\n'+raw)));
  const response=await fetch(url,{method:'POST',redirect:'manual',body:raw,
    signal:AbortSignal.timeout(timeout||(payload.op==='event'?4500:payload.op==='overview'?6000:20000)),
    headers:{'Content-Type':'application/json','X-CC-Time':stamp,'X-CC-Signature':signature}});
  if(response.status===429 && payload.op==='event'){
    const result=await response.json();
    if(result.limited===true)return {limited:true};
  }
  if(response.status===400 && payload.op==='overview')return {upgrade:true};
  if(response.status!==200)throw Error('Reporting unavailable');
  return response.json();
}
// Owner-only summary. The emergency queue remains visible if the VPS
// is unreachable. Do not make a database failure look like an empty queue.
async function vpsOverview(env){
  async function outbox(){
    try{
      const row=await outageDb(env).prepare('SELECT count(*) AS pending,min(created) AS oldest FROM vps_event_outbox').first();
      if(Number.isSafeInteger(row?.pending)&&row.pending>=0&&
        (!row.pending||Number.isSafeInteger(row.oldest)))return {pending:row.pending,oldest:row.oldest};
    }catch(e){
      if(/no such table: (?:main\.)?vps_event_outbox\b/i.test(String(e)))return {pending:0,oldest:null};
    }
    return null;
  }
  const [edge,report]=await Promise.all([outbox(),env.REPORTING_VPS?
    vpsCall(env,{op:'overview'}).catch(()=>null):null]);
  return {checked:Date.now(),edge,report:report?.version===1?report:null,
    state:report?.version===1?'connected':report?.upgrade?'upgrade':env.REPORTING_VPS?'unreachable':'unconfigured'};
}
const vpsBindings=new WeakMap();
function reportingDb(env){
  if(!env.REPORTING_VPS)return env.DB;
  const prior=vpsBindings.get(env);
  if(prior)return prior;
  const refs=new WeakMap();
  function prepare(sql,args=[]){
    const statement={
      bind(...params){return prepare(sql,params);},
      async all(){return (await batch([statement]))[0];},
      async run(){return statement.all();},
      async first(field){
        const row=(await statement.all()).results[0];
        if(!row)return null;
        return field===undefined?row:row[field];
      }
    };
    refs.set(statement,[sql,args]);
    return statement;
  }
  async function batch(statements){
    // The only cross-store batches combine independent reads or housekeeping.
    // Never split a set of reporting increments between stores.
    const local=[],remote=[],positions=[];
    for(const statement of statements){
      const [sql,args]=refs.get(statement);
      if(/\b(?:edge_\w+|unusual_\w+|reports|api_\w+|crawler_lists|crawler_refresh|owner_traffic_exclusions)\b/i.test(sql)){
        positions.push([0,local.length]);
        local.push(args.length?env.DB.prepare(sql).bind(...args):env.DB.prepare(sql));
      }else{
        positions.push([1,remote.length]);
        remote.push([sql,args]);
      }
    }
    const sets=await Promise.all([local.length?env.DB.batch(local):[],
      remote.length?vpsCall(env,{op:'batch',items:remote}).then(data=>data.results):[]]);
    if(sets[1]?.length!==remote.length)throw Error('Incomplete reporting batch');
    return positions.map(([group,index])=>sets[group][index]);
  }
  const db={prepare,batch,vps:true};
  vpsBindings.set(env,db);
  return db;
}
async function publishVpsTotals(env,db){
  const specs=[
    ['public_page_totals','stamp','id,stamp,split,past,pastIncluded,first,last,views,fFirst,fLast,fViews'],
    ['counter_snapshot','checked','id,checked,first,last,eligible,toolShort,toolDistributed,siteShort,siteDistributed,kept']
  ];
  const rows=await db.batch(specs.map(([table,,fields])=>db.prepare('SELECT '+fields+' FROM '+table+' WHERE id=1')));
  const writes=[];
  for(const [i,[table,stamp,fields]] of specs.entries()){
    const row=rows[i].results[0];
    if(!row)continue;
    const names=fields.split(',');
    writes.push(outageDb(env).prepare('INSERT INTO '+table+'('+fields+') VALUES('+names.map(()=>'?').join(',')+
      ') ON CONFLICT(id) DO UPDATE SET '+names.slice(1).map(k=>k+'=excluded.'+k).join(',')+
      ' WHERE excluded.'+stamp+'>'+table+'.'+stamp).bind(...names.map(k=>row[k])));
  }
  if(writes.length)await outageDb(env).batch(writes);
}

// These edge-owned lists are small and contain no raw visitor addresses.
// Refresh on the existing schedule for browsers talking to Apache directly.
async function vpsReferenceData(env){
  const rules=await env.DB.prepare('SELECT id,digest,family,created,expires FROM owner_traffic_exclusions').all();
  await vpsCall(env,{op:'batch',items:[['DELETE FROM owner_traffic_exclusions',[]],
    ...rules.results.map(r=>['INSERT INTO owner_traffic_exclusions VALUES(?,?,?,?,?)',[r.id,r.digest,r.family,r.created,r.expires]])]});
  const sources=await env.DB.prepare('SELECT source,fetched,edition,prefixes FROM crawler_lists').all();
  if(sources.results.length)await vpsCall(env,{op:'batch',items:sources.results.map(r=>
    ['INSERT OR REPLACE INTO crawler_lists VALUES(?,?,?,?)',[r.source,r.fetched,r.edition,r.prefixes]])});
}

// Also exported in the private Docker image. Keep computationally expensive
// scoring next to SQLite, even when the free Worker request budget runs out.
async function vpsMaintenance(db,now,secret,phase){
  const minute=Math.floor(now.getTime()/minuteMs);
  if(phase!=='finish'){
    await refreshPageTotals(db,now);
    await saveRankings(db,minute);
    if(phase==='prepare')return;
    if(!secret)throw Error('Local review needs the matching key');
    await saveGrowth(db,minute,secret);
    await checkpointDistributed(db,minute,secret);
  }
  await archiveTraffic(db,minute);
  await db.batch(exclusionMaintenance(db,now.getTime()));
  await saveOwnerDays(db,minute);
  await preserveToolClaims(db,minute);
  await db.batch([...actionMaintenance(db,minute),...actionHistory(db,minute),...weekViewsMaintenance(db,minute)]);
  await recordHealth(db,'Archive heartbeat',now);
}
async function vpsScheduled(env,db,now,minute){
  if(!env.TOOL_REACH_KEY)throw Error('Statistics not configured');
  const reach=ownerHex(await crypto.subtle.digest('SHA-256',encoder.encode(env.TOOL_REACH_KEY)));
  const health=await vpsCall(env,{op:'ping',reach});
  if(!await drainVps(env,health?.batchEvents===true))throw Error('Reporting queue still pending');
  if(!health.ready)return;
  const review=await vpsCall(env,{op:'review',phase:'start'});
  if(!review.complete){
    // Short transitional phase before direct.py verifies the local reach key.
    await saveGrowth(db,minute,env.TOOL_REACH_KEY);
    await checkpointDistributed(db,minute,env.TOOL_REACH_KEY);
    await vpsCall(env,{op:'review',phase:'finish'});
  }
  await publishVpsTotals(env,db);
  await sealBotClaims(env,minute).catch(()=>console.warn("Bot case archive unavailable"));
  await saveRouteSample(env).catch(()=>console.warn("Route summary unavailable"));
  await checkD1Budget(env,now).catch(()=>console.warn('D1 usage check unavailable'));
  await requestHistory(env.DB,minute);
  await refreshCrawlerLists(env.DB,minute);
  await vpsReferenceData(env);
}

// A fixed vocabulary keeps unknown paths, credentials and request content out
// of the sample. Only two aggregate location counters, never an address.
const routeSchema=`CREATE TABLE IF NOT EXISTS worker_route_minutes(
  minute INTEGER,route TEXT,method TEXT,status INTEGER,calls INTEGER,singapore INTEGER,
  sgSource INTEGER,siteOrigin INTEGER,repeats INTEGER,pageviews INTEGER,
  PRIMARY KEY(minute,route,method,status)) WITHOUT ROWID`;
const routeIncrement=`INSERT INTO worker_route_minutes VALUES(?,?,?,?,1,?,?,?,?,?)
  ON CONFLICT(minute,route,method,status) DO UPDATE SET calls=calls+1,
  singapore=singapore+excluded.singapore,sgSource=sgSource+excluded.sgSource,
  siteOrigin=siteOrigin+excluded.siteOrigin,repeats=repeats+excluded.repeats,
  pageviews=pageviews+excluded.pageviews`;
// Count both public entry points in the same private VPS batch. Never persist a Host header.
const hostSchema=`CREATE TABLE IF NOT EXISTS worker_host_minutes(
  minute INTEGER,host TEXT,route TEXT,method TEXT,status INTEGER,calls INTEGER,sgSource INTEGER,
  PRIMARY KEY(minute,host,route,method,status)) WITHOUT ROWID`;
const hostIncrement=`INSERT INTO worker_host_minutes VALUES(?,?,?,?,?,1,?)
  ON CONFLICT(minute,host,route,method,status) DO UPDATE SET
  calls=calls+1,sgSource=sgSource+excluded.sgSource`;
// Preserve the original Claude-User minutes. New samples have exactly one
// canonical product. Only an aggregate leaves the edge, never the peer or UA.
const claimSchema=`CREATE TABLE IF NOT EXISTS worker_claim_minutes(
  minute INTEGER,host TEXT,method TEXT,target TEXT,status INTEGER,network TEXT,calls INTEGER,
  PRIMARY KEY(minute,host,method,target,status,network)) WITHOUT ROWID`;
const botClaimSchema=`CREATE TABLE IF NOT EXISTS worker_bot_minutes(
  minute INTEGER,bot TEXT,host TEXT,method TEXT,target TEXT,status INTEGER,network TEXT,calls INTEGER,
  PRIMARY KEY(minute,bot,host,method,target,status,network)) WITHOUT ROWID`;
const claimIncrement=`INSERT INTO worker_bot_minutes VALUES(?,?,?,?,?,?,?,1)
  ON CONFLICT(minute,bot,host,method,target,status,network) DO UPDATE SET calls=calls+1`;
const claimWindow=`(SELECT 'Claude-User' AS bot,host,method,target,status,network,calls
    FROM worker_claim_minutes WHERE minute>=? AND minute<?
  UNION ALL SELECT bot,host,method,target,status,network,calls
    FROM worker_bot_minutes WHERE minute>=? AND minute<?)`;
const claimLists=new WeakMap();
async function claimList(env,minute,source){
  if(!claimLists.has(env))claimLists.set(env,new Map());
  const lists=claimLists.get(env),prior=lists.get(source);
  if(prior&&prior.at<=minute&&minute<prior.until)return prior.row;
  // Never share a live fetch between Worker requests. A cold concurrent
  // lookup stays unknown. A failed refresh backs off for the current minute.
  lists.set(source,{at:minute,until:minute+1,row:null});
  const {results}=await vpsCall(env,{op:'batch',items:[
    ['SELECT fetched,prefixes FROM crawler_lists WHERE source=?',[source]]
  ]},1200);
  const row=results[0].results[0];
  if(row)lists.set(source,{at:minute,until:minute+5,row});
  return row;
}
async function recordWorkerSample(env,request,items,minute,host,path,status){
  const claim=workerClaim(request.headers.get('User-Agent'));
  if(claim){
    const method=['HEAD','GET'].includes(request.method)?request.method:'OTHER';
    const target=/\/\.env(?:\.[^/]*)?$/i.test(path)?'settings':path==='/robots.txt'?'robots':'other';
    const network=await crawlerVerdict(null,request,claim.source,minute,()=>claimList(env,minute,claim.source));
    items.push([botClaimSchema,[]],[claimIncrement,[minute,claim.bot,host,method,target,status,network]]);
  }
  return vpsCall(env,{op:'batch',items},2200);
}

// A whole intervening UTC day, then one immutable result per date. The
// private empty marker advances the cursor. It is not evidence of zero traffic.
const botFirstDay=Date.parse('2027-01-02T00:00:00Z')/86400000;
const botDay=n=>new Date(n*86400000).toISOString().slice(0,10);
const workerBotDaySchema='CREATE TABLE IF NOT EXISTS worker_bot_days(day TEXT PRIMARY KEY,cases TEXT NOT NULL) WITHOUT ROWID';
function safeBotCase({bot,outside,settings}){
  if(!workerClaimSources.has(bot)||!Number.isSafeInteger(outside)||outside<10)throw Error('Unexpected bot aggregate');
  const show=Number.isSafeInteger(settings)&&settings>=0&&settings<=outside&&
    (settings===0||settings>=10)&&(outside===settings||outside-settings>=10);
  return {source:'worker',bot,outside,settings:show?settings:null};
}
async function sealBotClaims(env,minute){
  const limit=Math.floor(minute/1440)-2;
  const {results}=await vpsCall(env,{op:'batch',items:[[claimSchema,[]],[botClaimSchema,[]],[workerBotDaySchema,[]],
    ['SELECT max(day) AS last FROM worker_bot_days',[]]]});
  const last=results[3].results[0].last;
  const start=last?Date.parse(last+'T00:00:00Z')/86400000+1:botFirstDay;
  const items=[];
  for(let n=start;n<=limit&&n<start+7;n++){
    const a=n*1440,b=a+1440;
    items.push([`SELECT bot,sum(calls) AS outside,sum(CASE WHEN target='settings' THEN calls ELSE 0 END) AS settings
      FROM ${claimWindow} WHERE network='outside' GROUP BY bot HAVING sum(calls)>=10 ORDER BY bot`,[a,b,a,b]]);
  }
  if(!items.length)return;
  const batch=await vpsCall(env,{op:'batch',items});
  await vpsCall(env,{op:'batch',items:batch.results.map(({results:rows},i)=>[
    'INSERT OR IGNORE INTO worker_bot_days(day,cases) VALUES(?,?)',
    [botDay(start+i),JSON.stringify(rows.map(safeBotCase))]])});
}
async function botClaimFeed(env,minute=Math.floor(Date.now()/60000)){
  const limit=Math.floor(minute/1440)-2,days=[];
  if(limit>=botFirstDay){
    const {results}=await vpsCall(env,{op:'batch',items:[
      ['SELECT day,cases FROM worker_bot_days WHERE day>=? AND day<=? ORDER BY day DESC LIMIT 60',
        [botDay(botFirstDay),botDay(limit)]]]});
    for(const {day,cases} of results[0].results){
      if(!/^\d{4}-\d{2}-\d{2}$/.test(day)||botDay(Date.parse(day)/86400000)!==day)throw Error('Invalid date');
      const clean=JSON.parse(cases).map(safeBotCase);
      if(clean.length)days.push({day,cases:clean});
    }
  }
  return {body:{version:1,days},headers:{'Cache-Control':'public, max-age=900'}};
}
const meterRepeats=new WeakSet(),meterPages=new WeakSet();
let routeBusy=0,routeRetryAfter=0;
function meterRoute(request,env,ctx,started,status){
  if(!ctx?.waitUntil||!env.REPORTING_VPS||!request.cf?.colo||routeBusy>=8||Date.now()<routeRetryAfter||
    request.headers.get('Sec-GPC')==='1'||request.headers.get('DNT')==='1')return;
  const {pathname:path,hostname}=new URL(request.url);
  const host=hostname==='api.coolcode.ca'?'api':
    hostname==='coolcode-visitor-api.jeffdyer.workers.dev'?'original':'other';
  const route=monitoredRoutes.has(path)||publicCatalogues.has(path)||
    ['/event','/event-backup','/report','/poll','/registry','/registry/pages','/health',
      '/public/open-reviews','/public/distributed-cases','/public/bot-claims'].includes(path)?path:
    path.startsWith('/admin/')?'/admin':path.startsWith('/exports/charityflows/')?'/exports':'/other';
  const method=['GET','OPTIONS','POST'].includes(request.method)?request.method:'OTHER';
  const args=[Math.floor(started/60000),route,method,status,Number(request.cf.colo==='SIN'),
    Number(request.cf.country==='SG'),Number(request.headers.get('Origin')===ORIGIN),
    Number(meterRepeats.has(request)),Number(meterPages.has(request))];
  // Never retry diagnostics, wait on them in the response path, or feed them
  // to the emergency event queue. Back off locally if the VPS stops answering.
  const items=[[routeSchema,[]],[routeIncrement,args],
    [hostSchema,[]],[hostIncrement,[args[0],host,route,method,status,args[5]]]];
  if(route==='/event'&&status===204&&(method==='POST'||method==='OPTIONS')){
    items.push([olderSchema,[]],olderShape(request,args[0],args[4],args[5]));
  }
  routeBusy++;
  ctx.waitUntil(recordWorkerSample(env,request,items,args[0],host,path,status)
    .catch(()=>{routeRetryAfter=Date.now()+60000;}).finally(()=>{routeBusy--;}));
}
async function routeSample(env,range,now=Date.now()){
  const end=(Math.floor(now/60000)+1)*60000,start=end-(range==='1h'?60:1440)*60000;
  const {results}=await vpsCall(env,{op:'batch',items:[[routeSchema,[]],
    [`SELECT route,method,status,SUM(calls) AS calls,SUM(singapore) AS singapore,SUM(sgSource) AS sgSource,
      SUM(siteOrigin) AS siteOrigin,SUM(repeats) AS repeats,SUM(pageviews) AS pageviews,MIN(minute) AS firstMinute
      FROM worker_route_minutes WHERE minute>=? AND minute<? GROUP BY route,method,status ORDER BY calls DESC LIMIT 512`,
    [start/60000,end/60000]],[olderSchema,[]],
    [`SELECT kind,format,SUM(calls) AS calls,SUM(singapore) AS singapore,SUM(sgSource) AS sgSource
      FROM worker_legacy_minutes WHERE minute>=? AND minute<? GROUP BY kind,format ORDER BY calls DESC`,
    [start/60000,end/60000]],[hostSchema,[]],
    [`SELECT host,sum(calls) AS calls,sum(CASE WHEN route='/event' THEN calls ELSE 0 END) AS events,
      sum(CASE WHEN route='/event-backup' THEN calls ELSE 0 END) AS backups,
      sum(sgSource) AS sgSource,min(minute) AS firstMinute,max(minute) AS lastMinute
      FROM worker_host_minutes WHERE minute>=? AND minute<? AND host IN ('api','original','other')
      GROUP BY host ORDER BY host`,[start/60000,end/60000]],[claimSchema,[]],
    [botClaimSchema,[]],
    [`SELECT bot,host,method,target,status,network,sum(calls) AS calls FROM ${claimWindow}
      GROUP BY bot,host,method,target,status,network ORDER BY calls DESC LIMIT 512`,
    [start/60000,end/60000,start/60000,end/60000]]]});
  const rows=results[1].results;
  return {version:1,start,end,legacy:results[3].results,hosts:results[5].results,claims:results[8].results,
    first:rows.length?Math.min(...rows.map(r=>r.firstMinute))*60000:null,
    rows:rows.map(({firstMinute,...rest})=>rest)};
}
// One rolling owner-only summary on the existing quarter-hour schedule.
// No D1 work on the HTTP path. Retain the previous timestamp on failure.
async function saveRouteSample(env){
  const data=await routeSample(env,'1h');
  if(!data.rows.length)return;
  await env.DB.batch([env.DB.prepare('CREATE TABLE IF NOT EXISTS worker_route_status(id INTEGER PRIMARY KEY,sample TEXT)'),
    env.DB.prepare('INSERT INTO worker_route_status VALUES(1,?) ON CONFLICT(id) DO UPDATE SET sample=excluded.sample')
      .bind(JSON.stringify(data))]);
}

// Characterize the older endpoint without keeping headers or event bodies.
// An OPTIONS call can be created directly. It need not have a matching POST.
const olderKinds=new WeakMap();
const olderSchema=`CREATE TABLE IF NOT EXISTS worker_legacy_minutes(
  minute INTEGER,kind TEXT,format TEXT,calls INTEGER,singapore INTEGER,sgSource INTEGER,
  PRIMARY KEY(minute,kind,format)) WITHOUT ROWID`;
function olderShape(request,minute,singapore,source){
  const preflight=request.method==='OPTIONS';
  const names=request.headers.get('Access-Control-Request-Headers')?.trim().toLowerCase();
  const format=preflight?(!names?'none':names==='content-type'?'content-type':'other-header'):
    ({'text/plain':'plain','application/json':'json'}[(request.headers.get('Content-Type')||'').split(';')[0].trim().toLowerCase()]);
  const kind=preflight?'preflight':olderKinds.get(request);
  const tag=['pageview','tool-activity','tool-action','engaged','impression','click','suggestion',
    'old-web','missing','browser-error'].includes(kind)?kind:(preflight?'preflight':'other');
  return [`INSERT INTO worker_legacy_minutes VALUES(?,?,?,1,?,?) ON CONFLICT(minute,kind,format)
    DO UPDATE SET calls=calls+1,singapore=singapore+excluded.singapore,sgSource=sgSource+excluded.sgSource`,
    [minute,tag,format==='json'||format==='plain'||preflight?format:'other',singapore,source]];
}
