// These labels came from the HTTP Host field. They cannot establish a TCP
// destination, an open service, the number of senders or their intent.
import {DAY,dayOf,iso} from './history.mjs';
import {zoneRows} from './collector.mjs';

const first=Date.parse('2026-12-26'),span=5*DAY,limit=1500,minute=60000;
const period=t=>first+Math.floor((t-first)/span)*span;
const valid=n=>Number.isSafeInteger(n)&&n>=0;
const suffix=n=>valid(n)&&n>0&&n<=65535&&n!==80&&n!==443;
const check=ok=>{if(!ok)throw Error('Invalid Host summary');};
const query=`query($zone:String!, $start:Time!, $end:Time!){
 viewer{zones(filter:{zoneTag:$zone}){httpRequestsAdaptiveGroups(limit:${limit},
 filter:{datetime_geq:$start,datetime_lt:$end,requestSource:"eyeball",clientRequestHTTPHost_like:"%:%"}){
 count dimensions{datetimeMinute clientRequestHTTPHost} avg{sampleInterval}}}}}`;

// Only the reduced daily counts leave this function. Cloudflare's adaptive
// counts already include sampling weights. Never multiply by sampleInterval.
export function portDay(day,rows){
  const start=Date.parse(day);
  check(start>=first&&dayOf(start)===day&&Array.isArray(rows)&&rows.length<limit);
  const labels=new Map(),minutes=new Map(),seen=new Set();
  let requests=0,peak_distinct=0,sampled=0;
  for(const {count,dimensions,avg} of rows){
    const {datetimeMinute,clientRequestHTTPHost:host}=dimensions;
    const at=Date.parse(datetimeMinute);
    check(typeof host==='string'&&typeof datetimeMinute==='string'&&
      /^\d{4}-\d\d-\d\dT\d\d:\d\d:00(?:\.0+)?(?:Z|\+00:00)$/.test(datetimeMinute)&&
      at>=start&&at<start+DAY&&at%minute===0&&valid(count)&&count>0&&
      Number.isFinite(avg?.sampleInterval)&&avg.sampleInterval>=1);
    if(avg.sampleInterval>1)sampled=1;
    const match=/^(?:www\.)?coolcode\.ca:(\d+)$/i.exec(host);
    if(!match||!suffix(Number(match[1])))continue;
    // Multiple Host spellings can refer to one label in the same minute.
    const key=at+'|'+host;
    check(!seen.has(key));
    seen.add(key);
    const value=Number(match[1]);
    labels.set(value,(labels.get(value)??0)+count);
    requests+=count;
    check(valid(requests));
    if(!minutes.has(at))minutes.set(at,new Set());
    peak_distinct=Math.max(peak_distinct,minutes.get(at).add(value).size);
  }
  return {day,sampled,requests,peak_distinct,totals:JSON.stringify([...labels].sort(([a],[b])=>a-b))};
}

// Reject a misplaced period and reconstruct only allowlisted scalars. No
// daily breakdown, minute stamp or list of suffixes reaches the public feed.
function checkedWindow(day,item){
  const end=Date.parse(day)+DAY, start=end-span;
  const {version,sampled,requests,distinct,peakDistinct}=item;
  check(start>=first&&period(start)===start&&dayOf(start)===item.start&&version===1&&
    typeof sampled==='boolean'&&(requests===null?distinct===null&&peakDistinct===null:
      requests===0?distinct===0&&peakDistinct===0:
        valid(requests)&&requests>=10&&valid(distinct)&&distinct<=Math.min(requests,65533)&&
        valid(peakDistinct)&&peakDistinct>=1&&peakDistinct<=distinct));
  return {version,start:item.start,sampled,requests,distinct,peakDistinct};
}

export function portWindow(days){
  check(Array.isArray(days)&&days.length===5);
  const start=Date.parse(days[0].day),all=new Set();
  let sampled=false,requests=0,peakDistinct=0;
  for(const [i,row] of days.entries()){
    check(row.day===dayOf(start+i*DAY)&&[0,1].includes(row.sampled)&&valid(row.requests)&&valid(row.peak_distinct));
    const entries=JSON.parse(row.totals);
    check(Array.isArray(entries)&&entries.length<limit&&row.peak_distinct<=entries.length&&
      (row.peak_distinct>0||entries.length===0));
    let sum=0,last=0;
    for(const pair of entries){
      check(Array.isArray(pair)&&pair.length===2);
      const [label,n]=pair;
      check(suffix(label)&&label>last&&valid(n)&&n>0);
      sum+=n;last=label;all.add(label);
    }
    check(sum===row.requests);
    requests+=sum;
    sampled ||= row.sampled===1;
    peakDistinct=Math.max(peakDistinct,row.peak_distinct);
  }
  const hide=requests>0&&requests<10;
  return checkedWindow(days[4].day,{version:1,start:days[0].day,sampled,
    requests:hide?null:requests,distinct:hide?null:all.size,peakDistinct:hide?null:peakDistinct});
}

const key='host-suffix-v1',settle=15*minute;
const insert=`INSERT INTO edge_port_days(day,sampled,requests,peak_distinct,totals)
 VALUES(?,?,?,?,?) ON CONFLICT(day) DO NOTHING`;

// Existing alarm only. One query per complete UTC date, oldest first. Read
// the private rows for a block only when all five exist. A crash between the
// insert and the release leaves a complete block eligible on the next tick.
export async function archivePorts(env,storage,now=Date.now(),source=zoneRows){
  if(!env.ZONE_ANALYTICS_TOKEN)return false;
  const until=Math.floor((now-settle)/DAY)*DAY;
  if(until<=first)return false;
  const state=await storage.get(key);
  if(state?.next>now)return false;
  const db=env.ARCHIVE,from=Math.max(first,until-30*DAY);
  const retry={};
  try{
    const {results}=await db.prepare(`SELECT day,published IS NOT NULL AS sealed FROM edge_port_days
      WHERE day>=? AND day<?`).bind(dayOf(period(from)),dayOf(until)).all();
    const saved=new Map(results.map(row=>[row.day,row.sealed]));
    const pending=[];
    for(let t=from;t<until;t+=DAY){
      const day=dayOf(t);
      if(saved.has(day))continue;
      const held=state?.retry?.[day];
      if(held?.at>now)retry[day]=held;
      else pending.push(t);
    }
    if(pending.length){
      const t=pending.shift(),day=dayOf(t);
      let record;
      try{
        const rows=await source(env,{start:iso(t),end:iso(t+DAY)},query,'httpRequestsAdaptiveGroups');
        record=portDay(day,rows);
      }catch(error){
        // One delayed retry after 15 minutes and one after two hours.
        // Keep exhausted and out-of-range dates absent as they age out.
        const tries=(state?.retry?.[day]?.tries??0)+1;
        const at=error?.message==='range'||tries>=3?t+31*DAY+settle:now+(tries===1?15:120)*minute;
        retry[day]={tries,at};
        console.warn('Host suffix report unavailable for '+day+'.');
      }
      if(record){
        await db.prepare(insert).bind(day,record.sampled,record.requests,record.peak_distinct,record.totals).run();
        saved.set(day,0);
      }
    }
    for(let t=period(from);t+span<=until;t+=span){
      const last=dayOf(t+4*DAY);
      if(saved.get(last)!==0||![0,1,2,3].every(i=>saved.has(dayOf(t+i*DAY))))continue;
      const {results:days}=await db.prepare(`SELECT day,sampled,requests,peak_distinct,totals FROM edge_port_days
        WHERE day BETWEEN ? AND ? ORDER BY day`).bind(dayOf(t),last).all();
      const summary=portWindow(days);
      await db.prepare('UPDATE edge_port_days SET published=? WHERE day=? AND published IS NULL')
        .bind(JSON.stringify(summary),last).run();
    }
    const next=pending.length?now+20000:Math.min(until+DAY+settle,...Object.values(retry).map(r=>r.at));
    await storage.put(key,{next,retry});
    return pending.length>0;
  }catch{
    await storage.put(key,{next:now+15*minute,retry:{...state?.retry,...retry}});
    throw Error('Host suffix archive deferred');
  }
}

// The caller has already enforced the closed-day delay and 60-day cutoff.
// Fetch public summaries only, never the private per-label counters.
export async function attachPortWindows(db,days){
  if(!days.length||days.at(-1).day<dayOf(first+4*DAY))return;
  const {results}=await db.prepare(`SELECT day,published FROM edge_port_days
    WHERE day BETWEEN ? AND ? AND published IS NOT NULL`).bind(days[0].day,days.at(-1).day).all();
  const packets=new Map(days.map(d=>[d.day,d]));
  for(const {day,published} of results){
    if(!packets.has(day))continue;
    try{packets.get(day).portWindow=checkedWindow(day,JSON.parse(published));}
    catch{console.warn('Withholding invalid Host summary.');}
  }
}
