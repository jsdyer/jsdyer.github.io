// Same classified observations as the six daily behaviour studies. No new
// analytics requests, page events, client identifiers or arbitrary URLs.
import {automatic,DAY,dayOf,FIRST,omit} from './history.mjs';
import {unpack} from './collector.mjs';
import {makeHttpCases} from './http-cases.mjs';
import {sequences} from './sequences.mjs';
import {directories} from './directory-reference.mjs';
import {browserTools} from './inventory.mjs';

export const studyFamilies=new Set([...automatic,'KeenableBot','SemrushBot']);
// DuckAssistBot stays in the existing DuckDuckGo family for continuity.
export const ownerOnlyFamilies=Object.freeze([
  'SERankingBacklinksBot','ExaSearchBot','Baiduspider-render','Baiduspider',
  'SeltzSitemapFetcher','SofyaBot','Reflectionbot','PetalBot','YandexBot',
  'MJ12bot','AhrefsBot','YouBot','GoogleOther','ChatGPT-User',
  'meta-webindexer','meta-externalagent'
]);
const ownerFamilies=new Set([...studyFamilies,...ownerOnlyFamilies]);
const roots=new Set(['flightweather','gamblingregulatorwatch','lakeprofiles','importtrail','lightkeeper','planetpapers']);
const firstDay='2026-12-25';
const reviewed=new Map(Object.entries({
  "2026-12-25-shapbot": "911d7dc59959849c641254ccfad7aa5283271185596e572dd712b274ddd1793a",
  "2026-12-26-perplexitybot": "b8203fffc40072a0eb4ad36685ee027edcd8bfc389b011aceb628211b227bb96",
  "2026-12-26-riverbot": "febfe543ef84b89c2423384e9936ce36fb63774ecfa91fba6258a7ef3c5b16f7",
  "2026-12-26-planet-papers": "4d08e32182989c4aae5edd775b2d1f692e2bb161f656c87fcb999ceed5b0718a",
  "2026-12-26-meta-webindexer": "34ac2ce3dbc86412dd9d9d862bca6be6b62e5ef6fb45e2d834165bcff6ae38d9",
  "2026-12-26-seranking": "bf724a29563c834ec84a4edb265b8ae89f2219b841a50079aa4151e635b1ca4b",
  "2026-12-26-baiduspider": "a9e6669ec51a8105f62c527b575b98563220a4a5024f66d8b982ee227804e597",
  "2026-12-26-seranking-errors": "9f84961c08d94d582ddb8110ca57af1108f9f61b6b74cb15a54ecbf9435f4ea4",
  "2026-12-26-mj12bot": "4eb7c2983294c5d98042a83d29d1a5fe4902eeae44fb0b9201ad96ed76dd585a",
  "2026-12-26-ahrefsbot": "07d1de0e25b9128e04289562d0664f1b150907bc193b0bf7707cda8e22a94007",
  "2026-12-26-keenable-redirects": "11ed66391e32c028c99e04917768a972e22118baeab321aff0b8ebfaac208faf",
  "2026-12-28-airport-gap": "0cc8a613aa7cc299f02eea2b584195f0d04cf9b768d7b591426f0c6b3547afcc",
  "2026-12-27-ix-ledger": "061631071a6a4652351450c1a412fce9e2ce93afb68f5b3a29b0d79df4f567b9",
  "2026-12-28-sitemap-clock": "5ec9a9a9a240abc3c04802dd32680c3924bf0f14d5477cf5bd3469eec6ad7d66",
  "2026-12-27-browser-tasks": "0f64979ac326c4f3203ff32f29c69ee4376d6ed39591c0e5578cba4daad849a1"
}));

// Stop accumulating as soon as ten different records are established. Collisions
// in these small numeric buckets can only make a match harder. Never store slugs.
function slot(path) {
  let value=0;
  for(let i=0;i<path.length;i++)value=(value*31+path.charCodeAt(i))&65535;
  return value;
}

export function watchPath(data,family,minute,tool,path,index,count) {
  if(!roots.has(tool))return;
  const home=path==='/'+tool+'/';
  if(!home && index===undefined &&
    !/^\/(?:planetpapers|lightkeeper)\/records\/[a-z0-9_-]{1,160}\/$/i.test(path) &&
    !/^\/importtrail\/records\/hs-\d{6}\/$/.test(path))return;
  const group=data.blocks[tool]??={};
  const block=group[Math.floor(minute/15)]??={};
  const cell=block[family]??={root:0,records:0,slots:[]};
  if(home)cell.root+=count;
  else {
    cell.records+=count;
    if(cell.slots.length<10) {
      const code=index??slot(path);
      if(!cell.slots.includes(code))cell.slots.push(code);
    }
  }
}

function entry(kind,family,tool,volume,metric,other=null) {
  return {kind,family,other,tool,volume,metric};
}

function coverage(signals,family,tool,rows,checkOutside=false,original=true) {
  const ref=directories().get(tool);
  if(!ref)return;
  const n=Object.keys(rows).length;
  if(n<10)return;
  let listed=0,mb=0;
  for(const id of Object.keys(rows)) {
    if(ref.listed.has(Number(id)))listed++;
    if(Number(id)<594)mb++;
  }
  if(checkOutside&&n>=100&&listed===0&&n<=ref.paths.size-ref.listed.size)
    signals.push(entry('outside',family,tool,n,Math.floor(n*10/(ref.paths.size-ref.listed.size))*10));
  if(!original)return;
  // Use integer arithmetic for thresholds and 10 percentage point bands.
  function check(kind,a,total,min) {
    const other=ref.paths.size-total,b=n-a;
    if(a*100>=total*min && b*100<=other*5) {
      const band=Math.floor(10*(a*other-b*total)/(total*other))*10;
      signals.push(entry(kind,family,tool,n,band));
    }
  }
  check('sitemap',listed,ref.listed.size,90);
  if(tool==='lakeprofiles')check('boundary',mb,594,80);
}

function cadence(signals,family,minutes) {
  const times=Object.keys(minutes).map(Number).sort((a,b)=>a-b);
  if(times.length<10)return;
  const gaps=times.slice(1).map((t,i)=>t-times[i]).sort((a,b)=>a-b);
  const mid=(gaps[Math.floor((gaps.length-1)/2)]+gaps[Math.floor(gaps.length/2)])/2;
  if(mid<5)return;
  const close=gaps.filter(n=>Math.abs(n-mid)<=Math.max(2,mid/10)).length;
  if(3*close>=2*gaps.length)signals.push(entry('rhythm',family,null,times.length,Math.round(mid)));
}

function contrasts(best,blocks,known) {
  for(const [tool,quarters] of Object.entries(blocks)) {
    if(!roots.has(tool))continue;
    for(const block of Object.values(quarters)) {
      const names=Object.keys(block).filter(f=>known.has(f));
      for(const family of names) {
        const a=block[family], x=a.root+a.records;
        if(x<50||a.root*10<x*9)continue;
        for(const other of names) {
          const b=block[other], y=b.root+b.records;
          if(other===family||y<50||b.root*10>y*6||(b.distinct??b.slots.length)<10)continue;
          const key=[tool,family,other].join('/');
          if((best.get(key)?.volume??0)>=x+y)continue;
          best.set(key,entry('split',family,tool,x+y,Math.floor(10*(a.root*y-b.root*x)/(x*y))*10,other));
        }
      }
    }
  }
}

// Classify only recognized declarations, including failed requests and HEADs.
// The raw path is used here in memory only. Arrays compress well, including
// idle minutes. The per-name denominator includes unclassified file types.
const publicRhythms=new Set([...studyFamilies,'meta-webindexer','SERankingBacklinksBot',
  'Baiduspider','Baiduspider-render']);
const publicSequences=new Set([...publicRhythms,'MJ12bot','AhrefsBot']);
const minute=60000;
export function watchMinute(pulse,family,at,path,count) {
  if(!ownerFamilies.has(family))return;
  const series=pulse.minutes[family]??=Array(1440).fill(0);
  series[at]+=count;
  if(family!=='Baiduspider'&&family!=='Baiduspider-render')return;
  const types=pulse.files[family]??={total:0,pages:0,json:0,scripts:0};
  types.total+=count;
  const p=path.split(/[?#]/,1)[0].toLowerCase();
  if(p.endsWith('/')||p.endsWith('.html'))types.pages+=count;
  else if(p.endsWith('.json'))types.json+=count;
  else if(p.endsWith('.js')||p.endsWith('.mjs'))types.scripts+=count;
}

function timing(signals,family,series,today) {
  // Ignore leading and trailing silence. The two gaps must have an observed
  // request on both sides and a substantial active run in between.
  let active=0,last=-1;
  const gaps=[];
  for(let i=0;i<series.length;i++)if(series[i]>0) {
    const length=i-last-1;
    if(last>=0&&length>=45&&length<=120&&active>=30)gaps.push({length,active,end:i});
    last=i;
    active++;
  }
  if(last<today)return;
  if(active>=720 && active*100>=99*series.length)
    signals.push(entry('continuous',family,null,active,series.length));
  for(const a of gaps)for(const b of gaps) {
    if(b.end>=today && b.active-a.active>=30 && active-b.active>=30 &&
       Math.abs(a.length-b.length)<=5) {
      signals.push(entry('pauses',family,null,a.length,b.length));
      return;
    }
  }
}

function rhythms(signals,known,record,through,prior) {
  const {pulse,day}=record;
  if(!pulse)return false;
  const start=Date.parse(day);
  // Only use fully covered minutes. A previous date contributes only its
  // contiguous, sealed tail, never an unobserved interval across midnight.
  const end=Math.floor((through-start)/minute);
  const from=Math.ceil((pulse.since-start)/minute);
  const join=pulse.since===start && end<1440 && prior?.pulse &&
    Date.parse(prior.day)===start-DAY && !prior.pending?.length &&
    prior.through===start && prior.pulse.since>=start-DAY && prior.pulse.since<start;
  const tail=join?Math.min(1440-end,Math.floor((start-prior.pulse.since)/minute)):0;
  for(const [family,values] of Object.entries(pulse.minutes)) {
    if(!known.has(family))continue;
    const previous=tail && prior.pulse.minutes[family];
    const series=previous?previous.slice(-tail):Array(tail).fill(0);
    timing(signals,family,series.concat(values.slice(from,end)),tail);
  }
  const a=pulse.files.Baiduspider,b=pulse.files['Baiduspider-render'];
  if(a?.total>=20 && b?.total>=20 && a.pages*5>=a.total*4 &&
      (b.json+b.scripts)*5>=b.total*4) {
    const band=Math.floor(10*(a.pages*b.total-b.pages*a.total)/(a.total*b.total))*10;
    signals.push(entry('render','Baiduspider',null,a.total+b.total,band,'Baiduspider-render'));
  }
  return !!(tail && prior.sampled);
}

export const publicWatches=new Set([...publicSequences,'SeltzSitemapFetcher']);
const watchStart='2026-12-28';

// Find the longest consecutive series within a single UTC day. At most
// three whole-minute cadences can fit a gap. Keep all candidates to avoid
// accumulating drift or discarding a valid cadence at a rounding tie.
function clockSeries(passes) {
  let active=new Map(),best=null;
  for(let i=1;i<passes.length;i++) {
    const gap=passes[i][0]-passes[i-1][0],next=new Map();
    for(let min=Math.max(5,Math.ceil((gap-60)/60));min<=Math.min(720,Math.floor((gap+60)/60));min++){
      const last=active.get(min);
      const run={min,n:(last?.n??1)+1,error:(last?.error??0)+Math.abs(gap-min*60)};
      next.set(min,run);
      if(run.n>=3&&(!best||run.n>best.n||run.n===best.n&&run.error<best.error))best=run;
    }
    active=next;
  }
  return best;
}

function watchSignals(signals,record,known,through) {
  const watch=record.watch,seq=record.sequence;
  if(seq?.through===through) {
    const allowed=known===studyFamilies?publicWatches:known;
    for(const [family,state] of Object.entries(seq.names)) {
      if(!allowed.has(family))continue;
      const run=clockSeries(state.passes??[]);
      if(run)signals.push(entry('clock',family,null,run.n,run.min));
    }
  }
  if(!watch)return;
  const {checks,tasks}=watch;
  if(tasks>=10000&&tasks<=checks&&tasks*5>=2*checks)
    signals.push(entry('self','CoolCode checks',null,tasks,Math.floor(tasks*10/checks)*10));
  for(const [family,data] of Object.entries(watch.names)) {
    if(!known.has(family))continue;
    for(const [tool,n] of Object.entries(data.tools)) {
      if(n<1000||n*5<4*data.requests||n>data.requests||!browserTools.has(tool)||omit.has(tool))continue;
      // Apply the same small-complement safeguard as the public HTTP table.
      if(known===studyFamilies && data.requests>n && data.requests-n<10)continue;
      signals.push(entry('focus',family,tool,n,Math.floor(n*10/data.requests)*10));
    }
  }
}

export function detect(record,supplement=null,prior=null) {
  return detectFor(studyFamilies,record,supplement,prior);
}

function detectFor(known,record,supplement,prior=null) {
  const {day,bots,patterns}=record;
  const signals=[], best=new Map();
  const rules={};
  // A supplement can only fill older disjoint windows on the launch dates.
  // It never changes the closed behaviour data or reweights counts.
  const extra=supplement && supplement.day===day && supplement.until<=(patterns?.since??Date.parse(day)+DAY);
  for(const data of [extra?supplement:null,patterns]) {
    if(!data)continue;
    for(const [family,times] of Object.entries(data.rules))
      if(known.has(family))Object.assign(rules[family]??={},times);
    contrasts(best,data.blocks,known);
  }
  for(const [family,bot] of Object.entries(bots)) {
    const original=known.has(family);
    const outside=day>=watchStart&&(known===studyFamilies?publicWatches:known).has(family);
    if(!original&&!outside)continue;
    for(const [tool,rows] of Object.entries(bot.directories))coverage(signals,family,tool,rows,outside,original);
  }
  for(const [family,minutes] of Object.entries(rules))cadence(signals,family,minutes);
  const through=record.pending?.[0]?.[0]??record.through??Date.parse(day)+DAY;
  const sampledBefore=rhythms(signals,known===studyFamilies?publicRhythms:known,record,through,prior);
  const extraChecks=sequences(record,prior,known===studyFamilies?publicSequences:known,through);
  if(day>=watchStart)watchSignals(signals,record,known,through);
  signals.push(...best.values(),...extraChecks);
  signals.sort((a,b)=>a.kind.localeCompare(b.kind)||a.family.localeCompare(b.family)||
    (a.tool??'').localeCompare(b.tool??'')||(a.other??'').localeCompare(b.other??''));
  return {day,sampled:!!record.sampled||sampledBefore||!!(extraChecks.length&&prior?.sampled),
    partial:!!record.partial||!!(record.watch&&record.watch.since!==Date.parse(day))||patterns?.since!==Date.parse(day)||record.pulse?.since!==Date.parse(day)||
      !!(record.sequence&&record.sequence.since!==Date.parse(day)),signals};
}

// A match is a test of the day so far. Its observation times are checkpoint
// boundaries, never the times of individual requests. A later sample can
// break a match and a subsequent one can restore it under the same key.
const identity=hit=>[hit.kind,hit.family,hit.other,hit.tool].join('/');
function ownerSignals(matches,previous,through) {
  const older=new Map((previous?.signals??[]).map(hit=>[identity(hit),hit]));
  const signals=matches.map(hit=>{
    const key=identity(hit), firstSeen=older.get(key)?.firstSeen??through;
    older.delete(key);
    return {...hit,firstSeen,lastSeen:through,active:true};
  });
  for(const {kind,family,tool,volume,metric,other,firstSeen,lastSeen} of older.values())
    signals.push({...entry(kind,family,tool,volume,metric,other),firstSeen,lastSeen,active:false});
  return signals;
}

// Follow the same backfill horizon as the private behaviour studies. Retry
// interrupted projections independently of ingestion and the public archive.
export async function archiveOwnerPatterns(db,now) {
  const {results}=await db.prepare(`SELECT b.day,b.captured_ms,b.packed,b.published IS NOT NULL AS closed,
      p.supplement,s.captured_ms AS prior_ms,s.summary,y.packed AS previous_day
    FROM edge_behaviour_days b
    LEFT JOIN edge_pattern_private s ON s.day=b.day
    LEFT JOIN edge_behaviour_days y ON y.day=date(b.day,'-1 day') AND y.published IS NOT NULL
    LEFT JOIN edge_pattern_days p ON p.day=b.day
    WHERE b.day BETWEEN ? AND ? AND (s.day IS NULL OR s.captured_ms<b.captured_ms)
    ORDER BY b.day DESC LIMIT 3`).bind(dayOf(now-8*DAY),dayOf(now)).all();
  for(const row of results) {
    const {day,captured_ms:captured,packed,prior_ms,supplement}=row;
    const record=await unpack(packed),start=Date.parse(day),closed=!!row.closed;
    const through=closed?start+DAY:record.pending?.[0]?.[0]??record.through;
    const prior=row.summary?JSON.parse(row.summary):null;
    // Splitting a saturated page can leave the coverage boundary unchanged.
    if(!closed && through===(prior?.through??Math.max(start,Date.parse(FIRST))))continue;
    if(record.day!==day || !Number.isSafeInteger(through) || through<=start ||
       through>Math.min(start+DAY,captured) || closed!==(through===start+DAY) ||
       (closed && (record.pending?.length || (record.through??through)!==through)) ||
       (prior && (prior.day!==day || prior.through>=through)))
      throw Error('Invalid owner pattern checkpoint');
    const previous=row.previous_day && record.pulse?.since===start?await unpack(row.previous_day):null;
    const result=detectFor(ownerFamilies,record,supplement?JSON.parse(supplement):null,previous);
    const summary={day,through,captured,sampled:result.sampled,partial:!closed||result.partial,closed,
      signals:ownerSignals(result.signals,prior,through)};
    const httpCases=makeHttpCases(record,through,publicWatches);
    if(httpCases.length)summary.httpCases=httpCases;
    await db.prepare(`INSERT INTO edge_pattern_private(day,captured_ms,summary) VALUES(?,?,?)
      ON CONFLICT(day) DO UPDATE SET captured_ms=excluded.captured_ms,summary=excluded.summary
      WHERE edge_pattern_private.captured_ms=? AND edge_pattern_private.captured_ms<excluded.captured_ms`)
      .bind(day,captured,JSON.stringify(summary),prior_ms).run();
  }
}

// Read sealed records only. One indexed check per hour. Resume the oldest
// missing days even after an extended outage, with no expiry on the DB rows.
export async function archivePatterns(db,storage,now) {
  const key='pattern-scan-v1';
  if(await storage.get(key)>now)return;
  const {results}=await db.prepare(`SELECT b.day,b.packed,p.supplement,y.packed AS previous_day
    FROM edge_behaviour_days b
    LEFT JOIN edge_behaviour_days y ON y.day=date(b.day,'-1 day') AND y.published IS NOT NULL
    LEFT JOIN edge_pattern_days p ON p.day=b.day
    WHERE b.published IS NOT NULL AND p.published IS NULL AND b.day<?
    ORDER BY b.day LIMIT 2`).bind(dayOf(now)).all();
  for(const {day,packed,supplement,previous_day} of results) {
    const record=await unpack(packed);
    if(record.day!==day||record.pending?.length)throw Error('Invalid day');
    const prior=previous_day && record.sequence?.since===Date.parse(day)?await unpack(previous_day):null;
    const row=detect(record,supplement?JSON.parse(supplement):null,prior);
    await db.prepare(`INSERT INTO edge_pattern_days(day,published) VALUES(?,?)
      ON CONFLICT(day) DO UPDATE SET published=excluded.published
      WHERE edge_pattern_days.published IS NULL`).bind(day,JSON.stringify(row)).run();
  }
  await storage.put(key,now+(results.length===2?60000:3600000));
}

export async function publicPatterns(db,now) {
  const latest=dayOf(now-2*DAY);
  const {results}=await db.prepare(`SELECT day,published FROM edge_pattern_days
    WHERE published IS NOT NULL AND day BETWEEN ? AND ? ORDER BY day`)
    .bind(dayOf(now-61*DAY),latest).all();
  const days=results.map(({day,published})=>{
    const row=JSON.parse(published);
    if(row.day!==day||day>latest||day<firstDay)throw Error('Invalid release date');
    return row;
  });
  const cases=[];
  for(const [id,digest] of reviewed) {
    const day=id.slice(0,10);
    if(day>latest)continue;
    const row=await db.prepare('SELECT reviewed FROM edge_pattern_cases WHERE id=? AND day=?')
      .bind(id,day).first();
    if(!row?.reviewed||row.reviewed.length>100000)continue;
    const bytes=await crypto.subtle.digest('SHA-256',new TextEncoder().encode(row.reviewed));
    if(Array.from(new Uint8Array(bytes),b=>b.toString(16).padStart(2,'0')).join('')!==digest)continue;
    const data=JSON.parse(row.reviewed);
    if(data.day===day && data.id===id)cases.push(data);
  }
  return {version:1,days,cases};
}
