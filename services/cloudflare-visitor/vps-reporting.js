// This switch is deliberately all-or-nothing. An invalid secret is an error,
// never a reason to increment the old database after an ambiguous response.
function vpsConfig(env) {
  const [url,key,extra]=String(env.REPORTING_VPS).split('#');
  if(extra!==undefined||!/^https:\/\/[a-z0-9.-]+\/coolcode-intake\/v1$/.test(url)||!/^[0-9a-f]{64}$/.test(key))
    throw Error('Invalid reporting configuration');
  return {url,key};
}
async function vpsCall(env,payload) {
  const {url,key}=vpsConfig(env);
  const raw=JSON.stringify({v:1,...payload});
  const stamp=String(Date.now());
  const signature=ownerHex(await crypto.subtle.sign('HMAC',await cohortKey(key),encoder.encode(stamp+'\n'+raw)));
  const response=await fetch(url,{method:'POST',redirect:'manual',body:raw,
    signal:AbortSignal.timeout(payload.op==='event'?4500:payload.op==='overview'?6000:20000),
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
      const row=await env.DB.prepare('SELECT count(*) AS pending,min(created) AS oldest FROM vps_event_outbox').first();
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
    writes.push(env.DB.prepare('INSERT INTO '+table+'('+fields+') VALUES('+names.map(()=>'?').join(',')+
      ') ON CONFLICT(id) DO UPDATE SET '+names.slice(1).map(k=>k+'=excluded.'+k).join(',')+
      ' WHERE excluded.'+stamp+'>'+table+'.'+stamp).bind(...names.map(k=>row[k])));
  }
  if(writes.length)await env.DB.batch(writes);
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
  await checkD1Budget(env,now).catch(()=>console.warn('D1 usage check unavailable'));
  await requestHistory(env.DB,minute);
  await refreshCrawlerLists(env.DB,minute);
  await vpsReferenceData(env);
}
