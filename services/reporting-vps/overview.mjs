// Aggregate-only owner diagnostics. Do not publish status, open another
// connection, checkpoint a live WAL or scan the pageview history here.
import {closeSync,constants,fstatSync,openSync,readFileSync,statfsSync,statSync} from 'node:fs';
import {readWorkloadHistory} from './sqlite.mjs';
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

// Only read the last hour of minute aggregates. The current minute is
// incomplete. A lack of automation signals is not a human verdict.
function botActivity(db,now){
  if(!db)return null;
  const minute=Math.floor(now/60000);
  const rows=db.prepare(`SELECT bot AS family,sum(views) AS views FROM _cc_pulse_minutes
    WHERE minute>=? AND minute<? GROUP BY bot ORDER BY views DESC,bot`).all(minute-60,minute);
  const signals=rows.filter(row=>row.family!=='unclassified');
  const sum=list=>list.reduce((n,r)=>n+r.views,0);
  return {views:sum(rows),flagged:sum(signals),top:signals.slice(0,5),end:minute*60000};
}

function browserErrors(db,now){
  if(!db)return null;
  const exists=db.prepare("SELECT 1 FROM sqlite_schema WHERE type='table' AND name='browser_error_days'").get();
  const start=days=>new Date(now-(days-1)*86400000).toISOString().slice(0,10);
  const query=exists&&db.prepare(`WITH issues AS (
    SELECT tool,kind,source,line,col AS "column",via,sum(events) AS events,
      sum(automated) AS automated,min(first_ms) AS first,max(last_ms) AS last
    FROM browser_error_days WHERE day BETWEEN ? AND ? GROUP BY tool,kind,source,line,col,via)
    SELECT *,count(*) OVER() AS groups,sum(events) OVER() AS reports,
      sum(automated) OVER() AS flagged,min(first) OVER() AS since
    FROM issues ORDER BY events DESC,last DESC,tool,kind,source,line,"column",via LIMIT 100`);
  let since=null;
  const ranges={};
  for(const days of [1,7,30]){
    const results=query?query.all(start(days),start(1)):[];
    const first=results[0];
    if(days===30)since=first?.since??null;
    ranges[days===1?'today':days]={events:first?.reports??0,automated:first?.flagged??0,
      groups:first?.groups??0,rows:results.map(({groups,reports,flagged,since,...row})=>row)};
  }
  return {since,ranges};
}

// A missing optional summary must not mask the delivery/queue status.
function optional(read,db,now){
  try{return read(db,now);}catch{return null;}
}

export function overview(store){
  const {phase,applied,duplicates,lastDelivery}=store.state();
  if(!['capture','replaying','live'].includes(phase))throw Error('Invalid reporting phase');
  const reports=phase==='capture'?null:store.db;
  const now=Date.now();
  const {blocks,bavail,bsize}=statfsSync(store.dir);
  return {
    host:hostHealth(store.dir),throttledToday:store.throttledToday(),
    botActivity:optional(botActivity,reports,now),browserErrors:optional(browserErrors,reports,now),
    version:1,asOf:now,phase,applied:count(applied),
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

// Called only after the private receiver authenticates the Visitor role.
export function workloadHistory(store,range){
  return readWorkloadHistory(store.inbox,range);
}
