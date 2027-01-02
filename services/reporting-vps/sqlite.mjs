// In-process binding for trusted SQL from the existing CoolCode Workers.
// The caller owns the DatabaseSync connection and serializes outer transactions.
// No SQL or credentials cross a network boundary here.
import {DatabaseSync} from 'node:sqlite';
import {deflateSync,inflateSync} from 'node:zlib';
import {readFileSync,writeFileSync,renameSync,lstatSync,unlinkSync} from 'node:fs';

function value(input) {
  if (input === null || typeof input === 'string' || input instanceof Uint8Array) return input;
  if (input instanceof ArrayBuffer) return new Uint8Array(input);
  if (typeof input === 'boolean') return Number(input);
  if (typeof input === 'number' && Number.isFinite(input)) {
    if (!Number.isInteger(input)) return input;
    if (Number.isSafeInteger(input)) return BigInt(input);
  }
  throw new TypeError('Unsupported SQLite parameter');
}

export function d1(database, metadata=false) {
  const statements = new WeakMap();
  function execute(statement, mode, option) {
    const bound = statements.get(statement);
    if (!bound) throw new TypeError('Statement belongs to a different binding');
    // Compile only at execution. A previous statement in this same batch
    // may have created the table or view referenced by this one.
    const sql = database.prepare(bound.query);
    try {
      if (mode === 'first') {
        const row = sql.get(...bound.args);
        if (!row) return null;
        if (option === undefined) return {...row};
        if (!Object.hasOwn(row, option)) throw new Error('Missing result column');
        return row[option];
      }
      if (mode === 'raw') {
        sql.setReturnArrays(true);
        const rows = sql.all(...bound.args);
        if (option?.columnNames) rows.unshift(sql.columns().map(column => column.name));
        return rows;
      }
      // Drain RETURNING too. The Worker uses the result of conditional
      // inserts and updates to decide which other work is eligible.
      const results = sql.all(...bound.args).map(row => ({...row}));
      if (metadata) {
        // changes() is sticky after reads and DDL. Only expose it for DML.
        const changes = /^\s*(INSERT|UPDATE|DELETE|REPLACE)\b/i.test(bound.query)
          ? database.prepare('SELECT changes() n').get().n : 0;
        return {success: true, results, meta:{changes}};
      }
      return {success: true, results};
    } finally {
      sql.close?.();
    }
  }

  function prepare(query, args = []) {
    const statement = {
      bind(...params) { return prepare(query, params.map(value)); },
      async all() { return execute(statement, 'all'); },
      async run() { return execute(statement, 'run'); },
      async first(column) { return execute(statement, 'first', column); },
      async raw(options) { return execute(statement, 'raw', options); }
    };
    statements.set(statement, {query, args});
    return statement;
  }

  return {
    prepare(query) { return prepare(query); },
    async batch(items) {
      // A savepoint also works within an outer receipt + counter transaction.
      // Keep the entire batch synchronous until release, including error paths.
      database.exec('SAVEPOINT cc_worker_batch');
      try {
        const results = items.map(item => execute(item, 'all'));
        database.exec('RELEASE cc_worker_batch');
        return results;
      } catch (error) {
        // SQLite can roll back the entire transaction on an I/O failure.
        // A second rollback would hide the original failure and its code.
        if (database.isTransaction) database.exec('ROLLBACK TO cc_worker_batch; RELEASE cc_worker_batch');
        throw error;
      }
    }
  };
}

// Local, best-effort counters. Never record SQL, arguments, rows or errors.
// Prepared statements include background health checks. The number of rows
// actually returned is not the number scanned, nor an estimate of D1 billing.
const blank=()=>({statements:0,rowsReturned:0,rowsChanged:0,errors:0});
const utcDay=ms=>new Date(ms).toISOString().slice(0,10);
const dayMs=86400000,quarterMs=900000;
const databases=['inbox','reports'],fields=Object.keys(blank());
function readCounters(path){
  const info=lstatSync(path);
  if(!info.isFile()||info.size>100000)throw Error();
  const saved=JSON.parse(readFileSync(path,'utf8'));
  if(saved.version!==1)throw Error();
  return saved;
}
function writeCounters(path,body){
  try{unlinkSync(path+'.new');}catch(error){if(error.code!=='ENOENT')throw error;}
  writeFileSync(path+'.new',body+'\n',{flag:'wx',mode:0o600});
  renameSync(path+'.new',path);
}
function previousDays(path) {
  const days={};
  try {
    const saved=readCounters(path);
    // Copy only the expected counters, even if the file has been edited.
    for(const [date,day] of Object.entries(saved.days)){
      if(!Number.isSafeInteger(day.since)||utcDay(day.since)!==date)throw Error();
      days[date]={since:day.since};
      for(const name of databases){
        const values=days[date][name]=blank();
        for(const field of fields){
          const n=day[name][field];
          if(!Number.isSafeInteger(n)||n<0)throw Error();
          values[field]=n;
        }
      }
    }
  }catch(error){if(error.code!=='ENOENT')throw error;}
  return days;
}

// Compact sidecar rows contain only a UTC timestamp and eight numeric totals.
// Never backfill downtime from a daily total or interpret missing bins as zero.
function previousBuckets(path){
  const {buckets}=readCounters(path);
  if(!Array.isArray(buckets)||buckets.length>192)throw Error();
  let last=-1;
  return buckets.map(row=>{
    if(!Array.isArray(row)||row.length!==9||row.some(n=>!Number.isSafeInteger(n)||n<0)||
        row[0]%quarterMs||row[0]<=last)throw Error();
    last=row[0];
    const bucket={start:last,inbox:blank(),reports:blank()};
    let i=1;
    for(const name of databases)for(const field of fields)bucket[name][field]=row[i++];
    return bucket;
  });
}

// Instrument only the two live server connections. Do not modify SQLite
// prototypes, the replay diagnostic, offline backups or any other process.
function meterConnection(db,counters) {
  const {prepare,exec}=db;
  function total(){
    const sql=prepare.call(db,'SELECT total_changes() AS n');
    try{return sql.get().n;}finally{sql.close?.();}
  }
  let previous=total(),methods;
  // Rotate before a direct exec() can change rows in a new quarter.
  db.exec=function(...args){counters();return exec.apply(this,args);};
  db.prepare=function(...args){
    let sql;
    try{sql=prepare.apply(this,args);}
    catch(error){counters().errors++;throw error;}
    if(!methods){
      methods={};
      for(const key of ['all','get','run']){
        const execute=sql[key];
        methods[key]=function(...values){
          const stats=counters();
          let result;
          try{result=execute.apply(this,values);}
          catch(error){stats.errors++;throw error;}
          stats.statements++;
          if(key==='all')stats.rowsReturned+=result.length;
          if(key==='get'&&result!==undefined)stats.rowsReturned++;
          return result;
        };
      }
    }
    return Object.assign(sql,methods);
  };
  return {db,ignoreHistory(){previous=total();},detach(){db.prepare=prepare;db.exec=exec;},sample(stats){
    // One unmetered read per flush. total_changes includes trigger, exec()
    // and rolled-back work. Unlike changes() it never reuses the previous
    // DML count on SELECT, CREATE, empty batches or ignored inserts.
    const count=total();
    stats.rowsChanged+=count-previous;
    previous=count;
  }};
}

// Archive only numeric counters. Each minute contains compressed rows of
// [offset, ...inbox fields, ...reports fields]. Missing seconds are gaps.
// The two wider levels keep long-range reads independent of second volume.
const secondMs=1000,minuteMs=60000,hourMs=3600000;
const floorTime=(ms,step)=>Math.floor(ms/step)*step;
const summary=()=>({...blank(),exactStatements:0,peak:null,peakAt:null});
const totals=()=>({seconds:0,legacy:false,inbox:summary(),reports:summary(),combined:summary()});
const scopes=[...databases,'combined'];
function peak(t,n,at){
  if(n!==null&&(t.peak===null||n>t.peak||(n===t.peak&&at<t.peakAt))){
    t.peak=n;
    t.peakAt=at;
  }
}
function addTotals(out,row){
  out.seconds+=row.seconds;
  out.legacy ||= row.legacy;
  for(const name of scopes){
    const src=row[name],dest=out[name];
    for(const field of fields)dest[field]+=src[field];
    dest.exactStatements+=src.exactStatements;
    peak(dest,src.peak,src.peakAt);
  }
}
// For the same second after a flush/restart, add only new work but
// compare the combined second when updating peaks. Never add two peaks.
function addSecond(out,delta,at,prior){
  const exact=at!==null;
  if(exact&&!prior)out.seconds++;
  if(!exact)out.legacy=true;
  let combined=0;
  for(let i=0;i<databases.length;i++){
    const db=out[databases[i]],index=i*fields.length;
    for(let j=0;j<fields.length;j++){
      db[fields[j]]+=delta[index+j];
      out.combined[fields[j]]+=delta[index+j];
    }
    if(exact){
      const n=delta[index]+(prior?.[index]??0);
      db.exactStatements+=delta[index];
      out.combined.exactStatements+=delta[index];
      peak(db,n,at);
      combined+=n;
    }
  }
  if(exact)peak(out.combined,combined,at);
}

function nonnegative(value){
  if(!Number.isSafeInteger(value)||value<0)throw Error('Invalid workload metric');
  return value;
}
function decodeSummary(text){
  const row=JSON.parse(text),out=totals();
  out.seconds=nonnegative(row.seconds);
  if(typeof row.legacy!=='boolean')throw Error('Invalid workload coverage');
  out.legacy=row.legacy;
  for(const name of scopes){
    for(const field of [...fields,'exactStatements'])out[name][field]=nonnegative(row[name][field]);
    if(out.seconds)peak(out[name],nonnegative(row[name].peak),nonnegative(row[name].peakAt));
  }
  return out;
}
function unpack(payload){
  const items=JSON.parse(inflateSync(payload,{maxOutputLength:16384}).toString());
  const map=new Map();
  if(!Array.isArray(items)||items.length>60)throw Error('Invalid workload minute');
  for(const item of items){
    if(!Array.isArray(item)||item.length!==9||nonnegative(item[0])>=60||map.has(item[0]))
      throw Error('Invalid workload second');
    map.set(item[0],item.slice(1).map(nonnegative));
  }
  return map;
}

// Bypass the local wrappers only for history's own reads and writes.
const rawPrepare=(db,query)=>DatabaseSync.prototype.prepare.call(db,query);
const rawExec=(db,query)=>DatabaseSync.prototype.exec.call(db,query);
function initializeHistory(db,days,buckets,now){
  rawExec(db,`CREATE TABLE IF NOT EXISTS _cc_workload_minutes(
      start INTEGER PRIMARY KEY,payload BLOB NOT NULL);
    CREATE TABLE IF NOT EXISTS _cc_workload_rollups(
      step INTEGER,start INTEGER,data TEXT NOT NULL,PRIMARY KEY(step,start)) WITHOUT ROWID;
    CREATE TABLE IF NOT EXISTS _cc_workload_meta(
      id INTEGER PRIMARY KEY CHECK(id=1),since INTEGER,exactSince INTEGER,updated INTEGER);`);
  if(rawPrepare(db,'SELECT 1 FROM _cc_workload_meta WHERE id=1').get())return;
  // Import each sidecar once at its own resolution. Never interpolate
  // per-second activity from a daily or quarter-hour aggregate.
  let since=now;
  const save=rawPrepare(db,'INSERT INTO _cc_workload_rollups VALUES(?,?,?)');
  function migrate(step,start,row){
    if(start>now)return;
    const record=totals();
    addSecond(record,databases.flatMap(name=>fields.map(field=>row[name][field])),null);
    save.run(step,start,JSON.stringify(record));
    since=Math.min(since,row.since??Math.max(start,days[utcDay(start)]?.since??start));
  }
  for(const [date,row] of Object.entries(days))migrate(dayMs,Date.parse(date),row);
  for(const row of buckets)migrate(quarterMs,row.start,row);
  rawPrepare(db,'INSERT INTO _cc_workload_meta VALUES(1,?,?,?)').run(since,now,now);
}

function saveHistory(db,pending,now){
  const lookup=rawPrepare(db,'SELECT data FROM _cc_workload_rollups WHERE step=? AND start=?');
  const put=rawPrepare(db,'INSERT OR REPLACE INTO _cc_workload_rollups VALUES(?,?,?)');
  const minute=rawPrepare(db,'SELECT payload FROM _cc_workload_minutes WHERE start=?');
  const write=rawPrepare(db,'INSERT OR REPLACE INTO _cc_workload_minutes VALUES(?,?)');
  const rollups=new Map(),minutes=new Map();
  for(const [at,delta] of pending){
    const start=floorTime(at,minuteMs),offset=(at-start)/secondMs;
    let seconds=minutes.get(start);
    if(!seconds){
      const saved=minute.get(start);
      seconds=saved?unpack(saved.payload):new Map();
      minutes.set(start,seconds);
    }
    const prior=seconds.get(offset);
    for(const step of [quarterMs,dayMs]){
      const stamp=floorTime(at,step),key=step+'-'+stamp;
      if(!rollups.has(key)){
        const old=lookup.get(step,stamp);
        rollups.set(key,{step,stamp,row:old?decodeSummary(old.data):totals()});
      }
      addSecond(rollups.get(key).row,delta,at,prior);
    }
    seconds.set(offset,prior?delta.map((n,i)=>n+prior[i]):delta);
  }
  for(const [stamp,seconds] of minutes){
    const rows=Array.from(seconds,([offset,values])=>[offset,...values]);
    write.run(stamp,deflateSync(JSON.stringify(rows),{level:1}));
  }
  for(const {step,stamp,row} of rollups.values())put.run(step,stamp,JSON.stringify(row));
  rawPrepare(db,'UPDATE _cc_workload_meta SET updated=? WHERE id=1').run(now);
}

function queryWindow(range,now,since){
  const invalid=()=>{throw Object.assign(Error('Invalid history range'),{status:400});};
  if(typeof range!=='string'||range.length>16)invalid();
  const fixed=new Map([['1h',[60,minuteMs]],['24h',[96,quarterMs]],['7d',[168,hourMs]],
    ['30d',[30,dayMs]],['365d',[365,dayMs]]]);
  if(fixed.has(range)){
    const [n,step]=fixed.get(range),end=floorTime(now,step)+step;
    return {start:end-n*step,end,step};
  }
  if(range==='all'){
    const start=floorTime(since,dayMs),end=floorTime(now,dayMs)+dayMs;
    return {start,end,step:dayMs*Math.max(1,Math.ceil((end-start)/(dayMs*365)))};
  }
  if(!/^\d{4}-\d\d-\d\d(?:T\d\d(?::\d\d)?)?$/.test(range))invalid();
  const start=Date.parse(range+({10:'T00:00Z',13:':00Z',16:'Z'})[range.length]);
  if(!Number.isFinite(start)||new Date(start).toISOString().slice(0,range.length)!==range)invalid();
  const [width,step]=({10:[dayMs,quarterMs],13:[hourMs,minuteMs],16:[minuteMs,secondMs]})[range.length];
  return {start,end:start+width,step};
}

// The signed owner route requests one bounded range at a time. No recursive
// metering, arbitrary SQL, client-supplied step or open-ended detail range.
export function readWorkloadHistory(db,range){
  const now=Date.now();
  // Reject invalid input before opening any history table, even pre-upgrade.
  queryWindow(range,now,now);
  try{
    const meta=rawPrepare(db,'SELECT since,exactSince,updated FROM _cc_workload_meta WHERE id=1').get();
    const since=nonnegative(meta.since),exactSince=nonnegative(meta.exactSince),updated=nonnegative(meta.updated);
    const {start,end,step}=queryWindow(range,now,since);
    const bins=new Map(),all=totals();
    function bin(at){
      const key=start+floorTime(at-start,step);
      if(!bins.has(key))bins.set(key,{start:key,...totals()});
      return bins.get(key);
    }
    if(step<quarterMs){
      const rows=rawPrepare(db,'SELECT start,payload FROM _cc_workload_minutes WHERE start>=? AND start<? ORDER BY start').all(start,end);
      for(const row of rows)for(const [offset,values] of unpack(row.payload)){
        const at=row.start+offset*secondMs;
        addSecond(bin(at),values,at);
      }
    }else{
      const rows=rawPrepare(db,'SELECT start,data FROM _cc_workload_rollups WHERE step=? AND start>=? AND start<? ORDER BY start')
        .all(step>=dayMs?dayMs:quarterMs,start,end);
      for(const row of rows)addTotals(bin(row.start),decodeSummary(row.data));
    }
    const rows=Array.from(bins.values()).sort((a,b)=>a.start-b.start);
    for(const row of rows)addTotals(all,row);
    return {version:1,range,updated,since,exactSince,start,end,step,totals:all,rows};
  }catch{throw Object.assign(Error('SQLite history unavailable'),{status:503});}
}

export function workload(store) {
  const path=store.dir+'/workload.json',series=store.dir+'/workload-15m.json',meters={};
  const pending=new Map();
  let sampled,historyReady=false,persistDays=true;
  let days,day,buckets=[],bucket,baseline,lastSeries,persist=true,warned=false,closed=false;
  function warn(){
    if(!warned)console.warn('Check private SQLite workload counters');
    warned=true;
  }
  try{days=previousDays(path);}
  catch{warn();days={};persistDays=false;}
  try{buckets=previousBuckets(series);}
  catch(error){if(error.code!=='ENOENT'){warn();persist=false;}}
  // Finish migration before adding any new counters, including a partial
  // quarter. Retain untouched inputs only until the first durable commit.
  let legacy=structuredClone({days,buckets});
  function persistHistory(){
    const db=store.inbox;
    if(!db||db.isTransaction)return;
    try{
      rawExec(db,'BEGIN IMMEDIATE');
      if(!historyReady)initializeHistory(db,legacy.days,legacy.buckets,started);
      saveHistory(db,pending,Date.now());
      rawExec(db,'COMMIT');
      historyReady=true;
      legacy=null;
      pending.clear();
    }catch{
      if(db.isTransaction)try{rawExec(db,'ROLLBACK');}catch{}
      warn();
    }finally{
      // BEGIN/COMMIT and internal inserts never affect application metrics.
      try{meters.inbox?.ignoreHistory();}catch{warn();}
    }
  }
  const started=Date.now();
  function observed(second){
    let values=pending.get(second);
    if(!values){
      values=Array(8).fill(0);
      pending.set(second,values);
      // Persistent write failure must not grow without bound in RAM.
      if(pending.size>900){pending.delete(pending.keys().next().value);warn();}
    }
    return values;
  }
  function sample(){
    for(const [name,meter] of Object.entries(meters)){
      try{meter.sample(day[name]);}catch{warn();}
    }
    const values=observed(sampled);
    let i=0;
    for(const name of databases)for(const field of fields){
      const delta=day[name][field]-baseline[name][field];
      values[i++]+=delta;
      bucket[name][field]+=delta;
      baseline[name][field]=day[name][field];
    }
  }
  function current(){
    const now=Date.now(),second=floorTime(now,secondMs);
    if(sampled!==second){
      if(day)sample();
      // The meter flushes every 30s. Do not interpolate an outage, clock
      // jump or long process suspension into a run of idle seconds.
      if(sampled!==undefined&&second-sampled<=60000)
        for(let s=sampled+secondMs;s<second;s+=secondMs)observed(s);
      sampled=second;
    }
    if(!bucket||now>=bucket.start+quarterMs||now<bucket.start){
      const date=utcDay(now);
      day=days[date]??={since:now,inbox:blank(),reports:blank()};
      const first=utcDay(now-89*dayMs);
      for(const key of Object.keys(days))if(key<first||key>date)delete days[key];
      const start=Math.floor(now/quarterMs)*quarterMs;
      buckets=buckets.filter(row=>row.start>start-2*dayMs&&row.start<=start);
      bucket=buckets.at(-1);
      if(bucket?.start!==start){
        bucket={start,inbox:blank(),reports:blank()};
        buckets.push(bucket);
      }
      // Start at the last durable daily totals, even if the sidecar only
      // started today. A restarted server can resume the same partial bin.
      baseline={inbox:{...day.inbox},reports:{...day.reports}};
    }
    return day;
  }
  function attach(){
    for(const [name,db] of [['inbox',store.inbox],['reports',store.db]]){
      if(!db||meters[name]?.db===db)continue;
      try{meters[name]=meterConnection(db,()=>current()[name]);}catch{warn();}
    }
  }
  function collect(){
    current();
    attach();
    sample();
  }
  function snapshot(){
    if(closed)return null;
    try{
      collect();
      const since=Math.min(...Object.values(days).map(row=>row.since));
      return structuredClone({since,updated:Date.now(),days,buckets});
    }catch{warn();return null;}
  }
  function flush(){
    try{
      collect();
      persistHistory();
      if(persistDays)writeCounters(path,JSON.stringify({version:1,updated:Date.now(),days}));
      if(!persist)return;
      const rows=buckets.map(row=>[row.start,...Object.values(row.inbox),...Object.values(row.reports)]);
      const body=JSON.stringify({version:1,buckets:rows});
      if(body!==lastSeries){writeCounters(series,body);lastSeries=body;}
    }catch{warn();}
  }
  flush();
  const timer=setInterval(flush,30000);
  timer.unref();
  process.once('exit',flush);
  return {attach,flush,snapshot,close(){
    if(closed)return;
    closed=true;
    clearInterval(timer);
    process.off('exit',flush);
    flush();
    for(const meter of Object.values(meters))meter.detach();
  }};
}
