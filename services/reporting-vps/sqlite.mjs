// In-process binding for trusted SQL from the existing CoolCode Workers.
// The caller owns the DatabaseSync connection and serializes outer transactions.
// No SQL or credentials cross a network boundary here.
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

export function d1(database) {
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
  return {db,detach(){db.prepare=prepare;db.exec=exec;},sample(stats){
    // One unmetered read per flush. total_changes includes trigger, exec()
    // and rolled-back work. Unlike changes() it never reuses the previous
    // DML count on SELECT, CREATE, empty batches or ignored inserts.
    const count=total();
    stats.rowsChanged+=count-previous;
    previous=count;
  }};
}

export function workload(store) {
  const path=store.dir+'/workload.json',series=store.dir+'/workload-15m.json',meters={};
  let days,day,buckets=[],bucket,baseline,lastSeries,persist=true,warned=false,closed=false;
  function warn(){
    if(!warned)console.warn('Check private SQLite workload counters');
    warned=true;
  }
  try{days=previousDays(path);}
  catch{warn();return {attach(){},flush(){},close(){},snapshot(){return null;}};}
  try{buckets=previousBuckets(series);}
  catch(error){if(error.code!=='ENOENT'){warn();persist=false;}}
  function sample(){
    for(const [name,meter] of Object.entries(meters)){
      try{meter.sample(day[name]);}catch{warn();}
    }
    for(const name of databases)for(const field of fields){
      bucket[name][field]+=day[name][field]-baseline[name][field];
      baseline[name][field]=day[name][field];
    }
  }
  function current(){
    const now=Date.now();
    if(!bucket||now>=bucket.start+quarterMs||now<bucket.start){
      if(day)sample();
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
      writeCounters(path,JSON.stringify({version:1,updated:Date.now(),days}));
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
