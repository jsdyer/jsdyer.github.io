// Aggregate-only owner diagnostics. Do not publish status, open another
// connection, checkpoint a live WAL or scan the pageview history here.
import {closeSync,constants,fstatSync,lstatSync,openSync,readFileSync,statfsSync,statSync} from 'node:fs';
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

function readSmall(path,limit){
  let fd;
  try{
    fd=openSync(path,constants.O_RDONLY|constants.O_NOFOLLOW|constants.O_NONBLOCK);
    const stat=fstatSync(fd);
    if(!stat.isFile()||stat.size>limit)throw Error('Invalid summary');
    return JSON.parse(readFileSync(fd,'utf8'));
  }finally{if(fd!==undefined)closeSync(fd);}
}

// Opening the operations connection can activate WAL before handoff.
// Use the running handle or show only the verified import's table count.
function operationsStorage(store){
  const path=join(store.dir,'operations.sqlite');
  const file=lstatSync(path,{throwIfNoEntry:false});
  const marker=lstatSync(path+'.checked.json',{throwIfNoEntry:false});
  if(!file&&!marker&&!store.operations)return undefined;
  if(!file?.isFile()||!marker?.isFile())return null;
  if(store.operations)return database(store.dir,'operations',store.operations);
  const receipt=readSmall(path+'.checked.json',4096);
  if(receipt?.version!==1||receipt.verified!==true||!/^[0-9a-f]{64}$/.test(receipt.source))return null;
  return {bytes:file.size,walBytes:lstatSync(path+'-wal',{throwIfNoEntry:false})?.size??0,
    tables:count(receipt.tables),atImport:true};
}

// The container has no host service sockets, backup directories or logs.
function hostHealth(dir){
  try{
    const data=readSmall(join(dir,'host-health.json'),2048);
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

// The same report can appear at multiple points. Keep the scopes separate.
// Only return numbers and fixed field names. All reads use minute-key ranges.
export function intakeSummary(db,now){
  if(!db)return null;
  const end=Math.floor(now/60000),start=end-60;
  const has=db.prepare("SELECT 1 FROM sqlite_schema WHERE type='table' AND name=?");
  const empty=()=>Array(60).fill(null);
  const local={calls:0,events:0,checks:0,polls:0,totals:0,other:0,sg:0,errors:0,closed:0,
    bridge:0,health:0,refresh:0,refreshErrors:0,peak:0,peakAt:null,
    masks:empty(),minutes:empty()};
  const visitor={calls:0,legacy:0,checks:0,posts:0,sg:0,sin:0,errors:0,
    fallbackPosts:0,fallbackChecks:0,minutes:empty()};
  if(has.get('_cc_intake_minutes')&&has.get('_cc_intake_coverage')){
    const coverage=db.prepare(`SELECT minute,mask,peak,peakSecond FROM _cc_intake_coverage
      WHERE minute>=? AND minute<? ORDER BY minute`).all(start,end);
    for(const row of coverage){
      const i=count(row.minute-start);
      if(i>=60||count(row.mask)>63)throw Error('Invalid coverage');
      local.masks[i]=row.mask;
      if(row.mask===63)local.minutes[i]=0;
      if(count(row.peak)>local.peak){
        if(Math.floor(count(row.peakSecond)/60)!==row.minute)throw Error('Invalid peak');
        local.peak=row.peak;
        local.peakAt=row.peakSecond*1000;
      }
    }
    for(const r of db.prepare(`SELECT minute,route,method,status,calls,sgSource FROM _cc_intake_minutes
      WHERE minute>=? AND minute<?`).all(start,end)){
      const n=count(r.calls),i=count(r.minute-start);
      if(i>=60||count(r.sgSource)>n)throw Error('Invalid request sample');
      if(r.route==='@poll-refresh'){
        local.refresh+=n;
        if(r.status!==200)local.refreshErrors+=n;
      }else if(r.route==='/coolcode-intake/v1'){
        if(r.method==='GET')local.health+=n;
        else local.bridge+=n;
      }else{
        local.calls+=n;
        local.minutes[i]=(local.minutes[i]??0)+n;
        local.sg+=r.sgSource;
        if(r.status>=400)local.errors+=n;
        if(r.status===0)local.closed+=n;
        if(r.method==='OPTIONS')local.checks+=n;
        else if(r.route==='/event'&&r.method==='POST')local.events+=n;
        else if(r.route==='/total'&&r.method==='GET')local.totals+=n;
        else if(r.route==='/poll'&&r.method==='GET')local.polls+=n;
        else local.other+=n;
      }
    }
  }
  if(has.get('worker_route_minutes')){
    for(const r of db.prepare(`SELECT minute,route,method,status,calls,sgSource,singapore FROM worker_route_minutes
      WHERE minute>=? AND minute<?`).all(start,end)){
      const n=count(r.calls),i=count(r.minute-start);
      if(i>=60||count(r.sgSource)>n||count(r.singapore)>n)throw Error('Invalid Worker sample');
      visitor.calls+=n;
      visitor.minutes[i]=(visitor.minutes[i]??0)+n;
      if(r.status>=400)visitor.errors+=n;
      if(r.route==='/event'){
        visitor.legacy+=n;
        visitor.sin+=r.singapore;
        visitor.sg+=r.sgSource;
        if(r.method==='OPTIONS')visitor.checks+=n;
        if(r.method==='POST')visitor.posts+=n;
      }
      if(r.route==='/event-backup'){
        if(r.method==='POST')visitor.fallbackPosts+=n;
        if(r.method==='OPTIONS')visitor.fallbackChecks+=n;
      }
    }
    if(has.get('worker_host_minutes')){
      const hosts={};
      for(const r of db.prepare(`SELECT host,sum(calls) calls,sum(sgSource) sg,
        sum(CASE WHEN route='/event' AND method='POST' THEN calls ELSE 0 END) posts,
        sum(CASE WHEN route='/event' AND method='OPTIONS' THEN calls ELSE 0 END) checks,
        sum(CASE WHEN route='/event-backup' AND method='POST' THEN calls ELSE 0 END) backups,
        min(minute) first,max(minute) last,max(CASE WHEN route='/event' THEN minute END) lastEvent
        FROM worker_host_minutes WHERE minute>=? AND minute<? AND host IN ('api','original','other')
        GROUP BY host`).all(start,end)){
        hosts[r.host]={calls:count(r.calls),sg:count(r.sg),posts:count(r.posts),checks:count(r.checks),
          backups:count(r.backups),first:count(r.first)*60000,last:count(r.last)*60000,
          lastEvent:r.lastEvent==null?null:count(r.lastEvent)*60000};
      }
      if(Object.keys(hosts).length)visitor.hosts=hosts;
    }
    if(has.get('worker_legacy_minutes')){
      const types=db.prepare(`SELECT sum(CASE WHEN kind='pageview' THEN calls ELSE 0 END) AS views,
        sum(CASE WHEN kind='suggestion' THEN calls ELSE 0 END) AS suggestions
        FROM worker_legacy_minutes WHERE minute>=? AND minute<? AND kind<>'preflight'`).get(start,end);
      if(types.views!=null)visitor.types={views:count(types.views),suggestions:count(types.suggestions)};
    }
  }
  return {end:end*60000,local:local.masks.some(n=>n!=null)||local.calls?local:null,
    visitor:visitor.calls?visitor:null};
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
  const databases={reports:database(store.dir,'reports',reports),inbox:database(store.dir,'inbox',store.inbox)};
  const operations=optional(operationsStorage,store);
  if(operations!==undefined)databases.operations=operations;
  return {
    host:hostHealth(store.dir),throttledToday:store.throttledToday(),
    botActivity:optional(botActivity,reports,now),browserErrors:optional(browserErrors,reports,now),
    intake:optional(intakeSummary,reports,now),
    version:1,asOf:now,phase,applied:count(applied),
    pending:count(store.pending()),duplicates:count(duplicates),
    raw:phase==='capture'?null:count(reports.prepare('SELECT total FROM _cc_base').get().total),
    lastDelivery:count(lastDelivery),lastReview:count(store.lastReview??0),
    reviewError:!!store.reviewError,receiverError:!!store.error,
    disk:{total:blocks*bsize,free:bavail*bsize},
    process:{uptime:Math.floor(uptime()),rss:memoryUsage.rss()},
    databases,
    workload:store.meter?.snapshot?.()??null
  };
}

// Called only after the private receiver authenticates the Visitor role.
export function workloadHistory(store,range){
  return readWorkloadHistory(store.inbox,range);
}
