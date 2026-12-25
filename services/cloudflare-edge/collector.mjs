import {advance, release, FIRST, DAY, iso, dayOf} from './history.mjs';

// Analytics SQL runs under the Worker binding with no credential. The
// additional fields are available only through the zone GraphQL dataset.
const sql = `SELECT clientRequestPath, userAgent, edgeResponseStatus, sampleInterval,
 COUNT(*) AS requests, SUM(edgeResponseBytes) AS bytes FROM events.httpRequests
 WHERE timestamp >= $start AND timestamp < $end AND requestSource = 'eyeball'
 AND clientRequestHttpHost IN ('coolcode.ca','www.coolcode.ca')
 GROUP BY clientRequestPath, userAgent, edgeResponseStatus, sampleInterval LIMIT 5000`;
const query = `query Traffic($zone:String!, $start:Time!, $end:Time!) {
 viewer { zones(filter:{zoneTag:$zone}) { httpRequestsAdaptiveGroups(limit:5000,
 filter:{datetime_geq:$start,datetime_lt:$end,requestSource:"eyeball",clientRequestHTTPHost_in:["coolcode.ca","www.coolcode.ca"]}) {
 count dimensions{clientRequestPath userAgent edgeResponseStatus clientRequestHTTPMethodName cacheStatus clientCountryName}
 avg{sampleInterval} sum{edgeResponseBytes} } } } }`;

export async function analytics(env,from,end,full) {
  const params={start:iso(from),end:iso(end)};
  if(!full) return (await env.ANALYTICS_SQL.query({query:sql,params})).data;
  const credential=env.ZONE_ANALYTICS_TOKEN.trim().replace(/^Bearer +/i,'');
  if(!credential || /[^!-~]/.test(credential)) throw Error('format');
  const response=await fetch('https://api.cloudflare.com/client/v4/graphql',{
    method:'POST',redirect:'manual',headers:{'Content-Type':'application/json','User-Agent':'CoolCode-HTTP-history/1.0',
      Authorization:'Bearer '+credential},
    body:JSON.stringify({query,variables:{...params,zone:env.ZONE}})
  });
  if(!response.ok) throw new Error('http_'+response.status);
  const data=await response.json().catch(()=>{throw Error('non_json');});
  const rows=data?.data?.viewer?.zones?.[0]?.httpRequestsAdaptiveGroups;
  if(data.errors?.length || !Array.isArray(rows)) {
    const reason=String(data.errors?.[0]?.message||'');
    throw Error(/permission|access|auth|denied/i.test(reason)?'permission':
      /time.*range|older than|duration/i.test(reason)?'range':
      /limit|quota/i.test(reason)?'quota':/unknown|invalid|argument|field/i.test(reason)?'fields':'provider');
  }
  return rows;
}

export async function pack(report) {
  const stream=new Response(JSON.stringify(report)).body.pipeThrough(new CompressionStream('gzip'));
  const bytes=new Uint8Array(await new Response(stream).arrayBuffer());
  if (bytes.toBase64) return bytes.toBase64();
  let s='';
  for(let i=0;i<bytes.length;i+=8192)s+=String.fromCharCode(...bytes.subarray(i,i+8192));
  return btoa(s);
}
export async function unpack(packed) {
  const bytes=Uint8Array.fromBase64?Uint8Array.fromBase64(packed):Uint8Array.from(atob(packed),c=>c.charCodeAt(0));
  return new Response(new Response(bytes).body.pipeThrough(new DecompressionStream('gzip'))).json();
}

const saveDay=`INSERT INTO edge_days (day,until_ms,limited,packed,published) VALUES (?,?,?,?,?)
 ON CONFLICT(day) DO UPDATE SET until_ms=excluded.until_ms, limited=excluded.limited,
 packed=excluded.packed, published=excluded.published
 WHERE (edge_days.until_ms=? AND edge_days.limited=?)
 AND (edge_days.until_ms<excluded.until_ms OR (edge_days.limited=1 AND excluded.limited=0))`;
const checkpoint=`INSERT INTO edge_repairs (day,until_ms,packed) VALUES (?,?,?)
 ON CONFLICT(day) DO UPDATE SET until_ms=excluded.until_ms, packed=excluded.packed
 WHERE edge_repairs.until_ms<excluded.until_ms`;

// Each UTC day has an exclusive high-water mark. Compare-and-swap the
// aggregate and its cursor together, so a late retry cannot double count.
export async function collect(env, now=Date.now(), source=analytics) {
  const db=env.ARCHIVE;
  const due=Math.floor((now-8*60000)/60000)*60000;
  const first=Math.max(Date.parse(FIRST), Date.parse(dayOf(due))-29*DAY);
  if(due<=first)return;
  const {results}=await db.prepare('SELECT day,until_ms,limited FROM edge_days WHERE day>=? ORDER BY day')
    .bind(dayOf(first)).all();
  let key,goal,repair=false;
  for(let start=Date.parse(dayOf(first));start<due;start+=DAY){
    const day=dayOf(start), limit=Math.min(start+DAY,due);
    const slot=results.find(x=>x.day===day);
    if(!slot || slot.until_ms<limit){key=day;goal=limit;break;}
  }
  // Rebuild any limited day from the original start (or its last rich
  // checkpoint) before replacing it. Never splice unlike breakdowns.
  const candidate=env.ZONE_ANALYTICS_TOKEN && results.find(x=>x.limited);
  if(candidate && (!key || Math.floor(now/60000)%3===0 || key===candidate.day && goal-candidate.until_ms<=180000)){
    repair=true;
    key=candidate.day;
    goal=Math.min(Date.parse(key)+DAY,due);
  }
  if(!key)return;
  const current=await db.prepare('SELECT * FROM edge_days WHERE day=?').bind(key).first();
  const base=repair?await db.prepare('SELECT * FROM edge_repairs WHERE day=?').bind(key).first():current;
  const from=base?.until_ms??Math.max(Date.parse(key),Date.parse(FIRST));
  if(from>=goal)return;
  let until=Math.min(goal, from+5*60000, (Math.floor(from/3600000)+1)*3600000);
  let full=!!env.ZONE_ANALYTICS_TOKEN && (repair||!current?.limited);
  let rows;
  for (;;) {
    try { rows=await source(env,from,until,full); }
    catch {
      if(!full || repair) throw Error('Archive input unavailable');
      console.warn('Zone query failed. Using the limited archive until the next successful repair.');
      full=false;
      continue;
    }
    if(!Array.isArray(rows))throw Error('Invalid analytics result');
    if(rows.length<5000)break;
    if(until-from<=1000)throw Error('Group cap within one second. No data committed.');
    until=from+Math.max(1000,Math.floor((until-from)/2000)*1000);
  }
  const r=advance(base?await unpack(base.packed):null,from,until,rows,!full);
  const packed=await pack(r);
  if(repair && until<current.until_ms){
    await db.prepare(checkpoint).bind(key,until,packed).run();
    return true;
  }
  const done=until===Date.parse(key)+DAY;
  const changes=[];
  if(!full && current && !current.limited)
    changes.push(db.prepare(checkpoint).bind(key,current.until_ms,current.packed));
  changes.push(db.prepare(saveDay).bind(key,until,+r.limited,packed,done?JSON.stringify(release(r)):null,
    current?.until_ms??0,current?.limited??0));
  if(repair)changes.push(db.prepare(`DELETE FROM edge_repairs WHERE day=? AND
    EXISTS(SELECT 1 FROM edge_days WHERE day=? AND limited=0)`).bind(key,key));
  await db.batch(changes);
  return until<due || repair;
}

export async function publicHistory(db,now) {
  // Wait a full day after midnight UTC. Only read the pre-redacted projections.
  const {results}=await db.prepare(`SELECT published FROM edge_days
    WHERE day BETWEEN ? AND ? AND published IS NOT NULL ORDER BY day`)
    .bind(dayOf(now-61*DAY),dayOf(now-2*DAY)).all();
  const days=results.map(row=>JSON.parse(row.published));
  return {start:FIRST.slice(0,10),through:days.at(-1)?.day??null,days};
}
