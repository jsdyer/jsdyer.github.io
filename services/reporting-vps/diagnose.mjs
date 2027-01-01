// Pipe to node --input-type=module in the running receiver. Only the private
// temporary copies are opened for writes. No network calls or secret output.
import {DatabaseSync,backup} from 'node:sqlite';
import {copyFileSync,mkdtempSync,readFileSync,rmSync,statfsSync,statSync} from 'node:fs';
import {createHash} from 'node:crypto';
import {Store} from './store.mjs';

const messages=[
  'Unverified database','Integrity failure','Counter mismatch','Incorrect inbox key',
  'Missing baseline','Unsupported SQLite parameter','Invalid envelope',
  'no such table','no such column','no such function','NOT NULL constraint failed',
  'CHECK constraint failed','UNIQUE constraint failed','foreign key constraint failed',
  'no such savepoint','cannot rollback','malformed JSON','bad JSON path',
  'JSON cannot hold BLOB values','column index out of range','not authorized',
  'attempt to write a readonly database','database is locked','database disk image is malformed',
  'unable to open database file','disk I/O error','database or disk is full',
  'too many SQL variables','Unsupported state or unable to authenticate data',
  'Not enough scratch space','Missing seed marker','Unexpected phase'
];
function describe(e) {
  const reason=messages.find(m=>e.message?.startsWith(m))||'unclassified';
  const code=/^[A-Z_]{2,40}$/.test(e.code)?e.code:'other';
  const location=[...String(e.stack).matchAll(/\/(store|sqlite|diagnose)\.mjs:(\d+):\d+/g)]
    .slice(0,4).map(m=>m[1]+'.mjs:'+m[2]).join(' ');
  return {reason,code,sqlite:Number.isSafeInteger(e.errcode)?e.errcode:null,location};
}
async function snapshot(from,to) {
  const src=new DatabaseSync(from,{readOnly:true});
  try {
    src.exec('PRAGMA query_only=ON; PRAGMA trusted_schema=OFF');
    await backup(src,to,{rate:512});
  } finally { src.close(); }
}
export async function diagnose(root,keyPath,log) {
  let dir,store,stage='space',statement;
  try {
    const space=statfsSync(root);
    const size=file=>{try{return statSync(root+'/'+file).size;}catch{return 0;}};
    const estimate=['inbox.sqlite','reports.sqlite','inbox.sqlite-wal','reports.sqlite-wal','ready.sqlite'].reduce((n,f)=>n+size(f),0);
    if(space.bavail*space.bsize<2*estimate+64*1024*1024)throw Error('Not enough scratch space');
    dir=mkdtempSync(root+'/.diagnose-');
    stage='inbox-snapshot';
    await snapshot(root+'/inbox.sqlite',dir+'/inbox.sqlite');
    const db=new DatabaseSync(dir+'/inbox.sqlite',{readOnly:true});
    let phase;
    try { phase=db.prepare('SELECT phase FROM state').get().phase; }
    finally { db.close(); }
    if(!['capture','replaying','live'].includes(phase))throw Error('Unexpected phase');
    log({phase,node:process.version});
    if(phase==='capture'){
      stage='seed-copy';
      for(const name of ['ready.sqlite','ready.sqlite.checked.json'])copyFileSync(root+'/'+name,dir+'/'+name);
    }else{
      stage='reports-snapshot';
      await snapshot(root+'/reports.sqlite',dir+'/reports.sqlite');
    }
    stage='open';
    store=new Store(dir,readFileSync(keyPath,'utf8').trim());
    if(phase==='capture'){
      stage='seed-load';
      if(!store.load())throw Error('Missing seed marker');
    }
    stage='baseline';
    const totals=()=>({applied:store.state().applied,pending:store.pending(),
      receipts:store.db.prepare('SELECT count(*) n FROM _cc_receipts').get().n,
      expected:store.db.prepare('SELECT total FROM _cc_base').get().total,actual:store.total()});
    log(totals());
    try {
      const row=store.db.prepare('SELECT ?1 AS x, ?2 AS y, ?1 AS z').get(1,2);
      log({numbered:row.x===1&&row.y===2&&row.z===1});
    }catch{log({numbered:false});}
    // Trace prepared statements on this scratch connection only. Never
    // print the query, bound arguments, error text, inbox ID or raw stack.
    const prepare=store.db.prepare.bind(store.db);
    const tables=new Set(prepare("SELECT name FROM sqlite_schema WHERE type='table'").all().map(r=>r.name));
    const authorize=store.db.setAuthorizer.bind(store.db);
    let batch=false;
    store.db.setAuthorizer=rule=>{batch=!!rule;return authorize(rule);};
    store.db.prepare=sql=>{
      if(!batch)return prepare(sql);
      const match=/^\s*(?:INSERT(?: OR \w+)? INTO|UPDATE|DELETE FROM)\s+([a-z_]+)/i.exec(sql);
      statement={table:match&&tables.has(match[1])?match[1]:'other',
        template:createHash('sha256').update(sql).digest('hex').slice(0,12)};
      return prepare(sql);
    };
    stage='replay';
    // Stop at the first failure. One pump is at most 50 records.
    await store.pump();
    log({result:'sample passed',...totals()});
    return true;
  } catch(e) {
    log({stage,...describe(e),statement});
    return false;
  } finally {
    try {store?.close();} finally {if(dir)rmSync(dir,{recursive:true,force:true});}
  }
}
if(!process.argv[1]){
  process.umask(0o077);
  try {
    if(!await diagnose('/data','/config/inbox',data=>console.log(JSON.stringify(data))))process.exitCode=1;
  }catch{console.error('Diagnostic cleanup failed. Check scratch space locally.');process.exitCode=1;}
}
