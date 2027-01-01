import {releaseTimeGrid} from './time-grid.mjs';
import {advanceSweeps,releaseSweeps} from './sweeps.mjs';
import {advanceProbes,FIRST_PROBE_DAY,releaseProbes} from './probes.mjs';
import {refreshBrowser} from './browser.mjs';
import {feeds,signalQuery,reduceSignal,publishSignals} from './signals.mjs';
import {advance, release, FIRST, DAY, iso, dayOf} from './history.mjs';

// Analytics SQL runs under the Worker binding with no credential. The
// additional fields are available only through the zone GraphQL dataset.
const sql = `SELECT clientRequestPath, userAgent, edgeResponseStatus, sampleInterval,
 COUNT(*) AS requests, SUM(edgeResponseBytes) AS bytes FROM events.httpRequests
 WHERE timestamp >= $start AND timestamp < $end AND requestSource = 'eyeball'
 AND clientRequestHttpHost IN ('coolcode.ca','www.coolcode.ca')
 GROUP BY clientRequestPath, userAgent, edgeResponseStatus, sampleInterval LIMIT 5000`;
export const trafficQuery = `query Traffic($zone:String!, $start:Time!, $end:Time!) {
 viewer { zones(filter:{zoneTag:$zone}) { httpRequestsAdaptiveGroups(limit:5000,
 filter:{datetime_geq:$start,datetime_lt:$end,requestSource:"eyeball",clientRequestHTTPHost_in:["coolcode.ca","www.coolcode.ca"]}) {
 count dimensions{datetimeMinute clientRequestPath userAgent edgeResponseStatus clientRequestHTTPMethodName cacheStatus clientCountryName}
 avg{sampleInterval} sum{edgeResponseBytes} } } } }`;

// Only the private HTTP-day archive needs this cross-tab. Behaviour and
// experiment feeds keep their existing query and independent coverage.
const searchQuery=trafficQuery.replace('dimensions{datetimeMinute ','dimensions{verifiedBotCategory datetimeMinute ');
export async function analytics(env,from,end,full) {
  const params={start:iso(from),end:iso(end)};
  if(!full) return (await env.ANALYTICS_SQL.query({query:sql,params})).data;
  const read=query=>zoneRows(env,params,query,'httpRequestsAdaptiveGroups');
  const basic=trafficQuery.replace('datetimeMinute ','');
  try {
    const rows=await read(searchQuery);
    // An empty rich result is a real zero. An empty fallback is unavailable.
    if(!rows.length)Object.defineProperty(rows,'verifiedGrouping',{value:true});
    return rows;
  } catch (error) {
    if(!['fields','permission'].includes(error.message))throw error;
    if(error.minuteUnavailable)return read(basic);
  }
  try {
    return await read(trafficQuery);
  } catch (error) {
    // If the optional time grouping disappears, preserve the original totals.
    if(!['fields','permission'].includes(error.message))throw error;
    return read(basic);
  }
}
export async function zoneRows(env,params,query,dataset) {
  const credential=env.ZONE_ANALYTICS_TOKEN.trim().replace(/^Bearer +/i,'');
  if(!credential || /[^!-~]/.test(credential)) throw Error('format');
  const response=await fetch('https://api.cloudflare.com/client/v4/graphql',{
    method:'POST',redirect:'manual',headers:{'Content-Type':'application/json','User-Agent':'CoolCode-HTTP-history/1.0',
      Authorization:'Bearer '+credential},
    body:JSON.stringify({query,variables:{...params,zone:env.ZONE}})
  });
  if(!response.ok) throw new Error('http_'+response.status);
  const data=await response.json().catch(()=>{throw Error('non_json');});
  const rows=data?.data?.viewer?.zones?.[0]?.[dataset];
  if(data.errors?.length || !Array.isArray(rows)) {
    const reason=String(data.errors?.[0]?.message||'');
    const error=Error(/permission|access|auth|denied/i.test(reason)?'permission':
      /time.*range|older than|duration/i.test(reason)?'range':
      /limit|quota/i.test(reason)?'quota':/unknown|invalid|argument|field/i.test(reason)?'fields':'provider');
    if(/datetimeMinute/i.test(reason))error.minuteUnavailable=true;
    throw error;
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

const saveDay=`INSERT INTO edge_days (day,until_ms,limited,packed,published,summary) VALUES (?,?,?,?,?,?)
 ON CONFLICT(day) DO UPDATE SET until_ms=excluded.until_ms, limited=excluded.limited,
 packed=excluded.packed, published=excluded.published, summary=excluded.summary
 WHERE (edge_days.until_ms=? AND edge_days.limited=? AND edge_days.packed=?)
 AND (edge_days.until_ms<excluded.until_ms OR (edge_days.limited=1 AND excluded.limited=0))`;
const checkpoint=`INSERT INTO edge_repairs (day,until_ms,packed) VALUES (?,?,?)
 ON CONFLICT(day) DO UPDATE SET until_ms=excluded.until_ms, packed=excluded.packed
 WHERE edge_repairs.until_ms<excluded.until_ms`;

// Cumulative request counts at known full-minute boundaries. This also
// resumes a pre-upgrade day from its existing hourly sums. Never estimate
// a fraction of a time bucket when aligning the browser and HTTP reports.
function requestCuts(previous) {
  if(previous?.requestCuts)return previous.requestCuts;
  const points=[];
  if(!previous)return points;
  const through=Date.parse(previous.until)-Date.parse(previous.day);
  let requests=0;
  for(const hour of previous.hours) {
    requests+=hour.requests;
    const elapsed=Math.min(through,(Number(hour.hour)+1)*3600000);
    if(elapsed%60000===0)points.push([elapsed/60000,requests]);
  }
  return points;
}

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
  const previous=base?await unpack(base.packed):null;
  const cuts=requestCuts(previous);
  const labels=full?[]:null;
  const r=advance(previous,from,until,rows,!full,labels);
  if(full) {
    if(key>=FIRST_PROBE_DAY) {
      try { r.probes=advanceProbes(r.probes,from,until,rows,labels); }
      catch {
        // Leave the old cursor behind. The next valid slice will skip the
        // incomplete slot without discarding earlier complete observations.
        console.warn('Request pattern timing unavailable for this interval.');
      }
    }
    try {
      if(rows.some(row=>!row.dimensions.datetimeMinute))throw Error('No minute');
      r.sweepState=advanceSweeps(r.sweepState,from,until,rows,labels);
    } catch {
      // Never carry an unfinished window across a gap or let the
      // optional detector interfere with service and traffic reports.
      if(r.sweepState) {
        r.sweepState.partial=true;
        r.sweepState.active=[];
        r.sweepState.pending=null;
        r.sweepState.pendingImpact=null;
      }
      console.warn('Crawler run detection unavailable for this interval.');
    }
  } else if(r.sweepState) {
    r.sweepState.partial=true;
    r.sweepState.active=[];
    r.sweepState.pending=null;
    r.sweepState.pendingImpact=null;
  }
  if(until%60000===0)cuts.push([(until-Date.parse(key))/60000,r.requests]);
  // Keep private checkpoints self-contained for both repairs and retries.
  r.requestCuts=cuts;
  if(repair && until>=current.until_ms) {
    // A checkpoint can predate a successful secondary query.
    const latest=await unpack(current.packed);
    if(latest.browser)r.browser=latest.browser;
    for(const feed of feeds) {
      if(latest[feed])r[feed]=latest[feed];
      else delete r[feed];
    }
  }
  if(!repair||until>=current.until_ms) {
    try { await refreshBrowser(env,r); }
    catch { console.warn('Private browser summary unavailable. Keeping the previous reading.'); }
  }
  const packed=await pack(r);
  if(repair && until<current.until_ms){
    await db.prepare(checkpoint).bind(key,until,packed).run();
    return true;
  }
  const done=until===Date.parse(key)+DAY;
  const changes=[];
  if(!full && current && !current.limited)
    changes.push(db.prepare(checkpoint).bind(key,current.until_ms,current.packed));
  // Save in the same row so a long comparison never has to download or
  // decompress an entire year of file, crawler and security breakdowns.
  const summary=JSON.stringify({until,requests:r.requests,sampled:r.sampled,cuts});
  changes.push(db.prepare(saveDay).bind(key,until,+r.limited,packed,done?JSON.stringify(publishSignals(r,release(r))):null,summary,
    current?.until_ms??0,current?.limited??0,current?.packed??null));
  const timeGrid=done?releaseTimeGrid(r):undefined;
  if(done && (r.sweepState || r.probes?.slots?.length || timeGrid)) {
    // A single companion write on UTC close, guarded by the same winning
    // report as the main cursor. The working occupancy maps are not public.
    const state=r.sweepState;
    let probes;
    try { probes=releaseProbes(r.probes); }
    catch { console.warn('Request pattern release unavailable for this date.'); }
    const out=JSON.stringify({day:key,partial:!state||state.partial||state.until!==until,
      sampled:!!state?.sampled,best:releaseSweeps(state,release(r)),probes,timeGrid});
    changes.push(db.prepare(`INSERT INTO edge_trails(day,runs)
      SELECT day,? FROM edge_days WHERE day=? AND until_ms=? AND packed=?
      ON CONFLICT(day) DO UPDATE SET runs=CASE WHEN json_type(edge_trails.runs,'$.workerStudy')='object'
        THEN json_set(excluded.runs,'$.workerStudy',json_extract(edge_trails.runs,'$.workerStudy'))
        ELSE excluded.runs END`).bind(out,key,until,packed));
  }
  if(repair)changes.push(db.prepare(`DELETE FROM edge_repairs WHERE day=? AND
    EXISTS(SELECT 1 FROM edge_days WHERE day=? AND limited=0)`).bind(key,key));
  await db.batch(changes);
  return until<due || repair;
}

// Closing HTTP collection seals its cursor even if the independent browser
// query failed. Recheck one closed day at a time without reopening traffic,
// resending public data, or overwriting a concurrent feed update.
export async function recoverBrowser(env,storage,now=Date.now()) {
  if(!env.ANALYTICS_SQL?.query)return;
  const key='browser-close-v1',minute=60000,today=now-now%DAY;
  const state=await storage.get(key);
  if(state?.next>now || now<today+15*minute)return;
  const checks={};
  let attempted=false,failed=false;
  for(let ago=1;ago<=7;ago++) {
    const start=today-ago*DAY,end=start+DAY,day=dayOf(start);
    if(end<=Date.parse(FIRST))break;
    const previous=state?.checks?.[day];
    if(previous===0 || previous>now) {checks[day]=previous;continue;}
    if(attempted) {checks[day]=now+10*minute;continue;}
    attempted=true;
    try {
      const row=await env.ARCHIVE.prepare('SELECT packed FROM edge_days WHERE day=? AND until_ms=?')
        .bind(day,end).first();
      if(!row) {checks[day]=now+60*minute;continue;}
      const r=await unpack(row.packed);
      if(r.day!==day||Date.parse(r.from)!==Math.max(start,Date.parse(FIRST))||Date.parse(r.until)!==end)
        throw Error('Invalid HTTP boundary');
      if(r.browser?.until!==r.until) {
        await refreshBrowser(env,r,true);
        if(r.browser?.until!==r.until)throw Error('Invalid browser boundary');
        const update=await env.ARCHIVE.prepare('UPDATE edge_days SET packed=? WHERE day=? AND until_ms=? AND packed=?')
          .bind(await pack(r),day,end,row.packed).run();
        if((update.meta?.changes??update.changes)!==1) {checks[day]=now+10*minute;continue;}
      }
      checks[day]=0;
    } catch {
      checks[day]=now+60*minute;
      failed=true;
    }
  }
  const next=Math.min(today+DAY+15*minute,...Object.values(checks).filter(Boolean));
  await storage.put(key,{next,checks});
  if(failed)throw Error('Closed browser summary deferred');
}

export async function publicHistory(db,now) {
  // Wait a full day after midnight UTC. Only read the pre-redacted projections.
  const {results}=await db.prepare(`SELECT published FROM edge_days
    WHERE day BETWEEN ? AND ? AND published IS NOT NULL ORDER BY day`)
    .bind(dayOf(now-61*DAY),dayOf(now-2*DAY)).all();
  const days=results.map(row=>JSON.parse(row.published));
  return {start:FIRST.slice(0,10),through:days.at(-1)?.day??null,days};
}

async function observations(env,feed,start,end) {
  const {query,dataset}=signalQuery(feed);
  return zoneRows(env,{start:iso(start),end:iso(end)},query,dataset);
}

// Independent cursors prevent a rejected field or a slow security feed
// from interrupting HTTP totals. Only change secondary data in this step.
export async function observe(env,now=Date.now(),source=observations) {
  if(!env.ZONE_ANALYTICS_TOKEN)return;
  const db=env.ARCHIVE;
  const day=await db.prepare(`SELECT d.day,d.until_ms,d.packed FROM edge_days d
    LEFT JOIN edge_signal_state s ON d.day=s.day
    WHERE d.day>=? AND (s.through_ms IS NULL OR s.through_ms<d.until_ms)
    ORDER BY s.checked_ms ASC,d.day DESC LIMIT 1`).bind(dayOf(now-29*DAY)).first();
  if(!day)return;
  const r=await unpack(day.packed);
  let backlog=false,changed=false;
  const outcomes=await Promise.all(feeds.map(async feed=>{
    const start=Date.parse(r[feed]?.until??r.from);
    // Limit the first recovery page for the high-cardinality error feed.
    let end=Math.min(day.until_ms,start+(feed==='responses'?900000:3600000));
    if(start>=end)return 'ok';
    try {
      const {limit}=signalQuery(feed);
      for(;;) {
        const rows=await source(env,feed,start,end);
        if(rows.length<limit) {
          r[feed]=reduceSignal(feed,r[feed],iso(start),iso(end),rows);
          backlog ||= end<day.until_ms;
          changed=true;
          return end<day.until_ms?'catchup':'ok';
        }
        if(end-start<=1000)throw Error('cap');
        end=start+Math.max(1000,Math.floor((end-start)/2000)*1000);
      }
    } catch(e) {
      const why=/^(http_[1-5]\d\d|permission|fields|quota|range|format|cap)$/.test(e.message)?e.message:'unavailable';
      return feed+'_'+why;
    }
  }));
  const through=Math.min(...feeds.map(k=>Date.parse(r[k]?.until??r.from)));
  const packed=changed?await pack(r):day.packed;
  const published=day.until_ms===Date.parse(r.day)+DAY?JSON.stringify(publishSignals(r,release(r))):null;
  const status=[...new Set(outcomes.filter(x=>x!=='ok'))].join(',')||'ok';
  // Compare the complete old record inside the batch. A late observation
  // cannot overwrite a concurrently extended or repaired primary report.
  const statements=changed?[db.prepare(`UPDATE edge_days SET packed=?,published=?
    WHERE day=? AND until_ms=? AND packed=?`).bind(packed,published,r.day,day.until_ms,day.packed)]:[];
  statements.push(db.prepare(`INSERT OR REPLACE INTO edge_signal_state(day,through_ms,checked_ms,status)
    SELECT day,?,?,? FROM edge_days WHERE day=? AND until_ms=? AND packed=?`)
    .bind(through,now,status,r.day,day.until_ms,packed));
  await db.batch(statements);
  return backlog;
}
