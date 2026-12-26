// Independent of the page counter. Only classified counters and public record
// ordinals survive a query. Unrecognised request strings never leave memory.
import {DAY,dayOf,iso,FIRST,omit} from './history.mjs';
import {pack,unpack,trafficQuery,zoneRows} from './collector.mjs';
import {identify} from './studies.mjs';
import {directories} from './directory-reference.mjs';

const minute=60000, hour=60*minute, first=Date.parse(FIRST);
const feedPaths=new Map([['/latest/feed.xml','latest'],['/news/feed.xml','news'],['/field-notes/feed.xml','notes']]);
const redirects=new Set([301,302,303,307,308]);
const reviewed='961ae95ea4a7c48cd6578a1c5424c1b7fe24f8c957e10c1b144250842a239f68';
const firstDay=dayOf(first);
const slug=/^[a-z0-9]+(?:-[a-z0-9]+)*$/;
const possibleTool=id=>typeof id==='string' && id.length<=80 && slug.test(id) && !omit.has(id);

function format(p,version) {
  if(/(?:\/|\.html?)$/i.test(p))return 'html';
  if(/\.(?:geojson|jsonl?)$/i.test(p))return 'json';
  if(/\.[ct]sv$/i.test(p))return 'csv';
  if(/\.(?:xml|rss|atom)$/i.test(p))return 'xml';
  if(version>=2 && /\.(?:pdf|docx?|xlsx?|pptx?|od[stp]|zip|gz|tgz|tar|bz2|xz|7z|zst|sqlite3?|db|parquet)$/i.test(p))return 'download';
  return 'other';
}

function add(bins,key,n) {
  bins[key]=(bins[key]??0)+n;
  if(!Number.isSafeInteger(bins[key]))throw Error('Bad behaviour total');
}

export function ingest(record,rows,from,end) {
  const zero=Date.parse(record.day), names=new Map();
  for(const {count:n,dimensions:d,avg,sum} of rows) {
    if(!(avg?.sampleInterval>=1))throw Error('Missing sample interval');
    if(avg.sampleInterval>1)record.sampled=true;
    if(!names.has(d.userAgent))names.set(d.userAgent,identify(d.userAgent));
    const family=names.get(d.userAgent);
    if(!family)continue;
    const p=d.clientRequestPath, stamp=Date.parse(d.datetimeMinute), code=d.edgeResponseStatus;
    const bytes=sum?.edgeResponseBytes, method=d.clientRequestHTTPMethodName;
    if(!Number.isSafeInteger(n)||n<1||!Number.isSafeInteger(bytes)||bytes<0||
        !Number.isFinite(stamp)||stamp%minute||stamp<zero||stamp>=zero+DAY||
        stamp+minute<=from||stamp>=end||typeof p!=='string'||typeof method!=='string'||
        !Number.isInteger(code)||code<0||code>599)throw Error('Invalid behaviour sample');
    const at=(stamp-zero)/minute;
    const bot=record.bots[family]??={requests:0,bytes:0,redirects:0,success:0,
      formats:{},directories:{},feeds:{},tools:{},status:{}};
    add(bot,'requests',n);
    add(bot,'bytes',bytes);
    add(bot.status,code,n);
    if(redirects.has(code))add(bot,'redirects',n);
    const feed=feedPaths.get(p);
    if(feed && (method==='GET'||method==='HEAD'))add(bot.feeds[feed]??={},at,n);
    if(method!=='GET'||code!==200)continue;
    add(bot,'success',n);
    add(bot.formats,format(p,record.version),n);
    const id=p.split('/',2)[1], dir=directories().get(id);
    const index=dir?.paths.get(p);
    if(index!==undefined) {
      const cells=bot.directories[id]??={};
      add(cells[index]??={},at,n);
    }
    // The only possible keys are from a validated, time-stamped catalogue.
    if(Object.hasOwn(record.additions,id) && stamp>=record.additions[id]) {
      const tool=bot.tools[id]??={requests:0};
      add(tool,'requests',n);
      if(p==='/'+id+'/')tool.at=Math.min(tool.at??1440,at);
    }
  }
}

const visible=n=>n===0 || n>=10;
function protect(n,total) {return visible(n)&&visible(total-n)?n:null;}
function partition(values,total) {
  const masked=values.map(n=>protect(n,total));
  // Several visible siblings together can reveal a withheld small remainder.
  if(!visible(total-masked.reduce((s,n)=>s+(n??0),0))) {
    const i=masked.findIndex(n=>n>=10);
    if(i>=0)masked[i]=null;
  }
  return masked;
}
function feedReport(bins) {
  const times=Object.keys(bins).map(Number).sort((a,b)=>a-b);
  const hours=Array(24).fill(0);
  let checks=0;
  for(const at of times) {
    checks+=bins[at];
    hours[Math.floor(at/60)]+=bins[at];
  }
  if(checks<10)return;
  const gaps=times.slice(1).map((t,i)=>t-times[i]).sort((a,b)=>a-b);
  const mid=Math.floor(gaps.length/2);
  const median=times.length<10?null:Math.round((gaps[mid]+gaps[Math.floor((gaps.length-1)/2)])/2);
  const report={checks,median,bins:partition(hours,checks)};
  // A regular ten-minute poll can leave no visible hour. Coarsen only
  // when no positive hourly cell is disclosed, so the charts cannot be
  // differenced to recover a hidden hourly count.
  if(!report.bins.some(n=>n>0)) {
    const coarse=Array(6).fill(0);
    hours.forEach((n,h)=>coarse[Math.floor(h/4)]+=n);
    const groups=partition(coarse,checks);
    if(groups.some(n=>n>0))report.groups=groups;
  }
  return report;
}
// One most recent UTC minute per exact ordinal. An absent archive date
// resets continuity, even if a much older row remains in the database.
function remember(record,previous) {
  const recent=structuredClone(previous?.recent??{});
  const zero=Date.parse(record.day)/minute;
  for(const [family,bot] of Object.entries(record.bots)) {
    const ref=recent[family]??={};
    for(const [id,cells] of Object.entries(bot.directories)) {
      const group=ref[id]??={};
      for(const [key,bins] of Object.entries(cells))
        group[key]=zero+Number(Object.keys(bins).at(-1));
    }
  }
  record.recent=recent;
}

function directoryReport(id,cells,old,recent,zero) {
  const distinct=Object.keys(cells).length;
  if(distinct<10)return;
  let listed=0, returning=0, hits=0;
  const gaps=[];
  for(const [index,bins] of Object.entries(cells)) {
    if(directories().get(id).listed.has(Number(index)))listed++;
    if(old?.[index])returning++;
    // Integer keys enumerate in ascending order. At most one gap per
    // record, so a single hot page cannot dominate the typical interval.
    const times=Object.keys(bins);
    const last=recent?.[index];
    if(last!=null)gaps.push(zero+Number(times[0])-last);
    else if(times.length>1)gaps.push(Number(times[1])-Number(times[0]));
    for(const n of Object.values(bins))hits+=n;
  }
  const l=protect(listed,distinct),u=protect(distinct-listed,distinct);
  const repeats=visible(hits-distinct)?hits-distinct:null;
  gaps.sort((a,b)=>a-b);
  const middle=Math.floor(gaps.length/2);
  const medianReturn=gaps.length<10?null:Math.round((gaps[middle]+gaps[Math.floor((gaps.length-1)/2)])/2);
  return {listed:l,unlisted:u,distinct,hits:repeats===null?null:hits,repeats,medianReturn,
    returning:old?protect(returning,distinct):null,
    gap:l===null||u===null?null:l===0 && u>=100};
}

export function project(record,yesterday) {
  const {day,sampled,partial}=record;
  const bots=[], races=[];
  const previous=!!yesterday && yesterday.day===dayOf(Date.parse(day)-DAY);
  for(const family of Object.keys(record.bots).sort()) {
    const bot=record.bots[family], {requests,bytes}=bot;
    if(requests<10)continue;
    const success=protect(bot.success,requests);
    const redirects=success!==null&&!visible(requests-success-bot.redirects)?null:protect(bot.redirects,requests);
    const out={family,requests,bytes,redirects,success,formats:{},directories:{},feeds:{}};
    // If an exact redirect total discloses a small remainder, publish
    // only a broad range when every possible remainder gives that range.
    if(requests>=1000 && success!==null && redirects===null && requests-success>=19) {
      const band=n=>Math.floor(10*n/requests);
      if(band(requests-success-9)===band(requests-success-1) &&
         band(requests-success-1)===band(bot.redirects))out.redirectBand=band(bot.redirects);
    }
    if(success!==null) {
      // Keep the original five buckets for any v1 checkpoint already
      // under way when downloads were separated from other assets.
      // If a second cell must be withheld, prefer an ancillary category.
      // Keep page vs structured data comparable wherever that is safe.
      const categories=record.version>=2
        ? ['other','download','xml','csv','json','html']
        : ['other','xml','csv','json','html'];
      partition(categories.map(key=>bot.formats[key]??0),success).forEach((n,i)=>{
        if(n!==null)out.formats[categories[i]]=n;
      });
    }
    for(const [key,cells] of Object.entries(bot.directories)) {
      const old=previous?(yesterday.bots[family]?.directories[key]??{}):null;
      const result=directoryReport(key,cells,old,previous?yesterday.recent?.[family]?.[key]:null,Date.parse(day)/minute);
      if(result)out.directories[key]=result;
    }
    for(const [key,bins] of Object.entries(bot.feeds)) {
      const result=feedReport(bins);
      if(result)out.feeds[key]=result;
    }
    for(const [tool,obs] of Object.entries(bot.tools)) {
      if(obs.requests<10 || obs.at===undefined || !possibleTool(tool))continue;
      const since=record.additions[tool];
      const minutes=(Date.parse(day)+obs.at*minute-since)/minute;
      if(minutes>=0)races.push({tool,since:iso(since),family,minutes});
    }
    bots.push(out);
  }
  return {day,sampled,partial,previous,bots,races};
}

async function liveCatalogue(tag) {
  const headers={'User-Agent':'CoolCodeCheck/1.0 (catalogue arrivals)'};
  if(tag)headers['If-None-Match']=tag;
  const res=await fetch('https://coolcode.ca/api/v1/tools.json',{headers,redirect:'manual'});
  if(res.status===304 && tag)return {tag};
  if(!res.ok)throw Error('Catalogue unavailable');
  const packet=await res.json();
  if(packet.schema!=='coolcode.catalogue.v1'||!Array.isArray(packet.tools)||
     !packet.count||packet.count!==packet.tools.length)throw Error('Incomplete catalogue');
  const ids=packet.tools.filter(t=>t.access==='browser' && possibleTool(t.id) &&
    t.url==='https://coolcode.ca/'+t.id+'/').map(t=>t.id);
  if(!ids.length)throw Error('Empty catalogue');
  return {ids,tag:res.headers.get('etag')};
}

// The first snapshot is a baseline. Only a new exact public tool root can
// join a race. A removed and re-added tool keeps its original timestamp.
async function checkCatalogue(db,now,state,read) {
  const {ids,tag}=await read(state.tag);
  if(ids) {
    const {results}=await db.prepare('SELECT additions FROM edge_catalogue_arrivals ORDER BY observed_ms').all();
    const known=new Set(results.flatMap(row=>JSON.parse(row.additions)));
    const added=[...new Set(ids.filter(id=>possibleTool(id)&&!known.has(id)))].sort();
    if(added.length)await db.prepare('INSERT INTO edge_catalogue_arrivals(observed_ms,additions) VALUES(?,?)')
      .bind(Math.floor(now/minute)*minute,JSON.stringify(added)).run();
  }
  state.tag=tag;
}

const metricsQuery=trafficQuery.replace(' cacheStatus clientCountryName','');
export async function capture(db,day,now,read) {
  const old=await db.prepare('SELECT packed,captured_ms,published FROM edge_behaviour_days WHERE day=?').bind(day).first();
  if(old?.published)return true;
  const start=Date.parse(day), end=start+DAY;
  let record;
  if(old) record=await unpack(old.packed);
  else {
    const {results}=await db.prepare('SELECT observed_ms,additions FROM edge_catalogue_arrivals WHERE observed_ms<? ORDER BY observed_ms').bind(end).all();
    const additions={};
    // Omit the original inventory so its release date is never fabricated.
    for(const {observed_ms,additions:items} of results.slice(1)) {
      for(const id of JSON.parse(items))if(possibleTool(id))additions[id]=observed_ms;
    }
    record={version:2,day,partial:start<first,sampled:false,bots:{},additions,
      pending:[[Math.max(first,start),end]]};
  }
  // Split saturated pages. Keep only complete, non-overlapping half-open slices.
  // A failed batch has no effects. Retry from the last committed checkpoint.
  for(let i=0;i<4 && record.pending.length;i++) {
    const [from,to]=record.pending.shift();
    const rows=await read({start:iso(from),end:iso(to)});
    if(!Array.isArray(rows))throw Error('Missing traffic query');
    if(rows.length>=5000) {
      const mid=Math.floor((from+to)/2000)*1000;
      if(mid<=from||mid>=to)throw Error('Saturated second');
      record.pending.unshift([from,mid],[mid,to]);
    } else ingest(record,rows,from,to);
  }
  const done=!record.pending.length;
  let published=null;
  if(done) {
    const previous=await db.prepare('SELECT packed FROM edge_behaviour_days WHERE day=? AND published IS NOT NULL')
      .bind(dayOf(start-DAY)).first();
    const priorDay=previous?await unpack(previous.packed):null;
    published=JSON.stringify(project(record,priorDay));
    remember(record,priorDay);
  }
  await db.prepare(`INSERT INTO edge_behaviour_days(day,captured_ms,packed,published) VALUES(?,?,?,?)
    ON CONFLICT(day) DO UPDATE SET captured_ms=excluded.captured_ms,packed=excluded.packed,published=excluded.published
    WHERE edge_behaviour_days.published IS NULL AND edge_behaviour_days.captured_ms=?`)
    .bind(day,now,await pack(record),published,old?.captured_ms??null).run();
  return done;
}

export async function archiveBehaviour(env,storage,now=Date.now(),catalogue=liveCatalogue,
  read=params=>zoneRows(env,params,metricsQuery,'httpRequestsAdaptiveGroups')) {
  if(!env.ZONE_ANALYTICS_TOKEN)return;
  const db=env.ARCHIVE,today=now-now%DAY,key='behaviour-wake-v1';
  const state=await storage.get(key)??{};
  if(state.next>now)return;
  let failed=false;
  if(!(state.catalogue>now)) {
    try {
      await checkCatalogue(db,now,state,catalogue);
      state.catalogue=now+30*minute;
    } catch {state.catalogue=now+10*minute;failed=true;}
  }
  if(!(state.capture>now)) {
    try {
      const end=today-(now<today+15*minute?DAY:0);
      const floor=Math.max(first-first%DAY,today-7*DAY);
      const {results}=await db.prepare('SELECT day FROM edge_behaviour_days WHERE published IS NOT NULL AND day>=? AND day<?')
        .bind(dayOf(floor),dayOf(end)).all();
      const missing=[];
      for(let d=floor;d<end;d+=DAY)if(!results.some(row=>row.day===dayOf(d)))missing.push(dayOf(d));
      state.capture=end+DAY+15*minute;
      // Fill in order for yesterday's overlap. Rotate past a failing interval
      // so a provider retention boundary cannot block every subsequent day.
      const day=missing.find(d=>!(state.retry?.[d]>now));
      if(day) {
        try {
          if(!await capture(db,day,now,read)||missing.length>1)state.capture=now+minute;
        } catch {
          state.retry??={};
          state.retry[day]=now+10*minute;
          throw Error('Retry day');
        }
      } else if(missing.length)state.capture=now+2*minute;
      for(const key in state.retry)if(!missing.includes(key))delete state.retry[key];
    } catch {state.capture=now+2*minute;failed=true;}
  }
  state.next=Math.min(state.catalogue,state.capture);
  await storage.put(key,state);
  if(failed)throw Error('Behaviour retry scheduled');
}

// The reviewed exception contains only the fixed directory ordinals in
// batches of ten or more. Nothing from a packed record is served directly.
export async function publicBehaviour(db,now) {
  const latest=dayOf(now-2*DAY);
  const {results}=await db.prepare(`SELECT day,published FROM edge_behaviour_days
    WHERE published IS NOT NULL AND day BETWEEN ? AND ? ORDER BY day`)
    .bind(dayOf(now-61*DAY),latest).all();
  const days=results.map(({day,published})=>{
    const row=JSON.parse(published);
    if(day!==row.day || day>latest)throw Error('Invalid release date');
    return row;
  });
  let comparison=null;
  if(latest>=firstDay) {
    const row=await db.prepare('SELECT reviewed FROM edge_comparisons WHERE day=?').bind(firstDay).first();
    if(row?.reviewed && row.reviewed.length<250000) {
      const bytes=await crypto.subtle.digest('SHA-256',new TextEncoder().encode(row.reviewed));
      if(Array.from(new Uint8Array(bytes),b=>b.toString(16).padStart(2,'0')).join('')===reviewed)
        comparison=JSON.parse(row.reviewed);
    }
  }
  return {version:1,days,comparison};
}
