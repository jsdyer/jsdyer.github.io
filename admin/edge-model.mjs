import {programMix,checkCharts} from './checks-report.mjs';
import {missingKinds} from './request-kinds.mjs';

// The HTTP archive never goes through the browser view filter. A date with
// no snapshot is a gap, even if its neighbours both reported zero requests.
const dayMs = 86400000;
export const firstDay = '2026-12-25';
const iso = ms => new Date(ms).toISOString().slice(0,10);
const validDate = d => typeof d === 'string' && /^\d{4}-\d\d-\d\d$/.test(d)
  && Number.isFinite(Date.parse(d)) && iso(Date.parse(d)) === d;
const requireValid = ok => {
  if (!ok) throw Error('The HTTP archive returned incomplete or inconsistent figures. Refresh to try again.');
};
const total = (rows,key) => rows.reduce((n,r) => {
  const value=r?.[key];
  requireValid(Number.isSafeInteger(value) && value>=0 && Number.isSafeInteger(n+value));
  return n+value;
},0);
export const number = n => n.toLocaleString('en-CA',{maximumFractionDigits:2});
export function bytes(n) {
  const units=['B','kB','MB','GB','TB'];
  let i=0;
  while (n>=1000 && i<units.length-1) { n/=1000; i++; }
  return number(n)+' '+units[i];
}
export function recent(days,now=Date.now()) {
  const end=iso(now);
  const start=iso(Date.parse(end)-(days-1)*dayMs);
  return {start:start<firstDay?firstDay:start,end};
}
export function dateRange(start,end) {
  if (!validDate(start) || !validDate(end) || start<firstDay || start>end ||
      Date.parse(end)-Date.parse(start)>=93*dayMs)
    throw Error('Choose 1 to 93 UTC days from '+firstDay+' onwards.');
  return {start,end};
}
// Decode a few days at a time to keep long windows usable on a phone.
// A bad member rejects the window instead of turning it into a silent gap.
export async function unpack(report) {
  if (!Array.isArray(report?.packed)) return report;
  requireValid(report.packed.length<=93);
  if (typeof DecompressionStream!=='function') throw Error('Update your browser to read the compressed HTTP archive.');
  const days=[];
  for (let i=0; i<report.packed.length; i+=3) {
    const batch=await Promise.all(report.packed.slice(i,i+3).map(async item=>{
      requireValid(typeof item==='string' && item.length>0);
      const binary=atob(item);
      const data=new Uint8Array(binary.length);
      for (let j=0; j<data.length; j++) data[j]=binary.charCodeAt(j);
      const stream=new Blob([data]).stream().pipeThrough(new DecompressionStream('gzip'));
      return new Response(stream).json();
    }));
    days.push(...batch);
  }
  return {start:report.start,end:report.end,first:report.first,days};
}
export function calendar(report,{start,end}) {
  dateRange(start,end);
  requireValid(report?.start===start && report.end===end && Array.isArray(report.days));
  const dates = new Map();
  for (const row of report.days) {
    const t=Date.parse(row?.day);
    requireValid(validDate(row?.day) && row.day>=start && row.day<=end && !dates.has(row.day) &&
      typeof row.partial==='boolean' && typeof row.sampled==='boolean' &&
      Date.parse(row.from)>=t && Date.parse(row.until)<=t+dayMs && Date.parse(row.from)<Date.parse(row.until));
    dates.set(row.day,row);
  }
  const rows=[];
  for (let t=Date.parse(start); t<=Date.parse(end); t+=dayMs) {
    const day=iso(t);
    rows.push(dates.get(day) || {day,gap:true});
  }
  return rows;
}

function combine(days, field, key, columns) {
  const groups=new Map();
  for (const day of days) {
    requireValid(Array.isArray(day[field]));
    for (const row of day[field]) {
      let id=row?.[key];
      requireValid((key==='status' && field==='statuses') || key==='asn' ? Number.isInteger(id) :
        typeof id==='string' && id.length>0 && id.length<=512);
      if (field==='byAgent') {
        // Match a name and category only when reported together.
        requireValid(typeof row.category==='string' && row.category.length>0 && row.category.length<=512);
        id=JSON.stringify([id,row.category]);
      }
      if (!groups.has(id)) groups.set(id,[]);
      groups.get(id).push(row);
    }
  }
  return Array.from(groups,([id,rows])=>{
    const result=field==='byAgent'?{family:rows[0].family,category:rows[0].category}:{[key]:id};
    for (const column of columns) result[column]=total(rows,column);
    if (field==='files') {
      result.watched=rows[0].watched;
      result.agents=combine(rows.filter(r=>r.agents),'agents','family',['requests']).sort((a,b)=>b.requests-a.requests);
    }
    if (field==='bots') result.tools=combine(rows,'tools','tool',['requests','missing']).sort((a,b)=>b.requests-a.requests);
    return result;
  });
}
// These reports can start later or end earlier than the HTTP snapshot.
// Missing means we have no evidence either way. Never fill an earlier day with zero.
export const evidence={
  verification:{
    title:'Verified bots',unit:'requests',daily:'Verified bot requests',action:'Compare bot names',
    question:'How often did Cloudflare recognise a verified bot?',
    note:'Cloudflare’s verified bot category describes a purpose. A reported name can be imitated. Unclassified traffic can include bots and people.',
    groups:{
      categories:['Bot category','category','Which categories did Cloudflare report?'],
      byAgent:['Name and category','family','Which names also had a verified category?']
    }
  },
  responses:{
    title:'HTTP errors',unit:'events',daily:'HTTP errors',action:'Explore error responses',
    question:'How many requests ended in an HTTP error?',
    note:'4xx includes missing files and denied requests. 5xx means a server error. Both count toward total HTTP traffic.',
    groups:{
      kinds:['Error type','kind','What types of error occurred?'],
      statuses:['HTTP status','status','Which HTTP errors occurred most often?'],
      agents:['Reported name','family','Which programs received errors?'],
      tools:['Tool','tool','Which tools returned errors?']
    }
  },
  firewall:{
    title:'Firewall',unit:'events',daily:'Firewall events',action:'Explore firewall events',
    question:'When did Cloudflare log security events?',
    note:'Cloudflare may sample security events. One request can trigger several. An event alone does not prove a block or attack.',
    groups:{
      kinds:['Security service','kind','Which Cloudflare services logged events?'],
      networks:['Network (ASN)','asn','Which networks appear in the sample?'],
      referrers:['Referring domain','domain','Which referrers appeared in these firewall events?'],
      agents:['Reported name','family','Which programs appear in the sample?'],
      statuses:['HTTP status','status','What response codes accompanied events?'],
      tools:['Tool','tool','Which tools appear in the sample?']
    }
  }
};
const tagged=capture=>total(capture.categories.filter(r=>r.category!=='Unclassified'),'requests');
export function dailyPoint(row,key) {
  if (['ownRequests','ownBytes','otherBytes','unlabelledBytes'].includes(key))
    return {label:row.day,value:row.gap?null:programMix(row)[key],partial:row.partial};
  if (!Object.hasOwn(evidence,key)) return {label:row.day,value:row.gap?null:row[key],partial:row.partial};
  const group=row[key];
  if (!group) return {label:row.day,value:null};
  return {label:row.day,value:key==='verification'?tagged(group):group.events,
    partial:Date.parse(group.until)-Date.parse(group.from)<dayMs};
}
function collect(rows,key) {
  const days=rows.filter(r=>r[key]);
  if (!days.length) return null;
  const captures=days.map(row=>{
    const r=row[key], t=Date.parse(row.day);
    requireValid(Date.parse(r.from)>=t && Date.parse(r.until)<=t+dayMs &&
      Date.parse(r.from)<Date.parse(r.until) && typeof r.sampled==='boolean');
    return r;
  });
  const {unit,groups}=evidence[key];
  const report={count:total(captures,unit),first:captures[0].from,last:captures.at(-1).until,
    gaps:rows.length-days.length,partial:days.filter(r=>dailyPoint(r,key).partial).length,
    sampled:captures.some(r=>r.sampled),
    behind:days.some(r=>Date.parse(r[key].until)<Date.parse(r.until))};
  for (const [field,[,id]] of Object.entries(groups)) {
    report[field]=combine(captures,field,id,[unit]).sort((a,b)=>b[unit]-a[unit]);
  }
  if (key==='verification') report.verified=tagged(report);
  return report;
}
export function evidenceLabel(row,names) {
  if (row.tool) return names.get(row.tool)||row.tool;
  if (row.kind==='client') return 'Other 4xx response';
  if (row.kind==='server') return '5xx · server error';
  if (row.kind) return missingKinds.get(row.kind)||(row.kind==='other'?'404 · other missing address':row.kind);
  if (row.asn!==undefined) return row.asn?'AS'+row.asn:'Unknown network';
  if (row.category && row.family) return row.family+' · '+row.category;
  return String(row.category ?? row.family ?? row.domain ?? (row.status||'Unknown status'));
}
export function evidenceCoverage(report,key) {
  if (!report) return 'No capture for these dates. The count is unknown.';
  const time=t=>new Date(t).toISOString().slice(0,16).replace('T',' ');
  const start=time(report.first),end=time(report.last);
  const notes=[start+' to '+(start.slice(0,10)===end.slice(0,10)?end.slice(11):end)+' UTC'];
  if (report.partial) notes.push(number(report.partial)+' partial '+(report.partial===1?'day':'days'));
  if (report.gaps) notes.push(number(report.gaps)+' '+(report.gaps===1?'day':'days')+' without a capture');
  if (report.sampled) notes.push(key==='firewall'?'observed events only':'estimated requests');
  return notes.join(' · ')+'.'+(report.behind?' This report ends earlier than the HTTP totals for at least one day.':'');
}

// Private HTTP table only. The two labels were observed together, so grouping
// by one alone would lose which program requested which kind of address.
export function discoveryReport(rows) {
  const days=rows.filter(day=>!day.gap && day.discovery!=null);
  if (!days.length) return null;
  const groups=new Map();
  let partial=0;
  for (const day of days) {
    const from=Date.parse(day.discoveryFrom??day.from), until=Date.parse(day.until);
    requireValid(Array.isArray(day.discovery) && from>=Date.parse(day.from) && from<until);
    if (until-from<dayMs) partial++;
    const seen=new Set();
    for (const row of day.discovery) {
      requireValid([row?.label,row?.family].every(s=>typeof s==='string' && s.trim() && s.length<=512));
      const key=JSON.stringify([row.label,row.family]);
      requireValid(!seen.has(key) && row.missing<=row.requests);
      seen.add(key);
      const item=groups.get(key)||{label:row.label,family:row.family,requests:0,bytes:0,missing:0};
      for (const field of ['requests','bytes','missing']) item[field]=total([item,row],field);
      groups.set(key,item);
    }
  }
  return {items:[...groups.values()],first:days[0].discoveryFrom??days[0].from,last:days.at(-1).until,
    partial,gaps:rows.length-days.length,sampled:days.some(d=>d.sampled)};
}

export function discoveryMatch(row,query) {
  const text=(row.label+' '+row.family).toLowerCase();
  return query.toLowerCase().trim().split(/\s+/).every(word=>text.includes(word));
}

// These are individual windows. Adding distinct counts across days, programs
// or tools would count some records twice. Expose only the saved highlights.
export const sweepNote='We keep one standout run per reported crawler and tool per day, up to 30. A run spans 3–20 consecutive minutes with at least five different pages or data files per minute and 100 overall. At least half the successful GETs must be for different records. Distinct counts are lower bounds. Sampling and collection limits can miss runs. A name cannot confirm identity or intent.';
export const orderNote='“Directory order” means every minute started farther down Flight Weather’s December 25, 2026 airport list than the previous minute reached. Only this list has an order check.';
// Minute evidence is optional. Keep old highlights usable, and never pass raw
// ordinals or detector working data through to the ranking or chart models.
function runDetail(run,observation,from,until) {
  const {start,bins,errors,limited}=observation||{};
  if (!Number.isInteger(start) || start<0 || start+run.minutes>1440 ||
      Date.parse(run.day)+start*60000<from || Date.parse(run.day)+(start+run.minutes)*60000>until ||
      !Array.isArray(bins) || bins.length!==run.minutes) return null;
  const count=value=>Number.isSafeInteger(value) && value>=0?value:null;
  const detail={start,bins:[],errors:count(errors),limited:count(limited)};
  let requests=0,distinct=0,last=0,positions=run.ordered;
  for (const bin of bins) {
    if (!count(bin?.requests) || !count(bin.distinct) || bin.distinct<5 ||
        bin.distinct>bin.requests || bin.distinct>run.distinct) return null;
    requests+=bin.requests;
    distinct+=bin.distinct;
    const minute={requests:bin.requests,distinct:bin.distinct};
    const list=bin.positions;
    positions=positions && Array.isArray(list) && list.length===minute.distinct &&
      list.every((index,i)=>Number.isInteger(index) && index>(i?list[i-1]:last) && index<=3369);
    if (positions) {
      minute.first=list[0];
      minute.last=last=list.at(-1);
    }
    detail.bins.push(minute);
  }
  if (requests!==run.requests || distinct<run.distinct || (run.ordered && distinct!==run.distinct)) return null;
  if (!positions) for (const bin of detail.bins) { delete bin.first; delete bin.last; }
  return detail;
}
export function sweepReport(rows) {
  const items=[],points=[];
  let captures=0,partial=0,sampled=false,last,behind=false;
  for (const row of rows) {
    const s=row.gap?null:row.sweepState;
    if (!s) {
      points.push({label:row.day,value:null});
      continue;
    }
    requireValid(s.day===row.day && Number.isSafeInteger(s.until) && s.until>Date.parse(row.day) &&
      s.until<=Date.parse(row.until) && typeof s.partial==='boolean' && typeof s.sampled==='boolean' &&
      Array.isArray(s.best) && s.best.length<=30);
    const seen=new Set();
    let peak=0;
    for (const {family,tool,minutes,requests,distinct,ordered,evidence} of s.best) {
      requireValid(typeof family==='string' && /^[A-Za-z][A-Za-z0-9 -]{0,99}$/.test(family) &&
        typeof tool==='string' && /^[a-z0-9]+(?:-[a-z0-9]+)*$/.test(tool) && tool.length<=100 &&
        Number.isSafeInteger(minutes) && minutes>=3 && minutes<=20 &&
        Number.isSafeInteger(requests) && Number.isSafeInteger(distinct) &&
        distinct>=100 && distinct<=4096 && distinct<=requests && 2*distinct>=requests &&
        typeof ordered==='boolean' && (!ordered || tool==='flightweather') && !seen.has(family+'|'+tool));
      seen.add(family+'|'+tool);
      const item={day:row.day,family,tool,requests,distinct,minutes,ordered};
      const detail=runDetail(item,evidence,Date.parse(row.from),s.until);
      if (detail) item.detail=detail;
      items.push(item);
      peak=Math.max(peak,distinct);
    }
    captures++;
    last=s.until;
    sampled ||= s.sampled;
    behind ||= last<Date.parse(row.until);
    const incomplete=s.partial || last<Date.parse(row.day)+dayMs;
    if (incomplete) partial++;
    points.push({label:row.day,value:peak,partial:incomplete});
  }
  if (!captures) return null;
  const flags=[number(captures)+' of '+number(rows.length)+' UTC days checked',
    'latest cutoff '+new Date(last).toISOString().slice(0,16).replace('T',' ')+' UTC'];
  if (partial) flags.push(number(partial)+(partial===1?' partial day':' partial days'));
  if (sampled) flags.push('sampled requests');
  if (behind) flags.push('some checks trail HTTP totals');
  return {items,points,coverage:flags.join(' · ')+'.'};
}

function sweepCharts(rows,names,top) {
  let runs;
  try { runs=sweepReport(rows); }
  catch { return []; } // A damaged optional record must not disable the HTTP charts.
  if (!runs) return [];
  const caption=r=>r.day+' · '+r.family+' · '+(names.get(r.tool)||r.tool)+' · '+r.minutes+' min'+(r.ordered?' · Directory order':'');
  const insight=runs.coverage+' '+sweepNote;
  const chart={id:'http-sweeps',tab:'Crawler runs',title:'How many records did the largest saved run reach each day?',
    type:'time',unit:'distinct records',rows:runs.points,
    insight:'These are possible crawler runs. Zero means no qualifying run was observed. '+insight};
  if (runs.items.length) chart.choices=[
    top('sweeps-records','By records','Which runs covered the most different records?','Distinct records, lower bound',
      runs.items,caption,'distinct',insight+' '+orderNote),
    top('sweeps-requests','By requests','Which runs made the most requests?','requests',
      runs.items,caption,'requests',insight+' '+orderNote)
  ];
  return [chart];
}

export function summarize(rows) {
  const days=rows.filter(r=>!r.gap);
  if (!days.length) return null;
  const shape=['requests','bytes'];
  const limited=days.some(r=>r.limited);
  const delivery=limited?[...shape,'crawlers']:[...shape,'crawlers','hits'];
  const fileFields=[...delivery,'missing',...(limited?[]:['gets','heads','partialGets'])];
  const out={limited,sampled:days.some(r=>r.sampled),partial:days.filter(r=>r.partial).length,gaps:rows.length-days.length,
    first:days[0].from,last:days.at(-1).until,
    ...Object.fromEntries(Object.keys(evidence).map(key=>[key,collect(rows,key)])),
    tools:combine(days,'tools','tool',[...delivery,'missing']),
    bots:combine(days,'bots','family',[...shape,'large','missing']),
    countries:limited?[]:combine(days,'countries','country',shape),
    errors:combine(days,'errors','kind',['requests','crawlers']),
    statuses:combine(days,'statuses','status',['requests']),
    cache:limited?[]:combine(days,'cache','status',['requests'])};
  // Keep the selection from each capture. A change to the watch list must
  // never turn yesterday's unwatched traffic into a watched download.
  out.hours=days.flatMap(day=>(day.hours||[]).map(h=>{
    requireValid(/^(?:[01]\d|2[0-3])$/.test(h.hour));
    const t=Date.parse(day.day)+Number(h.hour)*3600000;
    const from=Math.max(t,Date.parse(day.from)), until=Math.min(t+3600000,Date.parse(day.until));
    requireValid(from<until);
    const row={label:day.day+' '+h.hour+':00'+(until-from===3600000?'':' · partial')};
    for (const k of ['requests','bytes','crawlers','missing','large']) row[k]=total([h.requests===0?{[k]:0}:h],k);
    return row;
  }));
  out.files=combine(days,'files','path',fileFields);
  out.watched=combine(days.map(day=>({files:day.files.filter(f=>f.watched)})),
    'files','path',fileFields);
  for (const key of [...delivery,'large','missing']) out[key]=total(days,key);
  if (limited) out.hits=null;
  requireValid(['hits','crawlers','large','missing'].every(key=>out[key]===null || out[key]<=out.requests));
  return out;
}
export function coverage(rows,s) {
  if (!s) return 'No days archived in this window. A missing snapshot does not mean zero requests.';
  const time=isoString=>new Date(isoString).toISOString().slice(0,19).replace('T',' ');
  const notes=[time(s.first)+' to '+time(s.last)+' UTC (end excluded).'];
  if (s.partial) notes.push(number(s.partial)+' partial '+(s.partial===1?'day.':'days.'));
  if (s.gaps) notes.push(number(s.gaps)+' missing '+(s.gaps===1?'day':'days')+' omitted from totals.');
  if (s.limited) notes.push('Cache, country and HTTP method totals are unavailable for this period.');
  if (s.sampled) notes.push('Cloudflare sampled some requests. Treat totals as estimates.');
  return notes.join(' ');
}

export function drawerHttp(rows,catalog) {
  const s=summarize(rows);
  const notice=coverage(rows,s);
  if (!s) return {notice};
  const names=new Map(catalog.map(t=>[t.id,t.title]));
  const daily=(key,tab,title,insight)=>({id:'http-'+key,tab,title,unit:'requests',type:'time',insight,
    rows:rows.map(row=>dailyPoint(row,key))});
  const top=(key,tab,title,unit,items,label,measure,insight)=>({id:'http-'+key,tab,title,unit,type:'rank',insight,
    rows:items.map(row=>({label:label(row),value:row[measure]})).sort((a,b)=>b.value-a.value).slice(0,10)});
  const reports=Object.entries(evidence).map(([key,{title,unit,daily:label,question,note,groups}])=>{
    const data=s[key];
    const insight=note+' '+evidenceCoverage(data,key);
    const displayUnit=key==='responses'?'error responses':unit;
    const chart={...daily(key,title,question,insight),label,unit:displayUnit};
    if (data) chart.choices=Object.entries(groups).map(([field,[tab,,heading]])=>
      top(key+'-'+field,tab,heading,displayUnit,data[field],row=>evidenceLabel(row,names),unit,insight));
    return chart;
  });
  const botNote='A program can claim a crawler name. These include scripts and automated browsers, without a network check.';
  const leading=[...s.tools].sort((a,b)=>b.bytes-a.bytes)[0];
  return {notice,period:'Cloudflare · '+rows[0].day+' to '+rows.at(-1).day+' UTC',
    metrics:[[s.requests,'HTTP requests'],[s.crawlers,'Crawler claims'],[s.missing,'404 responses']],
    source:'Cloudflare HTTP analytics. One page can request dozens of files. The website counter uses separate browser reports. Empty dates have no capture. Bytes include response headers. Rankings show up to ten groups.',
    charts:[
      daily('requests','Requests','How busy was the site?',bytes(s.bytes)+' sent across all recorded requests. A direct file request counts even when no JavaScript runs.'),
      daily('crawlers','Crawlers','How often did programs identify themselves?',botNote),
      ...sweepCharts(rows,names,top),
      ...checkCharts(rows,s,daily,top),
      ...reports,
      daily('missing','404s','When did requests find a missing page or file?', 'A broken link, an old bookmark and a scanner can all get a 404.'),
      ...(s.limited?[]:[daily('hits','Cache hits','How often did Cloudflare have a copy ready?', 'Only responses marked HIT count here. Several other statuses can also involve a cached copy.')]),
      top('tools','Tool traffic','Which tools sent the most data?','bytes',s.tools,r=>names.get(r.tool)||r.tool,'bytes',
        leading?(names.get(leading.tool)||leading.tool)+' led with '+bytes(leading.bytes)+' across '+number(leading.requests)+' requests.':'No tool traffic recorded.'),
      top('missing-bots','Crawler 404s','Which programs received the most missing responses?','404 responses',s.bots.filter(r=>r.missing),r=>r.family,'missing','These counts include broken links as well as possible probes.'),
      top('bots','Names','Which programs made the most requests?','requests',s.bots,r=>r.family,'requests',botNote),
      top('large','Large files','Which watched files drew the most crawler requests?','crawler requests',s.watched.filter(r=>r.crawlers),r=>r.path,'crawlers',
        'Includes compact versions and requests for headers or part of a file. A request alone cannot confirm a complete download.')
    ]};
}
