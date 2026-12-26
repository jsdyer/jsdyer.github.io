// Read the same half-open GraphQL windows as the site totals. Never group by
// a visitor. An agent name can cover a fleet, a spoof, or several clients.
import {archivePath,classify} from './labels.mjs';
import {browserTools} from './inventory.mjs';
import {automatic,omit,dayOf,DAY} from './history.mjs';
import {airportIds} from './airport-order.mjs';

const MINUTE=60000, MAX_MINUTES=20, SLOTS=4096, TRACKS=6, BEST=30;
const ranks=new Map(airportIds.map((id,i)=>[id,i]));
const allowed=(family,tool)=>automatic.has(family) && browserTools.has(tool) && !omit.has(tool);
const pair=r=>r.family+'|'+r.tool;
const key=r=>pair(r)+'|'+Number(r.airport);
const integer=n=>Number.isSafeInteger(n) && n>=0;
const encode=bytes=>bytes.toBase64?bytes.toBase64():btoa(String.fromCharCode(...bytes));
function decode(value,size) {
  const bytes=Uint8Array.fromBase64?Uint8Array.fromBase64(value):Uint8Array.from(atob(value),c=>c.charCodeAt(0));
  if(bytes.length!==size)throw Error('Invalid sweep window');
  return bytes;
}

// Generic occupied slots are a lower bound on path diversity. Collisions
// can hide a run but never turn one repeated path into a hundred paths.
function slot(path) {
  let n=2166136261;
  for(let i=0;i<path.length;i++)n=Math.imul(n^path.charCodeAt(i),16777619);
  return (n^(n>>>16)) & (SLOTS-1);
}

function target(d,labels) {
  if(d.clientRequestHTTPMethodName!=='GET' || d.edgeResponseStatus!==200)return;
  const {tool,family}=labels??classify(d.clientRequestPath,d.userAgent,200);
  if(!allowed(family,tool))return;
  const path=archivePath(d.clientRequestPath.split(/[?#]/,1)[0]);
  if(path.length>512 || !/^\/[a-z0-9-]+\/[A-Za-z0-9._/-]+$/.test(path) ||
      path.includes('//') || !/(?:\/|\.(?:html?|jsonl?|geojson|csv|tsv|xml|parquet|sqlite)(?:\.gz)?)$/i.test(path))return;
  if(path==='/'+tool+'/index.html')return;
  if(path.startsWith('/flightweather/airports/')) {
    // Only positions in the frozen public directory qualify. Numbers in a
    // query string, an unrelated path or an unknown record are never ranks.
    if(tool!=='flightweather')return;
    const id=/^\/flightweather\/airports\/(\d+)\/(?:index\.html)?$/.exec(path)?.[1];
    const i=ranks.get(id);
    if(i!==undefined && i<SLOTS)return {family,tool,airport:true,i};
    return;
  }
  return {family,tool,airport:false,i:slot(path.replace(/\/index\.html$/,'/'))};
}

function restorePending(pending) {
  const bins=new Map();
  for(const {family,tool,airport,requests,mask} of pending) {
    const bytes=decode(mask,SLOTS/8);
    const bin={family,tool,airport,requests,slots:new Set()};
    for(let i=0;i<SLOTS;i++)if(bytes[i>>3] & (1<<(i&7)))bin.slots.add(i);
    bins.set(key(bin),bin);
  }
  return bins;
}
function savePending({family,tool,airport,requests,slots}) {
  const bytes=new Uint8Array(SLOTS/8);
  for(const i of slots)bytes[i>>3]|=1<<(i&7);
  return {family,tool,airport,requests,mask:encode(bytes)};
}

function byStrength(a,b) {
  return Number(b.ordered)-Number(a.ordered) || b.distinct-a.distinct ||
    b.requests-a.requests || pair(a).localeCompare(pair(b));
}

// A missing legacy observation is unknown for the full window, even when
// all of the other minutes have zero errors. Never infer causation here.
const addObserved=(a,b)=>integer(a) && integer(b) && integer(a+b)?a+b:null;

function evidence(hit,lastMinute,history,ages) {
  const bins=[];
  let errors=0,limited=0;
  for(let j=hit.minutes-1;j>=0;j--) {
    const [requests,low,high,distinct,server,rate]=history[j];
    errors=addObserved(errors,server);
    limited=addObserved(limited,rate);
    const item={requests,distinct};
    if(hit.ordered) {
      // Ordered intervals have disjoint ascending rank ranges. Last-seen
      // age recovers all positions, including gaps, without a request log.
      item.positions=[];
      for(let i=low;i<=high;i++)if(ages[i]===j+1)item.positions.push(i+1);
      item.distinct=item.positions.length;
    }
    // Pre-upgrade generic intervals can have repeat paths across minutes.
    // A last-seen histogram cannot recover their per-minute cardinality.
    if(!integer(item.distinct))return;
    bins.push(item);
  }
  return {start:lastMinute-hit.minutes+1,bins,errors,limited};
}

// Age one byte per occupied slot instead of retaining twenty minute maps.
// A suffix sum over last-seen ages gives the number of occupied slots in
// each trailing window. Every UTC minute in it had >=5 occupied slots.
function step(bin,old,best,minute,impact) {
  const {family,tool,airport,slots}=bin;
  const ages=old?.ages??new Uint8Array(SLOTS);
  const history=old?.history??[];
  const counts=new Uint16Array(MAX_MINUTES+1);
  for(let i=0;i<SLOTS;i++)if(ages[i]) {
    ages[i]=ages[i]>=MAX_MINUTES?0:ages[i]+1;
    counts[ages[i]]++;
  }
  let low=SLOTS,high=-1;
  for(const i of slots) {
    if(ages[i])counts[ages[i]]--;
    ages[i]=1;
    counts[1]++;
    low=Math.min(low,i);
    high=Math.max(high,i);
  }
  history.unshift([bin.requests,low,high,slots.size,impact.errors,impact.limited]);
  if(history.length>MAX_MINUTES)history.pop();
  const id=pair(bin);
  let winner=best.get(id);
  let requests=0,distinct=0,ordered=airport;
  for(let j=0;j<history.length;j++) {
    requests+=history[j][0];
    if(!integer(requests))throw Error('Invalid sweep total');
    distinct+=counts[j+1];
    if(j && history[j][2]>=history[j-1][1])ordered=false;
    if(j<2 || distinct<100 || distinct*2<requests)continue;
    const hit={family,tool,requests,distinct,minutes:j+1,ordered};
    if(!winner || byStrength(hit,winner)<0)winner=hit;
  }
  // Materialize at most one new private trace per track and minute.
  if(winner!==best.get(id)) {
    const trace=evidence(winner,minute,history,ages);
    if(trace)winner.evidence=trace;
    best.set(id,winner);
  }
  return {family,tool,airport,ages,history};
}

export function advanceSweeps(previous,from,end,rows,labels=null) {
  const day=dayOf(from);
  if(!integer(from) || !integer(end) || end<=from || dayOf(end-1)!==day ||
    !Array.isArray(rows) || rows.length>=5000 || (labels && labels.length!==rows.length) || (previous &&
      (previous.day!==day || !integer(previous.until) || previous.until>from)))
    throw Error('Invalid sweep interval');
  const resume=previous?.until===from;
  let partial=!!previous?.partial || (!resume && from!==Date.parse(day));
  let sampled=!!previous?.sampled;
  const first=from-from%MINUTE;
  const skipFirst=from!==first && (!resume || previous.pending===null);
  const windows=new Map(),minutes=new Map(),impacts=new Map();
  if(resume && previous.pending?.length)windows.set(first,restorePending(previous.pending));
  if(resume && from!==first && !skipFirst) {
    impacts.set(first,{errors:previous.pendingImpact?.errors??null,limited:previous.pendingImpact?.limited??null});
  }
  // Reuse only the finite labels from the corresponding site total row.
  for(let index=0;index<rows.length;index++) {
    const {dimensions:d,count,avg}=rows[index];
    const item=target(d,labels?.[index]);
    const code=Number(d.edgeResponseStatus);
    const field=code===429?'limited':code>=500 && code<600?'errors':null;
    if(!item && !field)continue;
    if(!minutes.has(d.datetimeMinute))minutes.set(d.datetimeMinute,Date.parse(d.datetimeMinute));
    const t=minutes.get(d.datetimeMinute);
    if(!integer(t) || t%MINUTE || t<first || t>=end || !integer(count) || !count ||
        !Number.isFinite(avg?.sampleInterval) || avg.sampleInterval<1)
      throw Error('Invalid sweep observation');
    sampled ||= avg.sampleInterval>1;
    if(field) {
      // Cover every method, path and agent on the site. Only totals cross
      // this boundary, independent of the crawler's own successful GETs.
      if(!impacts.has(t))impacts.set(t,{errors:0,limited:0});
      const impact=impacts.get(t);
      impact[field]=addObserved(impact[field],count);
      continue;
    }
    if(!windows.has(t))windows.set(t,new Map());
    const groups=windows.get(t);
    const {family,tool,airport,i}=item, id=key(item);
    if(!groups.has(id))groups.set(id,{family,tool,airport,requests:0,slots:new Set()});
    const bin=groups.get(id);
    bin.slots.add(i);
    bin.requests+=count;
    if(!integer(bin.requests))throw Error('Invalid sweep total');
  }

  const best=new Map((previous?.best??[]).map(r=>[pair(r),r]));
  let active=new Map(),pending=null,pendingImpact=null;
  if(resume)for(const r of previous.active) {
    active.set(key(r),{...r,ages:decode(r.ages,SLOTS),history:r.history.slice()});
  }
  for(let t=first;t<end;t+=MINUTE) {
    if(skipFirst && t===first)continue;
    const bins=Array.from(windows.get(t)?.values()??[]);
    const impact=impacts.get(t)??{errors:0,limited:0};
    if(t+MINUTE>end) {
      // Split queries may straddle a minute. Do not count a partial minute
      // if it is too broad to checkpoint safely. Never bridge the gap.
      if(bins.length>TRACKS*2){partial=true;active.clear();}
      else {pending=bins.map(savePending);pendingImpact=impact;}
      break;
    }
    const candidates=bins.filter(r=>r.slots.size>=5)
      .sort((a,b)=>b.slots.size-a.slots.size || key(a).localeCompare(key(b)));
    if(candidates.length>TRACKS)partial=true;
    const next=new Map();
    const minute=t%DAY/MINUTE;
    for(const bin of candidates.slice(0,TRACKS)) {
      const id=key(bin);
      next.set(id,step(bin,active.get(id),best,minute,impact));
    }
    active=next;
  }
  // Never carry working data across dates or keep it in the closed archive.
  if(end===Date.parse(day)+DAY)active.clear();
  return {day,until:end,partial,sampled,best:[...best.values()].sort(byStrength).slice(0,BEST),
    active:Array.from(active.values(),r=>({...r,ages:encode(r.ages)})),pending,pendingImpact};
}

// The caller applies the same date hold as the HTTP feed. Cross-check each
// hit against that day's already-released name and tool before projection.
export function releaseSweeps(state,publishedDay) {
  const out=[];
  if(!state || state.day!==publishedDay?.day || !Array.isArray(state.best))return out;
  const seen=new Set();
  for(const {family,tool,requests,distinct,minutes,ordered} of state.best.slice(0,BEST)) {
    if(!allowed(family,tool) || !integer(requests) || !integer(distinct) ||
       distinct<100 || distinct>SLOTS || distinct>requests || distinct*2<requests ||
       !integer(minutes) || minutes<3 || minutes>MAX_MINUTES || typeof ordered!=='boolean' ||
       (ordered && (tool!=='flightweather' || distinct>ranks.size)))continue;
    const count=publishedDay.bots.find(b=>b.family===family)?.tools.find(t=>t.tool===tool)?.requests;
    if(!integer(count) || count<requests || (count!==requests && count-requests<10) ||
       (requests!==distinct && requests-distinct<10))continue;
    const hit={family,tool,requests,distinct,minutes,ordered};
    if(seen.has(pair(hit)))continue;
    seen.add(pair(hit));
    out.push(hit);
  }
  return out;
}
