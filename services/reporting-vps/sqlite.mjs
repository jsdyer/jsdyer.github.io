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
const dayMs=86400000;
function previousDays(path) {
  const days={};
  try {
    const info=lstatSync(path);
    if(!info.isFile()||info.size>100000)throw Error();
    const saved=JSON.parse(readFileSync(path,'utf8'));
    if(saved.version!==1)throw Error();
    // Copy only the expected counters, even if the file has been edited.
    for(const [date,day] of Object.entries(saved.days)){
      if(!Number.isSafeInteger(day.since)||utcDay(day.since)!==date)throw Error();
      days[date]={since:day.since};
      for(const name of ['inbox','reports']){
        const values=days[date][name]=blank();
        for(const field of Object.keys(values)){
          const n=day[name][field];
          if(!Number.isSafeInteger(n)||n<0)throw Error();
          values[field]=n;
        }
      }
    }
  }catch(error){if(error.code!=='ENOENT')throw error;}
  return days;
}

// Instrument only the two live server connections. Do not modify SQLite
// prototypes, the replay diagnostic, offline backups or any other process.
function meterConnection(db,counters) {
  const prepare=db.prepare;
  function total(){
    const sql=prepare.call(db,'SELECT total_changes() AS n');
    try{return sql.get().n;}finally{sql.close?.();}
  }
  let previous=total(),methods;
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
  return {db,detach(){db.prepare=prepare;},sample(stats){
    // One unmetered read per flush. total_changes includes trigger, exec()
    // and rolled-back work. Unlike changes() it never reuses the previous
    // DML count on SELECT, CREATE, empty batches or ignored inserts.
    const count=total();
    stats.rowsChanged+=count-previous;
    previous=count;
  }};
}

export function workload(store) {
  const path=store.dir+'/workload.json',meters={};
  let days,day,midnight=0,warned=false,closed=false;
  function warn(){
    if(!warned)console.warn('Check private SQLite workload counters');
    warned=true;
  }
  try{days=previousDays(path);}
  catch{warn();return {attach(){},flush(){},close(){}};}
  function sample(){
    for(const [name,meter] of Object.entries(meters)){
      try{meter.sample(day[name]);}catch{warn();}
    }
  }
  function current(){
    const now=Date.now();
    if(now>=midnight||now<midnight-dayMs){
      if(day)sample();
      midnight=(Math.floor(now/dayMs)+1)*dayMs;
      const date=utcDay(now);
      day=days[date]??={since:now,inbox:blank(),reports:blank()};
      const first=utcDay(now-89*dayMs);
      for(const key of Object.keys(days))if(key<first||key>date)delete days[key];
    }
    return day;
  }
  function attach(){
    for(const [name,db] of [['inbox',store.inbox],['reports',store.db]]){
      if(!db||meters[name]?.db===db)continue;
      try{meters[name]=meterConnection(db,()=>current()[name]);}catch{warn();}
    }
  }
  function flush(){
    try{
      current();
      attach();
      sample();
      const body=JSON.stringify({version:1,updated:Date.now(),days});
      try{unlinkSync(path+'.new');}catch(error){if(error.code!=='ENOENT')throw error;}
      writeFileSync(path+'.new',body+'\n',{flag:'wx',mode:0o600});
      renameSync(path+'.new',path);
    }catch{warn();}
  }
  flush();
  const timer=setInterval(flush,30000);
  timer.unref();
  process.once('exit',flush);
  return {attach,flush,close(){
    if(closed)return;
    closed=true;
    clearInterval(timer);
    process.off('exit',flush);
    flush();
    for(const meter of Object.values(meters))meter.detach();
  }};
}
