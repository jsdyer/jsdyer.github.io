import {archivePath,classify} from './labels.mjs';

export const FIRST = '2026-12-25T07:09:07.000Z';
export const DAY = 86400000;
export const iso = ms => new Date(ms).toISOString();
export const dayOf = ms => iso(ms).slice(0,10);
export const LIMIT = 10000;
const cacheStates = new Set(['hit','miss','expired','bypass','dynamic','revalidated','stale',
  'updating','none','unknown','ignored','deferred','uncacheable','stream','none/unknown']);
function count(n) {
  if (typeof n==='string' && /^\d+$/.test(n)) n=Number(n);
  if (!Number.isSafeInteger(n) || n<0) throw Error('Bad analytics count');
  return n;
}
function index(list,key) {
  const entries=new Map(list.map(item=>[item[key],item]));
  return value=>{
    if (!entries.has(value)) {
      const item={[key]:value,requests:0};
      entries.set(value,item);
      list.push(item);
    }
    return entries.get(value);
  };
}
function add(row,field,value) { row[field]=(row[field]??0)+value; }
function byRequests(a,b) { return b.requests-a.requests; }

// Only after the existing declaration classifier has identified our job family.
export function jobName(ua) {
  if(/^CoolCodeCheck\/\d[^\r\n]{0,96}\(task\)/i.test(ua))return 'Browser tasks';
  if(/^CoolCodeCheck\/\d[^\r\n]{0,96}\(render\)/i.test(ua))return 'Render checks';
  if(/^CoolCode catalogue dates/i.test(ua))return 'Catalogue dates';
  if(/^CoolCode catalogue link audit/i.test(ua))return 'Link audit';
  if(/^CoolCode delivery check/i.test(ua))return 'Delivery checks';
  return 'Other checks';
}

// Private discovery record. Save only a fixed label and the program group
// already assigned to the request. A shape match cannot identify a referrer.
function surface(input, tool, watched, status) {
  if (input.length>8192) return 'Other request';
  const path=archivePath(input.split(/[?#]/,1)[0]);
  if(!path.startsWith('/') || /[%\\\x00-\x1f]/.test(path) || /(?:^|\/)\.{1,2}(?:\/|$)/.test(path))return 'Other request';
  if (path==='/robots.txt' || (tool && path==='/'+tool+'/robots.txt')) return 'Crawler rules';
  if (/^\/(?:[a-z0-9-]+\/)?sitemap(?:[._-][a-z0-9_-]+)?\.xml(?:\.gz)?$/i.test(path)) return 'Site map';
  if (path==='/' || path==='/index.html') return 'Home page';
  if (tool && (path==='/'+tool || path==='/'+tool+'/' || path==='/'+tool+'/index.html'))return 'Tool front page';
  if (status===404) {
    if (/^\/lakeprofiles\/[0-9a-f]{16}\/?$/.test(path))return 'Short lake record address';
    if (/^\/planetpapers\/(?:planets|records)\/[a-z0-9-]{1,100}\/?$/.test(path))return 'Short planet record address';
  }
  if (watched || /\.(?:jsonl?|csv|tsv|geojson|zip|gz|sqlite|parquet)(?:\.gz)?$/i.test(path))return 'Data file';
  if (/\.(?:jpe?g|png|svg|ico|avif|webp|css|js|mjs|woff2?|ttf|wasm|map)$/i.test(path))return 'Page asset';
  if (/\/$|\.html?$/i.test(path))return 'Other page';
  return 'Other request';
}

// An edge category qualifies a request. The software family is still a
// declaration; no client address, raw agent or raw path enters this breakdown.
const searchSurfaces=new Map([
  ['Home page','home'],['Tool front page','front'],['Other page','deep'],['Site map','maps'],
  ['Crawler rules','robots'],['Data file','data'],['Page asset','assets']
]);
const namedSearch=new Set(['Bingbot','Applebot','DuckDuckGo']);
export function searchFamily(family,agent) {
  if(namedSearch.has(family))return family;
  if(family==='Googlebot') {
    if(/\bGooglebot-(?:Image|Video|News)\b/i.test(agent))return 'Googlebot media';
    if(/(?:^|[\s(;,+])Googlebot(?=$|[\s/;,)])/i.test(agent))return 'Googlebot';
  }
  return 'Other search';
}
function responseGroup(code) {
  if(code===304)return 'unchanged';
  if(code===404)return 'missing';
  if(code===429)return 'rateLimited';
  return ['otherStatus','otherStatus','ok','redirect','client','server'][Math.floor(code/100)]??'otherStatus';
}

function searchInterval(report,rows,from,end) {
  if(!rows.length && !rows.verifiedGrouping)return null;
  // Missing grouping fields leave the whole interval uncovered. An empty
  // category string is a measured, unclassified request and can be skipped.
  for(const {dimensions:d} of rows) {
    if(typeof d?.verifiedBotCategory!=='string' || typeof d.datetimeMinute!=='string')return null;
    const at=Date.parse(d.datetimeMinute);
    if(!Number.isFinite(at)||at%60000 || at>=end || at+60000<=from)return null;
  }
  const stats=report.searchCrawl??={from:iso(from),until:iso(from),gapMs:0,sampled:false,agents:[]};
  stats.gapMs+=from-Date.parse(stats.until);
  stats.until=iso(end);
  const agent=index(stats.agents,'family'), groups=new Map();
  const hour=new Date(from).getUTCHours();
  return (d,family,id,label,n,bytes,code,sample)=>{
    stats.sampled ||= sample>1;
    if(d.verifiedBotCategory!=='Search Engine Crawler' || !n)return;
    const ua=d.userAgent.slice(0,1024).replace(/https?:\/\/[^\s;)]+/gi,'');
    const name=searchFamily(family,ua);
    const bot=agent(name);
    if(!groups.has(bot))groups.set(bot,{
      bucket:index(bot.hours??=[],'hour')(hour),
      tool:index(bot.tools??=[],'tool')
    });
    const {bucket,tool}=groups.get(bot), t=tool(id||'site');
    const at=iso(Date.parse(d.datetimeMinute));
    const resource=searchSurfaces.get(label)??'other', response=responseGroup(code);
    const fetched=d.clientRequestHTTPMethodName==='GET' && (response==='ok'||response==='unchanged');
    const device=name!=='Googlebot'?null:/\b(?:Android|Mobile|iPhone)\b/i.test(ua)?'phone':
      /\b(?:X11|Windows|Macintosh|Chrome\/|Desktop)\b/i.test(ua)?'desktop':null;
    for(const target of [bot,bucket,t]) {
      add(target,'requests',n);add(target,'bytes',bytes);
      add(target,resource,n);add(target,response,n);
      if(fetched && (resource==='front'||resource==='deep'))add(target,resource+'Ok',n);
      if(device)add(target,device,n);
    }
    if(!t.last || at>t.last)t.last=at;
    if(fetched && resource==='front' && (!t.lastFront || at>t.lastFront))t.lastFront=at;
  };
}

// Advance one contiguous, half-open UTC interval. Only finite labels pass
// through to storage. A report never contains client identifiers or samples.
export function advance(previous, from, end, rows, limited=false, labels=null) {
  const day=dayOf(from);
  if (end<=from || dayOf(end-1)!==day || !Array.isArray(rows) || rows.length>=LIMIT ||
      from!== (previous ? Date.parse(previous.until) : Math.max(Date.parse(FIRST),Date.parse(day))))
    throw Error('Invalid interval, discontinuity or truncated response');
  const r=previous??{day,from:iso(from),sampled:false,limited:false,requests:0,bytes:0,hits:0,
    missing:0,crawlers:0,large:0,tools:[],files:[],bots:[],countries:[],errors:[],statuses:[],cache:[],hours:[]};
  r.until=iso(end);
  r.partial=r.from!==iso(Date.parse(day)) || end!==Date.parse(day)+DAY;
  r.limited ||= limited;
  const tool=index(r.tools,'tool'), file=index(r.files,'path'), bot=index(r.bots,'family'),
    country=index(r.countries,'country'), error=index(r.errors,'kind'), status=index(r.statuses,'status'),
    cache=index(r.cache,'status'), hour=index(r.hours,'hour')(iso(from).slice(11,13));
  if (Math.floor(from/3600000)!==Math.floor((end-1)/3600000)) throw Error('Window spans two hours');
  r.checksFrom??=iso(from);
  const job=index(r.checks??=[],'job');
  r.discoveryFrom??=iso(from);
  const discovery=new Map((r.discovery??=[]).map(row=>[row.label+'|'+row.family,row]));
  const search=limited?null:searchInterval(r,rows,from,end);
  const nested=new Map();
  for (const row of rows) {
    const d=limited?row:row.dimensions;
    const n=count(limited?row.requests:row.count), bytes=count(limited?row.bytes:row.sum.edgeResponseBytes);
    const code=count(d.edgeResponseStatus), sample=Number(limited?row.sampleInterval:row.avg.sampleInterval);
    if (!(sample>=1) || !Number.isFinite(sample) || typeof d.clientRequestPath!=='string' ||
        typeof d.userAgent!=='string' || (!limited && (!d.clientRequestHTTPMethodName ||
        typeof d.cacheStatus!=='string'||typeof d.clientCountryName!=='string'))) throw Error('Missing analytics field');
    r.sampled ||= sample>1;
    const {tool:id,file:path,watched,family,kind}=classify(d.clientRequestPath,d.userAgent,code);
    labels?.push({tool:id,family});
    const missing=code===404?n:0, crawlers=family?n:0;
    const state=cacheStates.has(d.cacheStatus)?d.cacheStatus:'unknown';
    const hits=state==='hit'?n:0;
    for(const target of [r,hour]) {
      add(target,'requests',n);add(target,'bytes',bytes);add(target,'missing',missing);
      add(target,'crawlers',crawlers);add(target,'large',watched?n:0);
    }
    // Only release a full day of these counters when all 24 hours agree
    // with the independent daily checks total.
    if(family==='CoolCode checks')add(hour,'checks',n);
    const label=surface(d.clientRequestPath,id,watched,code);
    search?.(d,family,id,label,n,bytes,code,sample);
    const program=family || 'No recognised name';
    const key=label+'|'+program;
    let group=discovery.get(key);
    if (!group) {
      group={label,family:program,requests:0,bytes:0,missing:0};
      discovery.set(key,group);
      r.discovery.push(group);
    }
    add(group,'requests',n);add(group,'bytes',bytes);add(group,'missing',missing);
    add(status(code),'requests',n);
    if (!r.limited) {
      add(r,'hits',hits);
      add(cache(state),'requests',n);
      const c=country(/^[A-Z]{2}$/.test(d.clientCountryName)?d.clientCountryName:'XX');
      add(c,'requests',n);add(c,'bytes',bytes);
    }
    if (code===404) {
      const category=error(kind||'other');
      add(category,'requests',n);add(category,'crawlers',crawlers);
    }
    if (id) {
      const t=tool(id);
      add(t,'requests',n);add(t,'bytes',bytes);add(t,'crawlers',crawlers);add(t,'missing',missing);
      if (!r.limited) add(t,'hits',hits);
    }
    if (path) {
      const f=file(path);
      f.watched=watched;
      // Only the reviewed inventory can link a named agent to a file.
      if (watched && family) {
        f.agents??=[];
        if(!nested.has(f)) nested.set(f,index(f.agents,'family'));
        add(nested.get(f)(family),'requests',n);
      }
      add(f,'requests',n);add(f,'bytes',bytes);add(f,'crawlers',crawlers);add(f,'missing',missing);
      if (!r.limited) {
        const method=d.clientRequestHTTPMethodName;
        add(f,'hits',hits);add(f,'gets',method==='GET'?n:0);add(f,'heads',method==='HEAD'?n:0);
        add(f,'partialGets',method==='GET'&&code===206?n:0);
      }
    }
    if(family==='CoolCode checks'){
      const j=job(jobName(d.userAgent));
      add(j,'requests',n);add(j,'bytes',bytes);
      if(!r.limited)add(j,'hits',hits);
    }
    if (family) {
      const b=bot(family);
      add(b,'requests',n);add(b,'bytes',bytes);add(b,'large',watched?n:0);add(b,'missing',missing);
      b.tools??=[];
      if (id) {
        if(!nested.has(b)) nested.set(b,index(b.tools,'tool'));
        const bt=nested.get(b)(id);
        add(bt,'requests',n);add(bt,'missing',missing);
      }
    }
  }
  if(r.limited) {
    for(const j of r.checks)j.hits=null;
    r.hits=null;r.cache=[];r.countries=[];
    for(const t of r.tools)t.hits=null;
    for(const f of r.files)f.hits=f.gets=f.heads=f.partialGets=null;
  }
  return r;
}

// No host, country, network, time of day, arbitrary request target or
// cross-filtering data crosses this boundary. Never release a small residual.
export const automatic=new Set(['Googlebot','Bingbot','OAI-SearchBot','GPTBot','ClaudeBot','Claude-SearchBot',
  'PerplexityBot','Amazonbot','Amzn-SearchBot','Applebot','Bytespider','Common Crawl','Internet Archive',
  'DuckDuckGo','ShapBot','MirendilBot','RiverBot']);
export const omit=new Set(['site','robotwatch','noticeguide','pwncheck-kanon']);
export function release(r) {
  const bots=[];
  for (const b of r.bots) {
    if(b.requests<10) continue;
    const safe=n=>n===0 || n>=10;
    const publish=n=>safe(n)&&safe(b.requests-n)?n:null;
    const tools=[];
    let left=b.requests;
    if(automatic.has(b.family)) for(const {tool,requests} of [...b.tools].sort(byRequests)) {
      if(!omit.has(tool) && requests>=10 && safe(left-requests)) {
        tools.push({tool,requests});left-=requests;
      }
      if(tools.length===30) break;
    }
    bots.push({family:b.family,requests:b.requests,bytes:b.bytes,large:publish(b.large),missing:publish(b.missing),tools});
  }
  const packet={day:r.day,sampled:r.sampled,partial:r.partial,bots:bots.sort(byRequests)};
  const own=bots.find(b=>b.family==='CoolCode checks');
  if(own && r.checks) {
    let left=own.requests;
    packet.checks=[];
    packet.checksPartial=r.checksFrom!==r.from;
    for(const {job,requests,bytes} of [...r.checks].sort(byRequests)) {
      if(requests<10 || (left!==requests && left-requests<10))continue;
      packet.checks.push({job,requests,bytes});
      left-=requests;
    }
  }
  return packet;
}
