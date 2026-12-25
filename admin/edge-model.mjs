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
      const id=row?.[key];
      requireValid(key==='status' && field==='statuses' ? Number.isInteger(id) :
        typeof id==='string' && id.length>0 && id.length<=512);
      if (!groups.has(id)) groups.set(id,[]);
      groups.get(id).push(row);
    }
  }
  return Array.from(groups,([id,rows])=>{
    const result={[key]:id};
    for (const column of columns) result[column]=total(rows,column);
    if (field==='files') {
      result.watched=rows[0].watched;
      result.agents=combine(rows.filter(r=>r.agents),'agents','family',['requests']).sort((a,b)=>b.requests-a.requests);
    }
    if (field==='bots') result.tools=combine(rows,'tools','tool',['requests','missing']).sort((a,b)=>b.requests-a.requests);
    return result;
  });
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
    rows:rows.map(row=>({label:row.day,value:row.gap?null:row[key],partial:row.partial}))});
  const top=(key,tab,title,unit,items,label,measure,insight)=>({id:'http-'+key,tab,title,unit,type:'rank',insight,
    rows:items.map(row=>({label:label(row),value:row[measure]})).sort((a,b)=>b.value-a.value).slice(0,10)});
  const botNote='A program can claim a crawler name. These include scripts and automated browsers, without a network check.';
  const leading=[...s.tools].sort((a,b)=>b.bytes-a.bytes)[0];
  return {notice,period:'Cloudflare · '+rows[0].day+' to '+rows.at(-1).day+' UTC',
    metrics:[[s.requests,'HTTP requests'],[s.crawlers,'Crawler claims'],[s.missing,'404 responses']],
    source:'Cloudflare HTTP analytics. One page can request dozens of files. The website counter uses separate browser reports. Empty dates have no capture. Bytes include response headers. Rankings show up to ten groups.',
    charts:[
      daily('requests','Requests','How busy was the site?',bytes(s.bytes)+' sent across all recorded requests. A direct file request counts even when no JavaScript runs.'),
      daily('crawlers','Crawlers','How often did programs identify themselves?',botNote),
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
