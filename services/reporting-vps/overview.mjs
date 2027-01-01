// Aggregate-only owner diagnostics. Do not publish status, open another
// connection, checkpoint a live WAL or scan the pageview history here.
import {closeSync,constants,fstatSync,openSync,readFileSync,statfsSync,statSync} from 'node:fs';
import {join} from 'node:path';
import {memoryUsage,uptime} from 'node:process';

function database(dir,name,db){
  if(!db)return {bytes:0,walBytes:0,tables:0};
  const path=join(dir,name+'.sqlite');
  const tables=db.prepare("SELECT count(*) AS n FROM sqlite_schema WHERE type='table' AND name NOT GLOB 'sqlite_*'").get().n;
  return {bytes:statSync(path).size,walBytes:statSync(path+'-wal',{throwIfNoEntry:false})?.size??0,tables};
}

function count(n){
  if(!Number.isSafeInteger(n)||n<0)throw Error('Invalid reporting counter');
  return n;
}

// Read only the small numeric host summary. The container has no host
// service sockets, backup directories, credentials for systemd or host logs.
function hostHealth(dir){
  let fd;
  try{
    fd=openSync(join(dir,'host-health.json'),constants.O_RDONLY|constants.O_NOFOLLOW|constants.O_NONBLOCK);
    const stat=fstatSync(fd);
    if(!stat.isFile()||stat.size>2048)return null;
    const data=JSON.parse(readFileSync(fd,'utf8'));
    const services={};
    for(const key of ['apache','docker','watchdog','sources']){
      const value=data.services?.[key];
      services[key]=typeof value==='boolean'?value:null;
    }
    if(!Number.isFinite(data.load)||data.load<0)return null;
    return {at:count(data.at),uptime:count(data.uptime),cores:count(data.cores),load:data.load,
      ramTotal:count(data.ramTotal),ramFree:count(data.ramFree),
      backup:data.backup===null?null:count(data.backup),services};
  }catch{return null;}
  finally{if(fd!==undefined)closeSync(fd);}
}

export function overview(store){
  const {phase,applied,duplicates,lastDelivery}=store.state();
  if(!['capture','replaying','live'].includes(phase))throw Error('Invalid reporting phase');
  const reports=phase==='capture'?null:store.db;
  const {blocks,bavail,bsize}=statfsSync(store.dir);
  return {
    host:hostHealth(store.dir),throttledToday:store.throttledToday(),
    version:1,asOf:Date.now(),phase,applied:count(applied),
    pending:count(store.pending()),duplicates:count(duplicates),
    raw:phase==='capture'?null:count(reports.prepare('SELECT total FROM _cc_base').get().total),
    lastDelivery:count(lastDelivery),lastReview:count(store.lastReview??0),
    reviewError:!!store.reviewError,receiverError:!!store.error,
    disk:{total:blocks*bsize,free:bavail*bsize},
    process:{uptime:Math.floor(uptime()),rss:memoryUsage.rss()},
    databases:{reports:database(store.dir,'reports',reports),inbox:database(store.dir,'inbox',store.inbox)},
    workload:store.meter?.snapshot?.()??null
  };
}
