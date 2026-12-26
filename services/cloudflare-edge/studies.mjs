import {automatic, DAY, dayOf, FIRST, iso} from './history.mjs';
import {classify} from './labels.mjs';
import {pack, unpack, zoneRows} from './collector.mjs';
import {airportIds} from './airport-order.mjs';
import {listedIds} from './airport-listed.mjs';

// Frozen v1 reference. Only these ordinal numbers can reach storage.
const airports=new Map(airportIds.map((id,i)=>[id,i+1]));
const airport={date:'2026-12-25',listed:listedIds.size,unlisted:airports.size-listedIds.size};
const cards=24;
const field=['links','map','both','forward','reverse','changing','stable','html','json','allowed','excluded'];
const names=new Set([...automatic,'KeenableBot','SemrushBot']);
const minute=60000, hour=60*minute, first=Date.parse(FIRST);
const query=`query Study($zone:String!, $start:Time!, $end:Time!, $pattern:String!) {
  viewer { zones(filter:{zoneTag:$zone}) { httpRequestsAdaptiveGroups(limit:5000,
    filter:{datetime_geq:$start,datetime_lt:$end,requestSource:"eyeball",clientRequestHTTPHost_in:["coolcode.ca","www.coolcode.ca"],
      clientRequestHTTPMethodName:"GET",edgeResponseStatus:200,clientRequestPath_like:$pattern}) {
    count dimensions{datetimeMinute clientRequestPath userAgent} avg{sampleInterval}
  } } } }`;

// Requests for these entry points can precede a sweep by days. Keep their
// aggregate timing separate from the successful page samples and private.
const sources=new Map([
  ['/robots.txt','rules'],['/sitemap.xml','rootMap'],['/sitemap-pages.xml','pagesMap'],
  ['/flightweather/sitemap.xml','airportMap'],['/flightweather/airports/','airportIndex'],
  ['/crawl-study/','studyIndex']
]);
const sourceQuery=`query Sources($zone:String!, $start:Time!, $end:Time!) {
  viewer { zones(filter:{zoneTag:$zone}) { httpRequestsAdaptiveGroups(limit:5000,
    filter:{datetime_geq:$start,datetime_lt:$end,requestSource:"eyeball",
    clientRequestHTTPHost_in:["coolcode.ca","www.coolcode.ca"],clientRequestHTTPMethodName_in:["GET","HEAD"],
    clientRequestPath_in:["/robots.txt","/sitemap.xml","/sitemap-pages.xml","/flightweather/sitemap.xml","/flightweather/airports/","/crawl-study/"]}) {
    count dimensions{datetimeMinute clientRequestPath userAgent clientRequestHTTPMethodName edgeResponseStatus} avg{sampleInterval}
  } } } }`;

export function identify(agent) {
  if(typeof agent!=='string')return;
  const family=classify('/',agent,200).family;
  if(automatic.has(family))return family;
  if(family==='CoolCode checks')return;
  const name=agent.slice(0,1024).replace(/https?:\/\/[^\s;)]+/gi,'');
  if(/\bKeenableBot\b/i.test(name))return 'KeenableBot';
  if(/\bSemrushBot\b/i.test(name))return 'SemrushBot';
}

function target(path,lab) {
  if(typeof path!=='string' || path.length>64)return;
  if(!lab) {
    const id=/^\/flightweather\/airports\/(\d+)\/$/.exec(path)?.[1];
    if(airports.has(id))return [listedIds.has(id)?'listed':'unlisted',airports.get(id)];
    return;
  }
  const match=/^\/crawl-study\/([a-z]+)\/(0[1-9]|1\d|2[0-4])(\/|\.json)$/.exec(path);
  if(match && field.includes(match[1]) && (match[1]==='json')===(match[3]==='.json'))
    return [match[1],Number(match[2])];
}

// Retain minute totals per approved name and static record. Never persist
// agent strings, addresses, client IDs, referrers, unexpected paths or queries.
function sourceTarget(d) {
  const key=sources.get(d.clientRequestPath);
  const method=d.clientRequestHTTPMethodName;
  const code=d.edgeResponseStatus;
  if(key && ['GET','HEAD'].includes(method) && Number.isInteger(code) && code>=100 && code<=599)
    return [key,method+code];
}

function ingest(record,rows,{from,end,lab,entry}) {
  const start=Date.parse(record.day);
  for(const {count,dimensions:d,avg} of rows) {
    // Sampling can also hide a name, so flag the whole query before filtering.
    if(!(avg?.sampleInterval>=1))throw Error('Unknown sampling interval');
    if(avg.sampleInterval>1)record.sampled=true;
    const slot=entry?sourceTarget(d):target(d.clientRequestPath,lab);
    if(!slot)continue;
    const name=identify(d.userAgent);
    if(!name)continue;
    const stamp=Date.parse(d.datetimeMinute);
    if(!Number.isSafeInteger(count) || count<1 ||
       !Number.isFinite(stamp) || stamp%minute || stamp+minute<=from || stamp>=end)
      throw Error('Invalid study observation');
    const [group,id]=slot;
    const groups=record.totals[name]??={};
    const cells=groups[group]??={};
    const bins=cells[id]??={};
    const at=(stamp-start)/minute;
    bins[at]=(bins[at]??0)+count;
  }
}

function agreement(cells,reverse) {
  const times=Object.keys(cells).map(id=>Number(Object.keys(cells[id])[0])); // integer keys in ascending order
  let pairs=0, matches=0;
  for(let i=0;i<times.length;i++)for(let j=i+1;j<times.length;j++) {
    if(times[i]===times[j])continue;
    pairs++;
    if(reverse?times[i]>times[j]:times[i]<times[j])matches++;
  }
  return pairs>=10 ? Math.round(100*matches/pairs) : null;
}

export function project({day,sampled,partial,edition,totals}) {
  const bots=[];
  for(const family of [...names].sort()) {
    const source=totals[family];
    if(!source)continue;
    const groups={};
    // Publish a measured zero only in a context with visible evidence.
    for(const cohort of [['listed','unlisted'],...(edition?[field]:[])]) {
      if(!cohort.some(k=>Object.keys(source[k]??{}).length>=10))continue;
      for(const key of cohort) {
        const cells=source[key]??{};
        const distinct=Object.keys(cells).length;
        if(distinct && distinct<10)continue;
        let requests=0;
        for(const bins of Object.values(cells))for(const n of Object.values(bins))requests+=n;
        const cell=groups[key]={requests,distinct};
        if(key==='forward'||key==='reverse')cell.order=agreement(cells,key==='reverse');
      }
    }
    if(Object.keys(groups).length)bots.push({family,groups});
  }
  return {day,sampled,partial,edition,bots};
}

async function liveEdition(now) {
  async function get(path) {
    const response=await fetch('https://coolcode.ca/'+path,{
      headers:{'User-Agent':'CoolCodeCheck/1.0 (crawl study edition)'},redirect:'manual'});
    if(!response.ok)throw Error('Study not published');
    return response;
  }
  const info=await (await get('crawl-study/edition.json')).json();
  const rules=await (await get('robots.txt')).text();
  const date=Date.parse(info.changing);
  if(info.version!==1 || info.recordsPerGroup!==cards || info.stable!=='2026-12-14' ||
     !(date<=now) || dayOf(date)!==info.changing || new Date(date).getUTCDay()!==1 ||
     !/^User-agent: \*\r?\nAllow: \/\r?\nDisallow: \/crawl-study\/excluded\/\r?$/m.test(rules))
    throw Error('Unconfirmed study edition');
  return info.changing;
}

async function advance(record,read) {
  // The provider caps results. Subdivide the actual UTC interval and
  // checkpoint the queue without ever counting a truncated parent.
  for(let n=0;n<5 && record.pending.length;n++) {
    const range=record.pending.shift();
    const {from,end,lab}=range;
    const params={start:iso(from),end:iso(end)};
    if(!range.entry)params.pattern=lab?'/crawl-study/%':'/flightweather/airports/%';
    const rows=await read(params);
    if(rows.length>=5000) {
      const mid=Math.floor((from+end)/2000)*1000;
      if(mid<=from || mid>=end)throw Error('Saturated study interval');
      record.pending.unshift({...range,end:mid},{...range,from:mid});
    } else ingest(record,rows,range);
  }
  return !record.pending.length;
}

async function captureSources(db,day,now,read) {
  const prior=await db.prepare('SELECT packed,captured_ms,finished FROM edge_study_sources WHERE day=?').bind(day).first();
  if(prior?.finished)return true;
  const start=Date.parse(day), from=Math.max(first,start);
  const record=prior ? await unpack(prior.packed) : {
    day,version:1,sampled:false,partial:start!==from,totals:{},pending:[{from,end:start+DAY,entry:true}]
  };
  const finished=await advance(record,read);
  await db.prepare(`INSERT INTO edge_study_sources(day,captured_ms,packed,finished) VALUES(?,?,?,?)
    ON CONFLICT(day) DO UPDATE SET captured_ms=excluded.captured_ms,packed=excluded.packed,finished=excluded.finished
    WHERE edge_study_sources.finished=0 AND edge_study_sources.captured_ms=?`)
    .bind(day,now,await pack(record),Number(finished),prior?.captured_ms??null).run();
  return finished;
}

async function capture(db,day,now,read) {
  const prior=await db.prepare('SELECT packed,captured_ms,published FROM edge_study_days WHERE day=?').bind(day).first();
  if(prior?.published)return true;
  let record;
  if(prior)record=await unpack(prior.packed);
  else {
    const start=Date.parse(day), from=Math.max(first,start), end=start+DAY;
    const meta=await db.prepare('SELECT * FROM edge_study_editions WHERE day=?').bind(day).first();
    const pending=[{from,end,lab:false}];
    if(meta)pending.push({from,end,lab:true});
    // On the card launch date, publication occurred after UTC midnight.
    record={version:1,day,sampled:false,partial:from!==start || day==='2026-12-26' || !meta || !!meta.changed ||
      meta.first_ms>start+15*minute || meta.checked_ms<end-5*hour,
      edition:meta?.edition??null,totals:{},pending};
  }
  const done=await advance(record,read);
  await db.prepare(`INSERT INTO edge_study_days(day,captured_ms,packed,published) VALUES(?,?,?,?)
    ON CONFLICT(day) DO UPDATE SET captured_ms=excluded.captured_ms,packed=excluded.packed,published=excluded.published
    WHERE edge_study_days.published IS NULL AND edge_study_days.captured_ms=?`)
    .bind(day,now,await pack(record),done?JSON.stringify(project(record)):null,prior?.captured_ms??null).run();
  return done;
}

// The existing alarm runs every two minutes. Only read the private wake
// timestamp on ordinary ticks. Edition checks and closed days retry separately.
export async function archiveStudies(env,storage,now=Date.now(),edition=liveEdition,
  read=params=>zoneRows(env,params,query,'httpRequestsAdaptiveGroups'),
  readSources=params=>zoneRows(env,params,sourceQuery,'httpRequestsAdaptiveGroups')) {
  if(!env.ZONE_ANALYTICS_TOKEN)return;
  const today=now-now%DAY,key='study-wake-v3', db=env.ARCHIVE;
  const state=await storage.get(key)??{};
  if(state.next>now)return;
  let failed=false;
  if(!(state.edition>now)) {
    try {
      const weekly=await edition(now);
      await db.prepare(`INSERT INTO edge_study_editions(day,first_ms,checked_ms,edition,changed)
        VALUES(?,?,?,?,0) ON CONFLICT(day) DO UPDATE SET checked_ms=excluded.checked_ms,
        changed=MAX(changed,edition<>excluded.edition,excluded.checked_ms-checked_ms>?),
        edition=excluded.edition`)
        .bind(dayOf(today),now,now,weekly,5*hour).run();
      state.edition=Math.min(today+DAY,now+4*hour);
    } catch {
      state.edition=now+15*minute;
      failed=true;
    }
  }
  for(const [key,table,collect,fetchRows] of [
    ['capture','edge_study_days WHERE published IS NOT NULL',capture,read],
    ['sources','edge_study_sources WHERE finished=1',captureSources,readSources]
  ]) {
    if(state[key]>now)continue;
    try {
      // Allow the last minutes to settle. Never overwrite a finished day.
      const end=today-(now<today+10*minute?DAY:0);
      const floor=Math.max(first-first%DAY,today-7*DAY);
      const {results}=await db.prepare(`SELECT day FROM ${table} AND day>=? AND day<?`)
        .bind(dayOf(floor),dayOf(end)).all();
      const missing=[];
      for(let d=floor;d<end;d+=DAY)if(!results.some(row=>row.day===dayOf(d)))missing.push(dayOf(d));
      state[key]=end+DAY+10*minute;
      // Newest first so an expired historical gap cannot block a new day.
      if(missing.length && (!await collect(db,missing.at(-1),now,fetchRows) || missing.length>1))
        state[key]=now+2*minute;
    } catch {
      state[key]=now+15*minute;
      failed=true;
    }
  }
  state.next=Math.min(state.edition,state.capture,state.sources);
  await storage.put(key,state);
  if(failed)throw Error('Study retry scheduled');
}

export async function publicStudies(db,now) {
  const {results}=await db.prepare(`SELECT day,published FROM edge_study_days
    WHERE day BETWEEN ? AND ? AND published IS NOT NULL ORDER BY day`)
    .bind(dayOf(now-61*DAY),dayOf(now-2*DAY)).all();
  const days=results.map(({day,published})=>{
    const row=JSON.parse(published);
    if(day!==row.day)throw Error('Study date mismatch');
    return row;
  });
  return {version:1,airport,cards,days};
}
