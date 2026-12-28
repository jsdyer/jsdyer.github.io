import {firstDay} from './edge-model.mjs';
const DAY=86400000;
const watchStart='2026-12-28';
const studyStart='2026-12-27';
const iso=ms=>new Date(ms).toISOString().slice(0,10);
const n=v=>v.toLocaleString('en-CA');
export const patterns={
  sitemap:{label:'Sitemap preference',caseId:'2026-12-25-shapbot',name:'ShapBot',
    rule:'A name reaches at least 90% of listed records and at most 5% of unlisted records in Flight Weather, Gambling Regulator Watch or Lake Profiles.'},
  boundary:{label:'Provincial border',caseId:'2026-12-26-perplexitybot',name:'PerplexityBot',
    rule:'A name reaches at least 80% of Manitoba’s 594 stocking histories and at most 5% of Ontario’s 2,125.'},
  rhythm:{label:'Regular rules checks',caseId:'2026-12-26-riverbot',name:'RiverBot',
    rule:'A name checks robots.txt in at least ten different minutes. The median gap is at least five minutes. Two thirds or more of the gaps fall within 10% of the median or two minutes, whichever is larger.'},
  split:{label:'Different routes',caseId:'2026-12-26-planet-papers',name:'GPTBot & OAI-SearchBot',
    rule:'In one UTC quarter hour, two names each make at least 50 successful page requests. One sends at least 90% to the front page. The other sends at most 60% there and reaches at least ten records. We keep the busiest qualifying block for each pair and tool. This checks the three sitemap directories plus Import Trail, Lightkeeper and Planet Papers.'},
  continuous:{label:'Near-continuous activity',caseId:'2026-12-26-meta-webindexer',name:'meta-webindexer',chart:'rhythm',
    rule:'A name appears in at least 720 minutes and at least 99% of the minutes observed in the last 24 hours. One or many requests in a minute count equally.'},
  pauses:{label:'Paired pauses',caseId:'2026-12-26-seranking',name:'SERankingBacklinksBot',chart:'rhythm',
    rule:'Two gaps of 45 to 120 minutes differ by at most five minutes in the last 24 hours. We require at least 30 active minutes before, between and after the gaps. The second gap must end on the selected UTC day. Sampling can make a gap look longer.'},
  render:{label:'Pages and files',caseId:'2026-12-26-baiduspider',name:'Baiduspider & Baiduspider-render',chart:'rhythm',
    rule:'Both names make at least 20 requests. At least 80% of Baiduspider requests target pages and at least 80% of Baiduspider-render requests target JSON or scripts. Paths include all response codes and cannot show whether a script ran.'},
  backoff:{label:'Pause after an error',caseId:'2026-12-26-seranking-errors',name:'SERankingBacklinksBot',chart:'study',from:studyStart,partialStart:true,
    rule:'A name makes at least 20 requests in the 15 minutes ending with a 4xx or 5xx response. Its next request appears 15 minutes to six hours later. We show the longest qualifying pause ending that UTC day. Silence does not prove the error caused it.'},
  batches:{label:'Similar bursts',caseId:'2026-12-26-mj12bot',name:'MJ12bot',chart:'study',from:studyStart,partialStart:true,
    rule:'Look for at least three completed bursts of 40 or more requests. More than two minutes of silence separates bursts. The largest has at most 10% more requests than the smallest. We keep the group with the most bursts, then the most requests.'},
  cutoff:{label:'Same stopping point',caseId:'2026-12-26-ahrefsbot',name:'AhrefsBot',chart:'study',from:studyStart,partialStart:true,
    rule:'At least two passes include the same child sitemap in their final second. We cannot order requests within that second. Each starts with a successful GET of the sitemap index, reaches at least 20 distinct child sitemaps with successful GETs and closes after more than two minutes without a sitemap request.'},
  redirect:{label:'Redirect pairs',caseId:'2026-12-26-keenable-redirects',name:'KeenableBot',chart:'study',from:studyStart,partialStart:true,
    rule:'At least 50 GET requests for tool paths without a trailing slash receive a 301, 302, 303, 307 or 308. At least 80% pair with a 200 GET for that path plus a slash under the same name in the same second or the next two. We pair observations one to one before sample weighting. Timing alone cannot identify the client.'},
  outside:{label:'Outside the sitemap',caseId:'2026-12-28-airport-gap',name:'SE Ranking & MirendilBot',chart:'watch',from:watchStart,
    rule:'The same name reaches at least 100 distinct records outside a directory’s sitemap and none inside it on a UTC day. We compare successful GETs with the fixed December 25 lists for Flight Weather, Gambling Regulator Watch and Lake Profiles. Missing requests can create a gap.'},
  focus:{label:'One-tool concentration',caseId:'2026-12-27-ix-ledger',name:'GPTBot',chart:'watch',from:watchStart,partialStart:true,
    rule:'One tool receives at least 1,000 HTTP requests and at least 80% of all requests under one reported name that UTC day. This includes requests for files. Different searches can share a path.'},
  clock:{label:'Sitemap clock',caseId:'2026-12-28-sitemap-clock',name:'SeltzSitemapFetcher & AhrefsBot',chart:'watch',from:watchStart,
    rule:'At least three consecutive sitemap passes start at regular intervals during a UTC day. Gaps between starts must be within a minute of the same interval, from 5 to 720 minutes. Each pass starts at the root sitemap, reaches at least 20 distinct child sitemaps and closes after over two quiet minutes.'},
  self:{label:'Browser task share',caseId:'2026-12-27-browser-tasks',name:'CoolCode checks',chart:'watch',from:watchStart,partialStart:true,
    rule:'Browser tasks account for at least 10,000 requests and at least 40% of all requests labelled as CoolCode checks on the same UTC day. One test can fetch many files. These counts measure requests, and the labels can be copied.'}
};
export const tools={lakeprofiles:'Lake Profiles',gamblingregulatorwatch:'Gambling Regulator Watch',flightweather:'Flight Weather',
  importtrail:'Import Trail',lightkeeper:'Lightkeeper',planetpapers:'Planet Papers'};
const outsideSize={flightweather:2880,gamblingregulatorwatch:4217,lakeprofiles:192};
export function toolLabel(s) {
  if(s.tool===null)return s.kind==='rhythm'?'robots.txt':'Sitewide';
  return s.tool==='ix-ledger'?'IX Ledger':Object.hasOwn(tools,s.tool)?tools[s.tool]:s.tool;
}
export function fortnight(end) {
  const t=Date.parse(end);
  if (!Number.isFinite(t) || iso(t)!==end || end<firstDay) throw Error('Invalid end date');
  return {start:iso(Math.max(Date.parse(firstDay),t-13*DAY)),end};
}
function validStudy(s,day) {
  if(day<studyStart || s.tool!==null || s.other!==null)return false;
  const {volume,metric}=s;
  if(s.kind==='backoff')return volume>=20 && metric>=900 && metric<=21600;
  if(s.kind==='batches')return metric>=3 && volume>=40*metric;
  if(s.kind==='cutoff')return metric>=2 && volume>=20*metric;
  return s.kind==='redirect' && volume>=50 && [80,90,100].includes(metric);
}
function validWatch(s,day) {
  const {kind,other,tool,volume,metric,family}=s;
  if(day<watchStart || other!==null || !family || (family==='CoolCode checks')!==(kind==='self'))return false;
  if(kind==='outside')return Object.hasOwn(outsideSize,tool) && volume>=100 &&
    volume<=outsideSize[tool] && metric===10*Math.floor(10*volume/outsideSize[tool]);
  if(kind==='focus')return typeof tool==='string' && /^[a-z0-9][a-z0-9-]{0,79}$/.test(tool) &&
    volume>=1000 && [80,90,100].includes(metric);
  if(tool!==null)return false;
  if(kind==='clock')return volume>=3 && metric>=5 && metric<=720;
  return kind==='self' && volume>=10000 && metric>=40 && metric<=100 && metric%10===0;
}
export function captures(packet,range) {
  if (packet?.version!==1 || packet.start!==range.start || packet.end!==range.end ||
      !Array.isArray(packet.days) || !Array.isArray(packet.cases)) throw Error('Unexpected pattern report');
  const seen=new Map();
  for (const row of packet.days) {
    if (!row || seen.has(row.day) || typeof row.day!=='string' || row.day<range.start || row.day>range.end ||
        iso(Date.parse(row.day))!==row.day || !Number.isSafeInteger(row.through) || row.through<=Date.parse(row.day) ||
        row.through>Date.parse(row.day)+DAY || !Array.isArray(row.signals)) throw Error('Invalid day');
    for (const s of row.signals) {
      if (!Object.hasOwn(patterns,s.kind) || typeof s.family!=='string' ||
          (s.tool!==null && s.kind!=='focus' && !Object.hasOwn(tools,s.tool)) || typeof s.active!=='boolean' ||
          ![s.firstSeen,s.lastSeen,s.volume,s.metric].every(Number.isSafeInteger) ||
          s.lastSeen>row.through || s.firstSeen>s.lastSeen || (s.lastSeen===row.through)!==s.active)
        throw Error('Invalid match');
      if(patterns[s.kind].chart==='watch' && !validWatch(s,row.day))throw Error('Invalid watch match');
      if(patterns[s.kind].chart==='study' && !validStudy(s,row.day))throw Error('Invalid study match');
    }
    seen.set(row.day,row);
  }
  const result=[];
  for(let t=Date.parse(range.start);t<=Date.parse(range.end);t+=DAY)
    result.push(seen.get(iso(t))??{day:iso(t),missing:true,signals:[]});
  return result;
}
export function filtered(days,kind,name) {
  const start=patterns[kind]?.from;
  return days.map(d=>{
    if(start && d.day<start)return {...d,missing:true,beforeStart:true,signals:[]};
    return {...d,signals:d.signals.filter(s=>(!kind || kind===s.kind) && (!name || name===s.family || name===s.other))
      .sort((a,b)=>Number(b.active)-Number(a.active)||b.firstSeen-a.firstSeen||b.volume-a.volume)};
  });
}
export function identity(day,s) {
  return [day,s.kind,s.family,s.other,s.tool].join('|');
}
export function describe(s) {
  const gap=s.metric===100?'100 percentage points':s.metric+' to under '+(s.metric+10)+' percentage points';
  const share=s.metric===100?'100%':s.metric+'% to under '+(s.metric+10)+'%';
  switch(s.kind) {
    case 'outside': return n(s.volume)+' of '+n(outsideSize[s.tool])+' unlisted records reached. No listed records observed.';
    case 'focus': return n(s.volume)+' HTTP requests to this tool made up '+share+' of the requests under this name.';
    case 'clock': return n(s.volume)+' sitemap passes. Starts were about '+n(s.metric)+' minutes apart (±1 minute).';
    case 'self': return n(s.volume)+' browser task requests made up '+share+' of requests labelled as CoolCode checks.';
    case 'sitemap': return n(s.volume)+' distinct records. Coverage of listed pages exceeded unlisted coverage by '+gap+'.';
    case 'boundary': return n(s.volume)+' distinct stocking histories. Manitoba coverage exceeded Ontario coverage by '+gap+'.';
    case 'rhythm': return 'Checks in '+n(s.volume)+' distinct minutes. The median gap was '+n(s.metric)+' minutes.';
    case 'split': return n(s.volume)+' successful page requests in a quarter hour. '+s.family+' sent a greater share to the tool’s front page than '+s.other+' did. The gap was '+gap+'.';
    case 'continuous': return 'Requests in '+n(s.volume)+' of '+n(s.metric)+' minutes observed up to this check. '+n(s.metric-s.volume)+(s.metric-s.volume===1?' minute':' minutes')+' with no observed requests.';
    case 'pauses': return 'Two gaps without observed requests lasted '+n(s.volume)+' and '+n(s.metric)+' minutes. Activity resumed after each.';
    case 'backoff': return n(s.volume)+' requests in the 15 minutes ending with an error. The longest pause that followed lasted '+Math.floor(s.metric/60)+' min '+(s.metric%60)+' s.';
    case 'batches': return n(s.metric)+' similar bursts totalled '+n(s.volume)+' requests. The largest was within 10% of the smallest.';
    case 'cutoff': return n(s.metric)+' passes included the same child sitemap in their final second. They covered '+n(s.volume)+' child sitemaps, counting each once per pass.';
    case 'redirect': return (s.metric===100?'100%':s.metric+'% to under '+(s.metric+10)+'%')+' of '+n(s.volume)+' redirects paired with a successful request for the path plus a slash within two seconds.';
    case 'render': return n(s.volume)+' requests across both names. The share targeting pages was higher for '+s.family+' than for '+s.other+' by '+gap+'.';
  }
}
