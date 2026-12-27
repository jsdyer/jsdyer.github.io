// Private HTTP archive only. The detailed rows are intersections measured at
// collection time. Never infer them by multiplying or joining older marginals.
const families=new Set(['Googlebot','Googlebot media','Bingbot','Applebot','DuckDuckGo','Other search']);
const surfaces=['home','front','deep','maps','robots','data','assets','other'];
const responses=['ok','unchanged','redirect','missing','rateLimited','client','server','otherStatus'];
const keys=['requests','bytes',...surfaces,...responses,'frontOk','deepOk','phone','desktop'];
const dayMs=86400000, hourMs=3600000;
const counts=(value=0)=>Object.fromEntries(keys.map(k=>[k,value]));
const byRequests=(a,b)=>b.requests-a.requests;
const slug=s=>typeof s==='string' && /^[a-z0-9][a-z0-9-]{0,99}$/.test(s);
function check(ok) {
  if(!ok) throw Error('Incomplete or inconsistent search crawler history. Refresh to try again.');
}
function number(n) {
  check(Number.isSafeInteger(n) && n>=0);
  return n;
}
function instant(text) {
  check(typeof text==='string' && /^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d{3})?Z$/.test(text));
  const ms=Date.parse(text);
  check(Number.isFinite(ms) && new Date(ms).toISOString().slice(0,19)===text.slice(0,19));
  return ms;
}
function ordered(days) {
  check(Array.isArray(days));
  const seen=new Set();
  for(const row of days){
    check(typeof row?.day==='string' && row.day.length===10 && !seen.has(row.day));
    instant(row.day+'T00:00:00Z');
    seen.add(row.day);
  }
  return [...days].sort((a,b)=>a.day.localeCompare(b.day));
}
function windowOf(day,from,until) {
  const start=instant(from),end=instant(until),midnight=Date.parse(day);
  check(midnight<=start && start<end && end<=midnight+dayMs);
  return [start,end];
}
function add(dest,row) {
  for(const k of keys) dest[k]=number(dest[k]+row[k]);
}
function read(row) {
  const out=counts();
  for(const k of keys) if(Object.hasOwn(row,k))out[k]=number(row[k]);
  for(const group of [surfaces,responses]){
    check(group.reduce((sum,k)=>sum+out[k],0)===out.requests);
  }
  check(out.frontOk<=out.front && out.deepOk<=out.deep && out.frontOk+out.deepOk<=out.ok+out.unchanged &&
    out.phone+out.desktop<=out.requests);
  return out;
}

// Each axis is a complete breakdown of the same requests. Check both before
// relying on them for a range sum, so that a truncated day never looks quiet.
function breakdown(rows,key,total,accept) {
  check(Array.isArray(rows));
  const seen=new Set(),sum=counts();
  for(const row of rows) {
    check(row && !seen.has(row[key]));
    seen.add(row[key]);
    const data=read(row);
    add(sum,data);
    accept(row,data);
  }
  check(keys.every(k=>sum[k]===total[k]));
}

function legacyCounts(row,family) {
  const v=row.verification;
  if(family!=='Googlebot' || row.gap || !v)return {};
  check(Array.isArray(v.byAgent));
  const out={legacyVerified:0,legacyClaimed:0,legacySampled:!!v.sampled,
    legacyFrom:v.from,legacyUntil:v.until};
  windowOf(row.day,v.from,v.until);
  const seen=new Set();
  for(const item of v.byAgent) {
    if(item.family!=='Googlebot')continue;
    check(typeof item.category==='string' && item.category && !seen.has(item.category));
    seen.add(item.category);
    out.legacyClaimed=number(out.legacyClaimed+number(item.requests));
    if(item.category==='Search Engine Crawler')out.legacyVerified=item.requests;
  }
  return out;
}

export function summarizeCrawls(days,family='Googlebot') {
  check(families.has(family));
  const totals=counts(),overview=[],tools=new Map();
  const hours=Array.from({length:24},(_,hour)=>({hour,available:false,...counts()}));
  let first=null,until=null,measuredMs=0,sampled=false;
  for(const row of ordered(days)){
    const {day,searchCrawl:s}=row;
    const point={day,legacyVerified:null,legacyClaimed:null,...legacyCounts(row,family)};
    if(row.gap || !s) {
      overview.push({...point,available:false,from:null,until:null,gapMs:null,sampled:false,...counts(null)});
      continue;
    }
    const [start,end]=windowOf(day,s.from,s.until);
    check(number(s.gapMs)<end-start && typeof s.sampled==='boolean' && Array.isArray(s.agents));
    first??=s.from;
    until=s.until;
    measuredMs+=end-start-s.gapMs;
    sampled ||= s.sampled;
    const match=s.agents.filter(a=>a?.family===family);
    check(match.length<=1);
    const agent=match[0];
    const data=agent?read(agent):counts();
    overview.push({...point,available:true,from:s.from,until:s.until,gapMs:s.gapMs,sampled:s.sampled,...data});
    add(totals,data);
    // Unlocated gaps may span a whole hour. Such hours can only be marked
    // available when the captured duration guarantees some overlap.
    const midnight=Date.parse(day);
    for(const h of hours) {
      const t=midnight+h.hour*hourMs;
      h.available ||= Math.min(end,t+hourMs)-Math.max(start,t)>s.gapMs;
    }
    if(!agent)continue;
    breakdown(agent.hours,'hour',data,({hour},part)=>{
      check(number(hour)<24 && midnight+hour*hourMs<end && midnight+(hour+1)*hourMs>start);
      add(hours[hour],part);
      hours[hour].available=true;
    });
    breakdown(agent.tools,'tool',data,({tool,last,lastFront},part)=>{
      check(slug(tool));
      const lower=Math.floor(start/60000)*60000;
      const at=instant(last);
      check(at>=lower && at<end && (lastFront!=null)===(part.frontOk>0));
      if(lastFront!=null)check(instant(lastFront)>=lower && instant(lastFront)<=at);
      const item=tools.get(tool)??{tool,...counts(),days:0,frontDays:0,last:null,lastFront:null};
      add(item,part);
      if(part.requests){item.days++;item.last=last}
      if(part.frontOk){item.frontDays++;item.lastFront=lastFront}
      tools.set(tool,item);
    });
  }
  return {overview,totals,hours,tools:[...tools.values()].sort(byRequests),first,until,measuredMs,sampled};
}

// Name-only history includes Googlebot media and unverified clients. The
// discovery feed began later and may have a different coverage window.
export function legacyGoogle(days) {
  const tools=new Map(),surfaces=new Map();
  let from=null,until=null,discoveryFrom=null,discoveryUntil=null,sampled=false;
  for(const row of ordered(days)){
    if(row.gap)continue;
    sampled ||= !!row.sampled;
    if(row.bots!=null) {
      check(Array.isArray(row.bots));
      windowOf(row.day,row.from,row.until);
      from??=row.from;
      until=row.until;
      const matched=row.bots.filter(r=>r.family==='Googlebot');
      check(matched.length<=1);
      const entries=matched.length?matched[0].tools:[];
      check(Array.isArray(entries));
      const seen=new Set();
      for(const {tool,requests,missing} of entries) {
        check(slug(tool) && !seen.has(tool) && number(missing)<=number(requests));
        seen.add(tool);
        const item=tools.get(tool)??{tool,requests:0,missing:0};
        item.requests=number(item.requests+requests);
        item.missing=number(item.missing+missing);
        tools.set(tool,item);
      }
    }
    if(row.discovery!=null) {
      check(Array.isArray(row.discovery));
      windowOf(row.day,row.discoveryFrom??row.from,row.until);
      discoveryFrom??=row.discoveryFrom??row.from;
      discoveryUntil=row.until;
      const seen=new Set();
      for(const {family,label,requests} of row.discovery) {
        if(family!=='Googlebot')continue;
        check(typeof label==='string' && /^[A-Za-z][A-Za-z -]{0,63}$/.test(label) && !seen.has(label));
        seen.add(label);
        surfaces.set(label,{label,requests:number((surfaces.get(label)?.requests??0)+number(requests))});
      }
    }
  }
  return {tools:[...tools.values()].sort(byRequests),surfaces:[...surfaces.values()].sort(byRequests),
    from,until,discoveryFrom,discoveryUntil,sampled};
}

// Group the latest verdict for each active URL under its registered tool.
// Keep the unchecked inventory separate from URLs Google says it knows.
export function inspectionGroups(pages,catalog) {
  const groups=new Map(),roots=new Map();
  for(const tool of catalog){
    if(tool.access!=='browser')continue;
    const url=tool.url??'/'+tool.id+'/';
    roots.set(url,tool.id);
  }
  for(const row of pages){
    if(!row[1])continue;
    const path=row[0],root=path.slice(0,path.indexOf('/',1)+1),id=roots.get(root);
    if(!id)continue;
    const group=groups.get(id)??{tool:id,front:null,total:0,checked:0,indexed:0,discovered:0,crawled:0,unknown:0,other:0};
    groups.set(id,group);
    group.total++;
    if(path===root)group.front=row;
    if(!row[2])continue;
    group.checked++;
    const reason=row[4]||'';
    if(row[3]==='PASS')group.indexed++;
    else if(/^Discovered\s*[-–—]\s*currently not indexed$/i.test(reason))group.discovered++;
    else if(/^Crawled\s*[-–—]\s*currently not indexed$/i.test(reason))group.crawled++;
    else if(/^URL is unknown to Google$/i.test(reason))group.unknown++;
    else group.other++;
  }
  return groups;
}
