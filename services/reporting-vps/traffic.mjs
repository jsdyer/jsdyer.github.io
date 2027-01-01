// Private VPS activity for RobotWatch. The counters start at Node, after Apache.
// No request identifiers or text go into a bucket. Public traffic, signed bridge
// work and outgoing poll refreshes are intentionally separate populations.
import {trustedPeer} from './public.mjs';

const bridge='/coolcode-intake/v1';
const outgoing='@poll-refresh';
const publicPaths=new Set(['/event','/poll','/total']);
const methods=new Set(['GET','POST','OPTIONS']);
const slot=ms=>Math.floor(ms/10000);
const schema=`CREATE TABLE IF NOT EXISTS _cc_intake_minutes(
  minute INTEGER,route TEXT,method TEXT,status INTEGER,calls INTEGER,sgSource INTEGER,
  PRIMARY KEY(minute,route,method,status)) WITHOUT ROWID;
  CREATE TABLE IF NOT EXISTS _cc_intake_coverage(
  minute INTEGER PRIMARY KEY,mask INTEGER,peak INTEGER,peakSecond INTEGER)`;

function persist(db,pending,init){
  db.exec('BEGIN IMMEDIATE');
  try{
    if(init)db.exec(schema);
    const add=db.prepare(`INSERT INTO _cc_intake_minutes VALUES(?,?,?,?,?,?)
      ON CONFLICT(minute,route,method,status) DO UPDATE SET
      calls=calls+excluded.calls,sgSource=sgSource+excluded.sgSource`);
    const mark=db.prepare(`INSERT INTO _cc_intake_coverage VALUES(?,?,?,?)
      ON CONFLICT(minute) DO UPDATE SET mask=mask|excluded.mask,
      peak=max(peak,excluded.peak),
      peakSecond=CASE WHEN excluded.peak>peak OR
        (excluded.peak=peak AND excluded.peakSecond<peakSecond)
        THEN excluded.peakSecond ELSE peakSecond END`);
    for(const [minute,b] of pending){
      for(const row of b.rows.values())add.run(minute,...row);
      mark.run(minute,b.mask,b.peak,b.peakSecond);
    }
    db.exec('COMMIT');
  }catch(err){
    if(db.isTransaction)db.exec('ROLLBACK');
    throw err;
  }
}

export function intakeTraffic(now=Date.now){
  const pending=new Map();
  let previous=now(),healthy=previous%10000===0,saved,connection,warned=false;
  function bucket(minute){
    if(!pending.has(minute)){
      // Keep memory bounded even if SQLite is unavailable. Lost observations
      // leave gaps in coverage. Never delay ingestion to recover diagnostics.
      if(pending.size>=5)pending.delete(pending.keys().next().value);
      pending.set(minute,{mask:0,peak:0,peakSecond:null,seconds:new Float64Array(60),rows:new Map()});
    }
    return pending.get(minute);
  }
  function add(route,method,status,sg){
    const second=Math.floor(now()/1000), b=bucket(Math.floor(second/60));
    const code=Number.isInteger(status)&&status>=100&&status<=599?status:0;
    const key=route+' '+method+' '+code;
    if(!b.rows.has(key))b.rows.set(key,[route,method,code,0,0]);
    const row=b.rows.get(key);
    row[3]++;
    if(sg)row[4]++;
    if(route===bridge||route===outgoing)return;
    const calls=++b.seconds[second%60];
    if(calls>b.peak){b.peak=calls;b.peakSecond=second;}
  }
  function observe(req,res){
    const h=req.headers;
    if(h.dnt==='1'||h['sec-gpc']==='1')return;
    const route=req.url===bridge||publicPaths.has(req.url)?req.url:'/other';
    const method=methods.has(req.method)?req.method:'OTHER';
    const sg=publicPaths.has(route)&&trustedPeer(h['x-cc-peer'])&&h['cf-ipcountry']==='SG';
    // The close event also covers a client leaving before the reply finished.
    // Status zero means no completed HTTP response.
    res.once('close',()=>add(route,method,res.writableFinished?res.statusCode:0,sg));
  }
  function refresh(status){add(outgoing,'GET',status,false);}
  // Called from the serialized two-second heartbeat, and before backup/exit.
  // Certify a ten-second slot only after observing it through the next boundary.
  function flush(db,force=false){
    const ms=now(),tick=slot(ms),last=slot(previous),minute=Math.floor(tick/6);
    const continuous=ms>=previous&&ms-previous<=5000;
    previous=ms;
    if(last!==tick){
      if(healthy&&continuous&&last+1===tick)bucket(Math.floor(last/6)).mask|=1<<(last%6);
      healthy=continuous;
    }else if(!continuous)healthy=false;
    if(!db||db.isTransaction||(!force&&tick===saved))return;
    saved=tick;
    bucket(minute);
    try{
      persist(db,pending,connection!==db);
      connection=db;
      warned=false;
      for(const [m,b] of pending){
        // Retain the live second histogram across a forced mid-second backup.
        if(m===minute)b.rows.clear();
        else pending.delete(m);
      }
    }catch{
      if(!warned)console.warn('Local intake observations delayed');
      warned=true;
    }
  }
  return {observe,refresh,flush};
}
