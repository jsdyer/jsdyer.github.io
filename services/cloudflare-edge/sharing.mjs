// Keep this separate from /public/* and from the existing sitewide counters.
// Both sides come from the SAME group, never a join on time or identity.
import {classifyReferrer, classifyLanding} from './sharing-paths.mjs';
import {browserTools} from './inventory.mjs';
import {DAY, FIRST, dayOf, iso} from './history.mjs';

const minute = 60000;
const site = "FROM events.rumPageloadEvents WHERE timestamp >= $start AND timestamp < $end AND requestHost = 'coolcode.ca'";
const coverage = 'SELECT toDate(timestamp) AS day, COUNT(*) AS n '+site+' GROUP BY day LIMIT 32';
const query = `SELECT toDate(timestamp) AS day, refererHost, refererScheme, refererPath, requestPath, COUNT(*) AS n
  ${site} AND refererHost != '' AND refererHost != 'coolcode.ca' AND refererHost NOT LIKE '%.coolcode.ca'
  GROUP BY day, refererHost, refererScheme, refererPath, requestPath LIMIT 5000`;

function count(n) {
  if(typeof n==='string' && /^\d+$/.test(n))n=Number(n);
  if(!Number.isSafeInteger(n)||n<1)throw Error('Bad load count');
  return n;
}

// Known links to our own public project home pages carry no third-party
// identity. Do not extend this exception to other GitHub accounts or paths.
function project(url) {
  const m=/^https:\/\/github\.com\/jsdyer\/([a-z0-9-]+)\/?$/.exec(url);
  return m && browserTools.has(m[1]);
}

export function sharingDay(day,from,until,groups) {
  const counts=new Map(), routes=new Map();
  for(const g of groups) {
    if(g.day!==day||typeof g.requestPath!=='string'||typeof g.refererHost!=='string'||
       typeof g.refererPath!=='string'||typeof g.refererScheme!=='string')throw Error('Missing sharing fields');
    const source=classifyReferrer(g.refererHost,g.refererScheme,g.refererPath);
    if(!source || /^\/(?:admin|noticeguide|pwncheck-kanon)(?:[/?#]|$)/i.test(g.requestPath))continue;
    const path=classifyLanding(g.requestPath), key=JSON.stringify([source.domain,source.status,source.url,path]);
    const n=count(g.n);
    counts.set(source.domain,(counts.get(source.domain)||0)+n);
    if(!routes.has(key))routes.set(key,{...source,path,views:0});
    routes.get(key).views+=n;
  }
  const rows=[];
  let total=0, other=0;
  for(const row of [...routes.values()].sort((a,b)=>b.views-a.views||a.domain.localeCompare(b.domain))){
    total+=row.views;
    if(counts.get(row.domain)<3 && !project(row.url))other+=row.views;
    else rows.push(row);
  }
  const summary=JSON.stringify({from:iso(from),total,other,rows});
  if(!Number.isSafeInteger(total)||summary.length>400000)throw Error('Large sharing summary');
  return summary;
}

async function read(sql,lo,hi,depth=0) {
  const params={start:iso(lo),end:iso(hi)};
  const {data}=await sql.query({query,params});
  if(!Array.isArray(data))throw Error('Sharing data unavailable');
  if(data.length<5000)return data;
  // Never save a truncated result. Split disjoint ranges before applying
  // privacy thresholds. Each sampled count has already been weighted.
  if(depth>=3)throw Error('Incomplete sharing groups');
  const mid=Math.floor((lo+hi)/2000)*1000;
  const left=await read(sql,lo,mid,depth+1);
  return left.concat(await read(sql,mid,hi,depth+1));
}

export async function collectSharing(env,lo,hi) {
  const params={start:iso(lo),end:iso(hi)};
  const {data}=await env.ANALYTICS_SQL.query({query:coverage,params});
  if(!Array.isArray(data)||data.length>=32)throw Error('Incomplete coverage');
  const days=new Map();
  for(const {day,n} of data) {
    const start=Date.parse(day);
    if(!Number.isFinite(start)||dayOf(start)!==day||start>=hi||start+DAY<=lo||days.has(day))throw Error('Invalid date');
    count(n);
    days.set(day,[]);
  }
  if(!days.size)return;
  for(const g of await read(env.ANALYTICS_SQL,lo,hi)){
    if(!days.has(g.day))throw Error('Incomplete day');
    days.get(g.day).push(g);
  }
  const writes=[];
  for(const [day,groups] of days){
    const start=Date.parse(day), from=Math.max(start,lo), until=Math.min(start+DAY,hi);
    const summary=sharingDay(day,from,until,groups);
    writes.push(env.ARCHIVE.prepare(`INSERT INTO edge_sharing_days(day,until_ms,summary) VALUES(?,?,?)
      ON CONFLICT(day) DO UPDATE SET until_ms=excluded.until_ms,summary=excluded.summary
      WHERE excluded.until_ms>edge_sharing_days.until_ms`).bind(day,until,summary));
  }
  await env.ARCHIVE.batch(writes);
}

// One lightweight check per alarm, no new cron or public endpoint. Poll
// twice per hour; on first run and after outages also fill missing dates.
export async function archiveSharing(env,storage,now) {
  if(!env.ANALYTICS_SQL?.query || (await storage.get('sharingNext'))>now)return;
  const hi=Math.floor(now/minute)*minute-10*minute;
  const today=Math.floor((hi-1)/DAY)*DAY;
  const first=Math.max(Date.parse(FIRST),today-29*DAY);
  if(hi<=first)return;
  await storage.put('sharingNext',now+5*minute);
  const {results}=await env.ARCHIVE.prepare('SELECT day,until_ms FROM edge_sharing_days WHERE day>=? ORDER BY day').bind(dayOf(first)).all();
  const dates=new Map(results.map(r=>[r.day,r.until_ms]));
  // Collect the current date even if an old window has failed. Only request
  // closed windows that still have holes. Zero external views with any site
  // coverage is a real observation, a missing browser day is a gap.
  await collectSharing(env,Math.max(today,first),hi);
  // Rotate gaps so that an empty provider date cannot starve older ones.
  const gaps=[];
  for(let d=today-DAY;d+DAY>first;d-=DAY){
    if(dates.get(dayOf(d))===d+DAY)continue;
    if(gaps.at(-1)?.start===d+DAY)gaps.at(-1).start=d;
    else gaps.push({start:d,end:d+DAY});
  }
  if(gaps.length) {
    const slot=Number(await storage.get('sharingGap')||0)%gaps.length;
    await storage.put('sharingGap',(slot+1)%gaps.length);
    const {start,end}=gaps[slot];
    await collectSharing(env,Math.max(first,start),end);
  }
  await storage.put('sharingNext',now+30*minute);
}
