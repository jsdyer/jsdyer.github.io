// This path has no free-text fields. Keep the validators aligned with
// metrics/bridge.mjs. Consent is a client choice, not authentication.
const diagnosticSources=new Set(['app.js','app.mjs','main.js','main.mjs','model.js','model.mjs','index.js','index.mjs',
  'script.js','script.mjs','ui.js','ui.mjs','common.js','common.mjs','tool-metrics.js','tool-index.js','featured.js','inline','other-module']);
const diagnosticKinds=new Set(['TypeError','ReferenceError','RangeError','SyntaxError','URIError','EvalError','AggregateError','Error']);
async function browserDiagnostic(request,db,input){
  if(!onlyKeys(input,['type','tool','kind','source','line','column','via','consent','automated'])||
      input.consent!==true||typeof input.automated!=='boolean'||!known.has(input.tool)||
      ['noticeguide','pwncheck-kanon'].includes(input.tool)||!diagnosticKinds.has(input.kind)||
      !diagnosticSources.has(input.source)||!['error','rejection'].includes(input.via)||
      !Number.isSafeInteger(input.line)||input.line<1||input.line>1000000||
      !Number.isSafeInteger(input.column)||input.column<0||input.column>1000000)
    return errorResponse(400,'Invalid diagnostic.');
  const now=new Date(),stamp=now.getTime();
  if(!await allowed(db,request,now,'browser-error'))return errorResponse(429,'Please try again later.');
  const flagged=automationDetection(request,input.automated).family===null?0:1;
  await db.batch([
    db.prepare(`CREATE TABLE IF NOT EXISTS browser_error_days(
      day TEXT,tool TEXT,kind TEXT,source TEXT,line INTEGER,col INTEGER,via TEXT,
      events INTEGER,automated INTEGER,first_ms INTEGER,last_ms INTEGER,
      PRIMARY KEY(day,tool,kind,source,line,col,via)) WITHOUT ROWID`),
    db.prepare(`INSERT INTO browser_error_days(day,tool,kind,source,line,col,via,events,automated,first_ms,last_ms)
      VALUES(?,?,?,?,?,?,?,1,?,?,?) ON CONFLICT(day,tool,kind,source,line,col,via) DO UPDATE SET
      events=events+1,automated=automated+excluded.automated,
      first_ms=min(first_ms,excluded.first_ms),last_ms=max(last_ms,excluded.last_ms)`)
      .bind(dayOf(now),input.tool,input.kind,input.source,input.line,input.column,input.via,flagged,stamp,stamp)
  ]);
  return {status:204};
}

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
  const eventTime=new Date();
  const recorder={prepare,batch:statements=>Promise.all(statements.map(s=>s.run()))};
  const result=input?.type==='browser-error'?await browserDiagnostic(request,recorder,input):
    await storeEvent(request,{DB:recorder,edgeDB:env.DB,TOOL_REACH_KEY:env.TOOL_REACH_KEY},null,input,false,eventTime);
  if(items.length && !limit)throw new Error('Missing event limiter');
  const pulse=items.length&&input.type==='pageview'?
    [Math.floor(eventTime.getTime()/1000),input.tool,navigationKind(input.nav),automationDetection(request,input.automated).family||'unclassified']:null;
  return {result,items,limit,pulse};
}

// An ambiguous timeout can follow a commit. Reuse the exact same ID, bucket,
// and original reporting minute on the immediate retry and cron replay.
async function deliverVpsEvent(env,plan,request=null) {
  const reply=await vpsCall(env,plan);
  if(reply?.accepted===true && reply.limited!==true && typeof reply.duplicate==='boolean'){
    if(request&&reply.duplicate)meterRepeats.add(request);
    return true;
  }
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
// Single, account-independent admission budget for this reporting queue.
// The claim and insert share a transactional D1 batch. A denied claim
// cannot reuse the previous ticket, even with the same browser UUID.
const outageBudgetSchema=`CREATE TABLE IF NOT EXISTS vps_outage_days (
  day TEXT PRIMARY KEY, admissions INTEGER NOT NULL, ticket TEXT NOT NULL) WITHOUT ROWID`;
const outageAdmissions=1000;
async function queueVpsEvent(env,plan) {
  const created=Date.now(),iv=crypto.getRandomValues(new Uint8Array(12));
  const sealed=await crypto.subtle.encrypt(vpsEnvelope(iv,created,plan.id),await vpsOutboxKey(env),
    encoder.encode(JSON.stringify(plan)));
  const day=new Date(created).toISOString().slice(0,10),ticket=crypto.randomUUID();
  const writes=await outageDb(env).batch([outageDb(env).prepare(vpsOutboxSchema),outageDb(env).prepare(outageBudgetSchema),
    outageDb(env).prepare(`INSERT INTO vps_outage_days VALUES(?,1,?) ON CONFLICT(day) DO UPDATE SET
      admissions=admissions+1,ticket=excluded.ticket WHERE admissions<?`).bind(day,ticket,outageAdmissions),
    outageDb(env).prepare(`INSERT INTO vps_event_outbox SELECT ?,?,?,? FROM vps_outage_days
      WHERE day=? AND ticket=? RETURNING 1 AS saved`).bind(created,plan.id,iv.buffer,sealed,day,ticket)]);
  if(writes[3]?.results?.[0]?.saved!==1)throw Error('Reporting queue unavailable');
}
async function vpsEvent(request,env,input,originalId=null) {
  const {result,items,limit,pulse}=await vpsPlan(request,env,input);
  if(!items.length)return result;
  if(pulse)meterPages.add(request);
  const plan={op:'event',id:originalId||crypto.randomUUID(),items,limit,pulse};
  // A browser backup follows two failed attempts. Give the signed route
  // one chance before recording encrypted work. Legacy clients still get two.
  for(let attempt=0;attempt<(originalId?1:2);attempt++){
    try{
      return await deliverVpsEvent(env,plan,request)?result:errorResponse(429,'Please try again later.');
    }catch{}
  }
  try{
    await queueVpsEvent(env,plan);
    console.warn('Reporting event queued for retry');
    return originalId?{...result,status:202}:result;
  }catch{
    console.error('Reporting delivery and queue unavailable');
    return errorResponse(503,'Reporting unavailable. Please try again later.');
  }
}

async function drainVps(env,batched=false) {
  // Stay within the existing schedule and bound memory, D1 queries and CPU.
  for(let pass=0;pass<(batched?4:1);pass++){
    if(await drainVpsPage(env,batched))return true;
  }
  return false;
}
async function drainVpsPage(env,batched) {
  let rows;
  try{
    rows=(await outageDb(env).prepare(
      'SELECT created,id,iv,sealed FROM vps_event_outbox ORDER BY created,id LIMIT 16').all()).results;
  }catch(e){
    if(/no such table: (?:main\.)?vps_event_outbox\b/i.test(String(e)))return true;
    throw e;
  }
  if(!rows.length)return true;
  const key=await vpsOutboxKey(env),confirmed=[],plans=[];
  for(const {created,id,iv,sealed} of rows){
    try{
      const raw=await crypto.subtle.decrypt(vpsEnvelope(new Uint8Array(iv),created,id),key,new Uint8Array(sealed));
      const plan=JSON.parse(new TextDecoder().decode(raw));
      if(plan.op!=='event'||plan.id!==id)throw new Error('Invalid queued event');
      plans.push(plan);
    }catch{
      console.warn('Reporting queue replay incomplete');
      break;
    }
  }
  // The new receiver acknowledges a batch only after every ID has
  // durable storage or a definitive limiter rejection. A lost reply
  // leaves the original rows in D1, safe to replay with the same IDs.
  if(batched && plans.length && encoder.encode(JSON.stringify(plans)).length<900000){
    const ack=await vpsCall(env,{op:'events',plans});
    if(ack?.ids?.length!==plans.length||plans.some((p,i)=>ack.ids[i]!==p.id))
      throw Error('Incomplete replay acknowledgement');
    if(ack.limitedCount)console.warn('Queued reporting event rate limited',ack.limitedCount);
    for(const row of rows.slice(0,plans.length))confirmed.push(row);
  }else{
    for(const [index,plan] of plans.entries()){
      try{
        if(!await deliverVpsEvent(env,plan))console.warn('Queued reporting event rate limited');
        confirmed.push(rows[index]);
      }catch{break;}
    }
  }
  if(confirmed.length)await outageDb(env).batch(confirmed.map(row=>
    outageDb(env).prepare('DELETE FROM vps_event_outbox WHERE created=? AND id=?').bind(row.created,row.id)));
  return confirmed.length===rows.length && !await outageDb(env).prepare('SELECT 1 FROM vps_event_outbox LIMIT 1').first();
}
