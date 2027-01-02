import {DatabaseSync, constants as C} from 'node:sqlite';
import {createHash, createCipheriv, createDecipheriv, randomBytes} from 'node:crypto';
import {existsSync, readFileSync, writeFileSync, renameSync, mkdirSync, copyFileSync, rmSync} from 'node:fs';
import {d1} from './sqlite.mjs';

const hash = bytes => createHash('sha256').update(bytes).digest('hex');
const uuid = /^[a-f0-9]{8}-[a-f0-9]{4}-4[a-f0-9]{3}-[89ab][a-f0-9]{3}-[a-f0-9]{12}$/;
const robotTables = new Set(['robot_minute_health','count_minutes','traffic_screened_minutes','reach_minutes','bot_days',
  'detail_minutes','crawler_minutes','traffic_open_minutes','screened_minutes','open_minutes']);
const robotViews = new Set(['traffic_screened_minutes','traffic_open_minutes']);
function requireValid(condition) {
  if(!condition) throw Object.assign(new Error('Invalid envelope'),{status:400});
}
function connect(path) {
  const db=new DatabaseSync(path,{enableDoubleQuotedStringLiterals:false});
  db.exec('PRAGMA journal_mode=WAL; PRAGMA synchronous=FULL; PRAGMA trusted_schema=OFF; PRAGMA busy_timeout=2500');
  return db;
}
function validItems(items,robot=false) {
  requireValid(Array.isArray(items) && items.length>0 && items.length<=1024);
  for(const element of items){
    requireValid(Array.isArray(element)&&element.length===2);
    const [sql,args]=element;
    requireValid(typeof sql==='string' && sql.length<=150000 && !sql.includes('\0') &&
      (robot?/^\s*(SELECT|WITH)\b/i:/^\s*(SELECT|WITH|INSERT|UPDATE|DELETE|CREATE (?:UNIQUE )?(?:INDEX|TABLE|VIEW) IF NOT EXISTS)\b/i).test(sql)
      && !/\b_cc_|\b(?:sqlite_schema|sqlite_master)\b/i.test(sql));
    requireValid(Array.isArray(args)&&args.length<32766&&args.every(x=>x===null||typeof x==='string'||Number.isFinite(x)||typeof x==='boolean'));
  }
}
// Separate key and SQLite-level read authorizer for the RobotWatch collector.
// Only the two fixed views may access their underlying screening tables.
function guard(robot) {
  const permitted = new Set([C.SQLITE_READ,C.SQLITE_SELECT,C.SQLITE_RECURSIVE,C.SQLITE_FUNCTION,C.SQLITE_SAVEPOINT]);
  if(!robot) for(const c of [C.SQLITE_INSERT,C.SQLITE_DELETE,C.SQLITE_UPDATE,C.SQLITE_CREATE_TABLE,
    C.SQLITE_CREATE_INDEX,C.SQLITE_CREATE_VIEW,C.SQLITE_REINDEX]) permitted.add(c);
  return (action,name,arg,database,source)=>{
    if(!permitted.has(action) || /^_cc_/i.test(name) ||
       (action===C.SQLITE_FUNCTION && /^(load_extension|readfile|writefile|fts3_tokenizer)$/i.test(arg))) return C.SQLITE_DENY;
    if(robot && action===C.SQLITE_READ && !robotTables.has(name) && !robotViews.has(source) && name!=='json_each') return C.SQLITE_DENY;
    return C.SQLITE_OK;
  };
}
async function execute(db,items,robot=false,metadata=false) {
  const binding=d1(db,metadata);
  db.setAuthorizer(guard(robot));
  try {return await binding.batch(items.map(([sql,args])=>binding.prepare(sql).bind(...args)));}
  finally {db.setAuthorizer(null);}
}
function encrypt(key,id,value){
  const iv=randomBytes(12), cipher=createCipheriv('aes-256-gcm',key,iv);
  cipher.setAAD(Buffer.from(id));
  const buf=Buffer.concat([cipher.update(JSON.stringify(value),'utf8'),cipher.final()]);
  return Buffer.concat([iv,cipher.getAuthTag(),buf]);
}
function decrypt(key,id,value){
  const cipher=createDecipheriv('aes-256-gcm',key,value.subarray(0,12));
  cipher.setAAD(Buffer.from(id));
  cipher.setAuthTag(value.subarray(12,28));
  return JSON.parse(Buffer.concat([cipher.update(value.subarray(28)),cipher.final()]).toString('utf8'));
}
function atomic(db,task){
  db.exec('BEGIN IMMEDIATE');
  try{const result=task();db.exec('COMMIT');return result;}
  catch(err){if(db.isTransaction)db.exec('ROLLBACK');throw err;}
}
// Permanent, private totals. Never copy variants, paths, salts, sketches,
// network/browser labels or individual receipts into these series.
function startArchive(db){
  const has=name=>db.prepare("SELECT 1 FROM sqlite_schema WHERE type='table' AND name=?").get(name);
  db.exec('CREATE TABLE IF NOT EXISTS robot_minute_health(minute INTEGER PRIMARY KEY,mask INTEGER NOT NULL)');
  if(has('_cc_stat_minutes'))return;
  atomic(db,()=>{
    db.exec(`CREATE TABLE _cc_stat_minutes(minute INTEGER,tool TEXT,type TEXT,views INTEGER NOT NULL,
      PRIMARY KEY(minute,tool,type)) WITHOUT ROWID;
      CREATE TABLE _cc_stat_seconds(second INTEGER PRIMARY KEY,views INTEGER NOT NULL)`);
    // Migrate exactly once, using the original clocks. No inferred zeros or
    // health stamps for minutes before this release.
    if(has('_cc_pulse'))db.exec('INSERT INTO _cc_stat_seconds SELECT second,sum(views) FROM _cc_pulse GROUP BY second');
    const fields=new Set(db.prepare('PRAGMA table_info(count_minutes)').all().map(x=>x.name));
    if(['minute','tool','type','total'].every(c=>fields.has(c))){
      db.exec(`INSERT INTO _cc_stat_minutes SELECT minute,tool,type,sum(total) FROM count_minutes
        WHERE type IN ('pageview','impression','click') GROUP BY minute,tool,type`);
      for(const field of ['screened','included','known','opened','refreshed']){
        if(fields.has(field))db.exec(`INSERT INTO _cc_stat_minutes SELECT minute,tool,'${field}',sum(${field})
          FROM count_minutes WHERE type='pageview' GROUP BY minute,tool HAVING sum(${field})>0`);
      }
    }
    if(has('action_reach_minutes'))db.exec(`INSERT INTO _cc_stat_minutes
      SELECT minute,tool,'action-enabled',opens FROM action_reach_minutes WHERE opens>0;
      INSERT INTO _cc_stat_minutes
      SELECT minute,tool,'first-action',measured FROM action_reach_minutes WHERE measured>0`);
  });
}
function archiveEvent(db,items,pulse){
  if(pulse)db.prepare(`INSERT INTO _cc_stat_seconds VALUES(?,1)
    ON CONFLICT(second) DO UPDATE SET views=views+1`).run(pulse[0]);
  let add;
  for(const [sql,values] of items){
    const [minute,tool]=values;
    function increment(type){
      add??=db.prepare(`INSERT INTO _cc_stat_minutes VALUES(?,?,?,1)
        ON CONFLICT(minute,tool,type) DO UPDATE SET views=views+1`);
      add.run(minute,tool,type);
    }
    if(/^\s*INSERT INTO count_minutes\s*\(/i.test(sql)){
      if(!['pageview','impression','click'].includes(values[4]))continue;
      increment(values[4]);
      if(values[4]==='pageview' && /total,screened,included,known,opened,refreshed\)/.test(sql)){
        ['screened','included','known','opened','refreshed'].forEach((type,i)=>{
          if(values[i+5]===1)increment(type);
        });
      }
    }else if(/^\s*INSERT INTO action_reach_minutes\(minute,tool,opens\)/i.test(sql))increment('action-enabled');
    else if(/^\s*INSERT INTO action_reach_minutes\(minute,tool,measured,/i.test(sql))increment('first-action');
  }
}
export class Store {
  constructor(dir,secret,init=false){
    requireValid(/^[0-9a-f]{64}$/.test(secret));
    this.dir=dir;
    this.key=Buffer.from(secret,'hex');
    const path=dir+'/inbox.sqlite';
    if(!existsSync(path)){
      if(!init || ['ready.sqlite','reports.sqlite','ready.sqlite.checked.json','status.json'].some(f=>existsSync(dir+'/'+f))) throw Error('Missing inbox');
      const db=connect(path);
      db.exec(`BEGIN;
        CREATE TABLE state(phase TEXT, fingerprint TEXT, firstDelivery INTEGER DEFAULT 0,
          lastDelivery INTEGER DEFAULT 0, applied INTEGER DEFAULT 0, duplicates INTEGER DEFAULT 0, seedRaw INTEGER);
        CREATE TABLE inbox(seq INTEGER PRIMARY KEY,id TEXT UNIQUE, payload BLOB);
        CREATE INDEX todo ON inbox(seq) WHERE payload IS NOT NULL;
        CREATE TABLE rate(bucket INTEGER,kind TEXT,client TEXT,hits INTEGER,PRIMARY KEY(bucket,kind,client)) WITHOUT ROWID;
        CREATE TABLE probes(id TEXT PRIMARY KEY,stamp INTEGER);`);
      db.prepare("INSERT INTO state(phase,fingerprint) VALUES('capture',?)").run(hash(this.key));
      db.exec('COMMIT');
      db.close();
    }
    this.inbox=connect(path);
    this.inbox.exec('PRAGMA cache_size=-8192');
    if(this.state().fingerprint!==hash(this.key))throw Error('Incorrect inbox key');
    if(this.state().phase!=='capture') this.open();
    // Works for existing inboxes too. Keep limiter attempts separate from
    // accepted deliveries, receipts, pageviews and all client identifiers.
    this.inbox.exec(`CREATE TABLE IF NOT EXISTS throttled_minutes(
      minute INTEGER PRIMARY KEY, attempts INTEGER NOT NULL)`);
    this.error=null;
    this.publish();
  }
  open(){
    const path=this.dir+'/reports.sqlite';
    if(!existsSync(path))throw Error('Missing reports database');
    this.db=connect(path);
    this.db.exec('PRAGMA cache_size=-65536');
    startArchive(this.db);
    this.meter?.attach();
    this.db.exec("SELECT * FROM json_each('[]'); SELECT * FROM json_tree('[]')");
    if(this.state().phase!=='capture' && !this.db.prepare("SELECT 1 FROM _cc_base").get())throw Error('Missing baseline');
  }
  state(){return this.inbox.prepare('SELECT * FROM state').get();}
  pending(){return this.inbox.prepare('SELECT count(*) n FROM inbox WHERE payload IS NOT NULL').get().n;}
  throttledToday(){
    const start=Math.floor(Date.now()/86400000)*1440;
    return this.inbox.prepare(`SELECT coalesce(sum(attempts),0) AS n FROM throttled_minutes
      WHERE minute>=? AND minute<?`).get(start,start+1440).n;
  }
  publish(){
    // The receiver heartbeat runs even when no new events arrive. Expire
    // minutes once per minute without making acceptance depend on cleanup.
    const minute=Math.floor(Date.now()/60000);
    if(this.lastThrottleSweep!==minute){
      this.lastThrottleSweep=minute;
      try{this.inbox.prepare('DELETE FROM throttled_minutes WHERE minute<=?').run(minute-90*1440);}
      catch{console.warn('Check local throttle history retention');}
    }
    const {fingerprint,...status}=this.state();
    status.pending=this.pending();
    status.raw=this.db && status.phase!=='capture'?this.db.prepare('SELECT total FROM _cc_base').get().total:null;
    status.error=this.error;
    status.updated=Date.now();
    status.lastReview=this.lastReview||0;
    status.reviewError=!!this.reviewError;
    const file=this.dir+'/status.json';
    writeFileSync(file+'.new',JSON.stringify(status)+'\n',{mode:0o600});
    renameSync(file+'.new',file);
    return status;
  }
  total(){return this.db.prepare("SELECT coalesce(sum(total),0) raw FROM counts WHERE type='pageview'").get().raw;}
  load(){
    const ready=this.dir+'/ready.sqlite', receipt=ready+'.checked.json', path=this.dir+'/reports.sqlite';
    if(!existsSync(receipt))return false;
    const marker=JSON.parse(readFileSync(receipt));
    if(marker.version!==1||marker.verified!==true||marker.tables!==75||marker.sha256!==hash(readFileSync(ready)))
      throw Error('Unverified database');
    // Capture is the only phase allowed to create a working copy. No event
    // can be applied until the replaying transition itself is durable.
    if(this.db){this.db.close();this.db=null;}
    for(const suffix of ['-wal','-shm','-journal'])rmSync(path+suffix,{force:true});
    copyFileSync(ready,path+'.new');
    renameSync(path+'.new',path);
    this.open();
    if(this.db.prepare('PRAGMA integrity_check').get().integrity_check!=='ok')throw Error('Integrity failure');
    const raw=this.total();
    atomic(this.db,()=>{
      this.db.exec('CREATE TABLE _cc_receipts(id TEXT PRIMARY KEY) WITHOUT ROWID; CREATE TABLE _cc_base(total INTEGER); CREATE TABLE _cc_pulse_minutes(minute INTEGER,tool TEXT,nav TEXT,bot TEXT,views INTEGER,PRIMARY KEY(minute,tool,nav,bot)) WITHOUT ROWID; CREATE TABLE _cc_pulse(second INTEGER,tool TEXT,nav TEXT,bot TEXT,views INTEGER,PRIMARY KEY(second,tool,nav,bot)) WITHOUT ROWID');
      this.db.prepare('INSERT INTO _cc_base VALUES(?)').run(raw);
    });
    this.inbox.prepare("UPDATE state SET phase='replaying',seedRaw=?").run(raw);
    return true;
  }
  probe(role,id){
    requireValid(uuid.test(id));
    this.inbox.prepare('DELETE FROM probes WHERE stamp<?').run(Date.now()-3600000);
    const duplicate=!this.inbox.prepare('INSERT OR IGNORE INTO probes VALUES(?,?)').run(role+id,Date.now()).changes;
    return {ok:true,duplicate};
  }
  enqueue({id,items,limit,pulse=null}){
    requireValid(uuid.test(id));
    validItems(items);
    if(pulse!==null)requireValid(Array.isArray(pulse)&&pulse.length===4&&
      Number.isSafeInteger(pulse[0])&&pulse[0]>=0&&pulse.slice(1).every(
        value=>typeof value==='string'&&value.length<=128));
    requireValid(Array.isArray(limit)&&limit.length===3&&Number.isSafeInteger(limit[0]) &&
      /^[a-z-]{1,24}$/.test(limit[1])&&/^[0-9a-f]{32}$/.test(limit[2]));
    let rejectedMinute;
    try{
      return atomic(this.inbox,()=>{
        if(this.inbox.prepare('SELECT 1 FROM inbox WHERE id=?').get(id)){
          this.inbox.exec('UPDATE state SET duplicates=duplicates+1');
          return {accepted:true,duplicate:true};
        }
        const now=Date.now();
        this.inbox.prepare('DELETE FROM rate WHERE bucket<?').run(Math.floor(now/300000)-288);
        if(!this.inbox.prepare(`INSERT INTO rate VALUES(?,?,?,1) ON CONFLICT(bucket,kind,client)
          DO UPDATE SET hits=hits+1 WHERE hits<240`).run(...limit).changes){
          // Rejected IDs never enter the inbox. Repeated rejected attempts
          // count separately, at actual arrival time even during replay.
          rejectedMinute=Math.floor(now/60000);
          this.inbox.prepare(`INSERT INTO throttled_minutes(minute,attempts) VALUES(?,1)
            ON CONFLICT(minute) DO UPDATE SET attempts=attempts+1`).run(rejectedMinute);
          return {limited:true};
        }
        this.inbox.prepare('INSERT INTO inbox(id,payload) VALUES(?,?)').run(id,encrypt(this.key,id,{items,pulse}));
        this.inbox.prepare('UPDATE state SET firstDelivery=CASE WHEN firstDelivery=0 THEN ? ELSE firstDelivery END,lastDelivery=?').run(now,now);
        return {accepted:true,duplicate:false};
      });
    }catch(error){
      // A failed history write must not turn an already rejected attempt
      // into a retryable outage. Never suppress errors on other deliveries.
      if(rejectedMinute===undefined||this.inbox.isTransaction)throw error;
      if(this.lastThrottleWarning!==rejectedMinute)console.warn('Local throttle history incomplete');
      this.lastThrottleWarning=rejectedMinute;
      return {limited:true};
    }
  }
  async apply({id,payload}){
    const {items,pulse}=decrypt(this.key,id,payload);
    this.db.exec('BEGIN IMMEDIATE');
    try {
      if(this.db.prepare('INSERT OR IGNORE INTO _cc_receipts VALUES(?)').run(id).changes){
        await execute(this.db,items);
        archiveEvent(this.db,items,pulse);
        if(pulse)this.db.prepare('INSERT INTO _cc_pulse VALUES(?,?,?,?,1) ON CONFLICT(second,tool,nav,bot) DO UPDATE SET views=views+1').run(...pulse);
        if(pulse)this.db.prepare('INSERT INTO _cc_pulse_minutes VALUES(?,?,?,?,1) ON CONFLICT(minute,tool,nav,bot) DO UPDATE SET views=views+1').run(Math.floor(pulse[0]/60),...pulse.slice(1));
        const delta=items.filter(([sql,args])=>/^\s*INSERT INTO counts\s*\(/i.test(sql)&&args[4]==='pageview').length;
        this.db.prepare('UPDATE _cc_base SET total=total+?').run(delta);
      }
      this.db.exec('COMMIT');
    } catch(err){if(this.db.isTransaction)this.db.exec('ROLLBACK');throw err;}
    // A crash here replays an already committed receipt without incrementing again.
    atomic(this.inbox,()=>{
      this.inbox.prepare('UPDATE inbox SET payload=NULL WHERE id=?').run(id);
      this.inbox.exec('UPDATE state SET applied=applied+1');
    });
  }
  async pump(){
    try{
      if(this.state().phase==='capture'&&!this.load())return;
      const rows=this.inbox.prepare('SELECT id,payload FROM inbox WHERE payload IS NOT NULL ORDER BY seq LIMIT 50').all();
      for(const row of rows)await this.apply(row);
      if(this.state().phase==='replaying'&&!this.pending()){
        if(this.total()!==this.db.prepare('SELECT total FROM _cc_base').get().total)throw Error('Counter mismatch');
        this.inbox.exec("UPDATE state SET phase='live'");
      }
      this.error=null;
    }catch(err){
      this.error='Replay or seed verification failed';
      throw err;
    }finally{this.publish();}
  }
  ready(){return this.state().phase==='live'&&!this.error&&!this.pending();}
  operationsDb(){
    if(!this.ready())throw Object.assign(Error('Catching up'),{status:503});
    if(this.operations)return this.operations;
    const path=this.dir+'/operations.sqlite';
    const unavailable=()=>Object.assign(Error('Operations import missing or invalid'),{status:503});
    if(!existsSync(path)||!existsSync(path+'.checked.json'))throw unavailable();
    const marker=JSON.parse(readFileSync(path+'.checked.json','utf8'));
    if(marker.version!==1||marker.verified!==true||!/^[0-9a-f]{64}$/.test(marker.source))throw unavailable();
    // Open only after the verified import has been published. Never create
    // an empty parallel database if the operations volume goes missing.
    const db=new DatabaseSync('file:'+path+'?mode=rw',{enableDoubleQuotedStringLiterals:false});
    try{
      db.exec('PRAGMA trusted_schema=OFF; PRAGMA busy_timeout=2500');
      db.prepare('SELECT 1 FROM edge_days, reports, limits, salts, crawler_lists LIMIT 0').all();
      db.exec('PRAGMA journal_mode=WAL; PRAGMA synchronous=FULL; PRAGMA cache_size=-16384');
    }catch(e){db.close();throw e;}
    this.operations=db;
    return db;
  }
  async operationsBatch(items){
    validItems(items);
    return {results:await execute(this.operationsDb(),items,false,true)};
  }
  edgeSummary(day){
    // Collector access stays limited to complete edge editions. No caller SQL.
    requireValid(typeof day==='string'&&/^\d{4}-\d{2}-\d{2}$/.test(day));
    const stamp=Date.parse(day+'T00:00:00Z');
    requireValid(Number.isFinite(stamp)&&new Date(stamp).toISOString().slice(0,10)===day&&stamp+86400000<=Date.now());
    return {result:this.operationsDb().prepare(
      'SELECT packed,published FROM edge_days WHERE day=? AND until_ms=? AND limited=0'
    ).get(day,stamp+86400000)??null};
  }
  async batch(items,robot=false){
    if(!this.ready())throw Object.assign(Error('Catching up'),{status:503});
    validItems(items,robot);
    return {results:await execute(this.db,items,robot)};
  }
  backup(){
    if(!this.ready())throw Error('Wait for live');
    this.meter?.flush?.();
    const dir=this.dir+'/backup-'+Date.now();
    mkdirSync(dir,{mode:0o700});
    for(const [file,db] of [['inbox',this.inbox],['reports',this.db]])
      db.prepare('VACUUM INTO ?').run(dir+'/'+file+'.sqlite');
    if(existsSync(this.dir+'/operations.sqlite.checked.json')||existsSync(this.dir+'/operations.sqlite')){
      this.operationsDb().prepare('VACUUM INTO ?').run(dir+'/operations.sqlite');
      copyFileSync(this.dir+'/operations.sqlite.checked.json',dir+'/operations.sqlite.checked.json');
    }
    copyFileSync(this.dir+'/ready.sqlite.checked.json',dir+'/ready.sqlite.checked.json');
    if(existsSync(this.dir+'/reach.sha256'))copyFileSync(this.dir+'/reach.sha256',dir+'/reach.sha256');
    writeFileSync(dir+'/complete','ok\n');
    return dir;
  }
  close(){this.meter?.close?.();this.operations?.close();this.db?.close();this.inbox.close();}
}
