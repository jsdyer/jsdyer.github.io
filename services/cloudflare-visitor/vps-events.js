// Run the same validators, classification and aggregation as the D1 writer.
// Only prepared aggregate changes and the hashed limiter leave the Worker.
// The VPS commits the limit with the durable inbox entry. A second
// transaction commits the receipt and all aggregate updates together.
async function vpsPlan(request,env,input) {
  const items=[];
  let limit=null;
  function prepare(sql,args=[]) {
    return {
      bind(...values) {return prepare(sql,values);},
      async first(column) {
        if(sql==='SELECT secret FROM salts WHERE day=?' && column==='secret'){
          const key=await cohortKey(vpsConfig(env).key);
          return ownerHex(await crypto.subtle.sign('HMAC',key,encoder.encode('cc-event-salt-v1|'+args[0])));
        }
        if(sql.startsWith('INSERT INTO event_limits(') && !limit && args.length===3){
          limit=args;
          return {hits:1};
        }
        if(sql==='SELECT fetched,prefixes FROM crawler_lists WHERE source=?')
          return env.DB.prepare(sql).bind(...args).first();
        throw new Error('Unhandled reporting read');
      },
      async run() {
        // JSON must round-trip all parameters. Never silently turn an
        // undefined value, non-finite number or binary argument into null.
        if(args.some(a=>a!==null && typeof a!=='string' && !Number.isFinite(a)))
          throw new Error('Unsupported reporting parameter');
        items.push([sql,args]);
        return {success:true,results:[]};
      }
    };
  }
  const recorder={prepare,batch:statements=>Promise.all(statements.map(s=>s.run()))};
  const result=await storeEvent(request,{DB:recorder,edgeDB:env.DB,TOOL_REACH_KEY:env.TOOL_REACH_KEY},null,input,false);
  if(items.length && !limit)throw new Error('Missing event limiter');
  const pulse=items.length&&input.type==='pageview'?
    [Math.floor(Date.now()/1000),input.tool,navigationKind(input.nav),automationDetection(request,input.automated).family||'unclassified']:null;
  return {result,items,limit,pulse};
}

// An ambiguous timeout can follow a commit. Reuse the exact same ID, bucket,
// and original reporting minute on the immediate retry and cron replay.
async function deliverVpsEvent(env,plan) {
  const reply=await vpsCall(env,plan);
  if(reply?.accepted===true && reply.limited!==true && typeof reply.duplicate==='boolean')return true;
  if(reply?.limited===true && reply.accepted!==true)return false;
  throw new Error('Missing reporting receipt');
}

// D1 stores only encrypted, unacknowledged operations during an outage.
// Drain with the original key before rotating the reporting secret.
const vpsOutboxSchema=`CREATE TABLE IF NOT EXISTS vps_event_outbox (
  created INTEGER NOT NULL, id TEXT NOT NULL, iv BLOB NOT NULL, sealed BLOB NOT NULL,
  PRIMARY KEY(created,id)) WITHOUT ROWID`;
async function vpsOutboxKey(env) {
  const key=await cohortKey(vpsConfig(env).key);
  const raw=await crypto.subtle.sign('HMAC',key,encoder.encode('cc-vps-outbox-v1'));
  return crypto.subtle.importKey('raw',raw,'AES-GCM',false,['encrypt','decrypt']);
}
function vpsEnvelope(iv,created,id) {
  return {name:'AES-GCM',iv,additionalData:encoder.encode('v1|'+created+'|'+id)};
}
async function queueVpsEvent(env,plan) {
  const created=Date.now(),iv=crypto.getRandomValues(new Uint8Array(12));
  const sealed=await crypto.subtle.encrypt(vpsEnvelope(iv,created,plan.id),await vpsOutboxKey(env),
    encoder.encode(JSON.stringify(plan)));
  const writes=await env.DB.batch([env.DB.prepare(vpsOutboxSchema),
    env.DB.prepare('INSERT INTO vps_event_outbox(created,id,iv,sealed) VALUES(?,?,?,?)')
      .bind(created,plan.id,iv.buffer,sealed)]);
  if(writes[1]?.success!==true)throw new Error('Reporting queue unavailable');
}
async function vpsEvent(request,env,input) {
  const {result,items,limit}=await vpsPlan(request,env,input);
  if(!items.length)return result;
  const plan={op:'event',id:crypto.randomUUID(),items,limit};
  for(let attempt=0;attempt<2;attempt++){
    try{
      return await deliverVpsEvent(env,plan)?result:errorResponse(429,'Please try again later.');
    }catch{}
  }
  try{
    await queueVpsEvent(env,plan);
    console.warn('Reporting event queued for retry');
    return result;
  }catch{
    console.error('Reporting delivery and queue unavailable');
    return errorResponse(503,'Reporting unavailable. Please try again later.');
  }
}

async function drainVps(env) {
  let rows;
  try{
    rows=(await env.DB.prepare(
      'SELECT created,id,iv,sealed FROM vps_event_outbox ORDER BY created,id LIMIT 16').all()).results;
  }catch(e){
    if(/no such table: (?:main\.)?vps_event_outbox\b/i.test(String(e)))return true;
    throw e;
  }
  if(!rows.length)return true;
  const key=await vpsOutboxKey(env),confirmed=[];
  for(const {created,id,iv,sealed} of rows){
    try{
      const raw=await crypto.subtle.decrypt(vpsEnvelope(new Uint8Array(iv),created,id),key,new Uint8Array(sealed));
      const plan=JSON.parse(new TextDecoder().decode(raw));
      if(plan.op!=='event'||plan.id!==id)throw new Error('Invalid queued event');
      // A definitive limiter rejection is terminal too. Never retry a
      // rejected event in a later bucket to get around the original cap.
      if(!await deliverVpsEvent(env,plan))console.warn('Queued reporting event rate limited');
      confirmed.push(env.DB.prepare('DELETE FROM vps_event_outbox WHERE created=? AND id=?').bind(created,id));
    }catch{
      console.warn('Reporting queue replay incomplete');
      break;
    }
  }
  if(confirmed.length)await env.DB.batch(confirmed);
  return confirmed.length===rows.length && !await env.DB.prepare('SELECT 1 FROM vps_event_outbox LIMIT 1').first();
}
