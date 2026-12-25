// One-way reduction. The original request and headers exist only in memory.
import {classify} from './labels.mjs';
import {referralDomain} from '../../metrics/referral-site.mjs';

const categories=new Set(['Academic Research','Accessibility','Advertising & Marketing','Aggregator',
  'AI Assistant','AI Crawler','AI Search','Archiver','Feed Fetcher','Monitoring & Analytics',
  'Page Preview','Search Engine Crawler','Search Engine Optimization','Security','Social Media Marketing',
  'Webhooks','Other']);
const services=new Map([
  ['bic','Browser Integrity Check'],['waf','Web Application Firewall'],['firewallmanaged','Web Application Firewall'],
  ['firewallcustom','Web Application Firewall'],['firewallrules','Web Application Firewall'],
  ['botfight','Bot protection'],['botmanagement','Bot protection'],['sbfm','Bot protection'],
  ['ratelimit','Rate limiting'],['l7ddos','DDoS protection'],['dos','DDoS protection'],
  ...['ip','iprange','asn','country','zonelockdown','uablock'].map(k=>[k,'Access rules'])
]);
const unknown='No recognised name';
const hosts=new Set(['coolcode.ca','www.coolcode.ca']);
export const feeds=['verification','responses','firewall'];
const filter='datetime_geq:$start,datetime_lt:$end';
export function signalQuery(feed) {
  if(!feeds.includes(feed))throw Error('fields');
  const security=feed==='firewall';
  const conditions=filter+',requestSource:"eyeball",clientRequestHTTPHost_in:["coolcode.ca","www.coolcode.ca"]'+
    (feed==='responses'?',edgeResponseStatus_geq:400,edgeResponseStatus_lt:600':'');
  const dimensions=feed==='verification'?'verifiedBotCategory':'edgeResponseStatus clientRequestPath';
  const dataset=security?'firewallEventsAdaptive':'httpRequestsAdaptiveGroups';
  const limit=security?1000:5000;
  const fields=security?'clientRequestHTTPHost source clientAsn clientRefererHost userAgent clientRequestPath edgeResponseStatus':
    'count avg{sampleInterval} dimensions{userAgent '+dimensions+'}';
  const query='query Report($zone:String!, $start:Time!, $end:Time!) {viewer {zones(filter:{zoneTag:$zone}) {'+
    dataset+'(limit:'+limit+',filter:{'+(security?filter:conditions)+'}){'+fields+'}}}}';
  return {query,limit,dataset};
}
function integer(n,max=Number.MAX_SAFE_INTEGER) {
  if (typeof n==='string' && /^\d+$/.test(n))n=Number(n);
  if(!Number.isSafeInteger(n)||n<0||n>max)throw Error('fields');
  return n;
}
function referring(host) {
  if(!host)return 'Unknown';
  const domain=referralDomain(host.toLowerCase());
  return domain==='coolcode.ca'?'Internal':domain||'Other';
}
export function reduceSignal(feed,previous,start,end,rows) {
  const {limit}=signalQuery(feed);
  if(!Array.isArray(rows)||rows.length>=limit||!(end>start)||
    (previous && previous.until!==start)||start.slice(0,10)!==new Date(Date.parse(end)-1).toISOString().slice(0,10))
    throw Error('range');
  const security=feed==='firewall', verified=feed==='verification', metric=verified?'requests':'events';
  const out=previous?structuredClone(previous):{from:start,sampled:security,[metric]:0,
    ...(verified?{categories:[],byAgent:[]}:{kinds:[],agents:[],statuses:[],tools:[]}),
    ...(security?{networks:[],referrers:[]}:{})};
  out.until=end;
  const maps=new Map(), refs=new Map();
  function add(field,key,value,n,category) {
    const id=r=>category===undefined?r[key]:r[key]+'|'+r.category;
    if(!maps.has(field))maps.set(field,new Map(out[field].map(r=>[id(r),r])));
    const map=maps.get(field);
    const item={[key]:value,...(category===undefined?{}:{category}),[metric]:0};
    const k=id(item);
    if(!map.has(k)){out[field].push(item);map.set(k,item);}
    map.get(k)[metric]+=n;
  }
  for(const row of rows) {
    const d=security?row:row.dimensions;
    if(security && !hosts.has(d.clientRequestHTTPHost))continue;
    const n=security?1:integer(row.count);
    if(!security) {
      const interval=Number(row.avg?.sampleInterval);
      if(!Number.isFinite(interval)||interval<1)throw Error('fields');
      out.sampled ||= interval>1;
    }
    out[metric]+=n;
    if(typeof d.userAgent!=='string')throw Error('fields');
    if(verified) {
      const tag=d.verifiedBotCategory;
      if(typeof tag!=='string')throw Error('fields');
      const category=!tag?'Unclassified':categories.has(tag)?tag:'Other verified';
      add('categories','category',category,n);
      add('byAgent','family',classify('/',d.userAgent,200).family||unknown,n,category);
      continue;
    }
    const code=integer(d.edgeResponseStatus,999);
    if(typeof d.clientRequestPath!=='string'||(!security && (code<400||code>=600)))throw Error('fields');
    const {tool,family,kind}=classify(d.clientRequestPath,d.userAgent,code);
    add('agents','family',family||unknown,n);
    add('statuses','status',code,n);
    if(tool)add('tools','tool',tool,n);
    if(security) {
      add('kinds','kind',services.get(d.source)||'Other security service',n);
      add('networks','asn',integer(d.clientAsn||0,4294967295),n);
      const domain=referring(d.clientRefererHost);
      refs.set(domain,(refs.get(domain)||0)+1);
    } else add('kinds','kind',code===404?kind||'other':code<500?'client':'server',n);
  }
  for(const [domain,n] of refs) add('referrers','domain',
    n>=3||domain==='Internal'||domain==='Unknown'?domain:'Other',n);
  return out;
}

// Release only complete captures. A delayed query can fill a missing panel
// later. Never send its network, referrer, status, tool or individual event.
const safe=n=>n===0||n>=10;
export function publishSignals(r,packet) {
  for(const feed of feeds) {
    const data=r[feed];
    if(!data||data.until!==r.until)continue;
    const flags={partial:r.partial||data.from!==r.from,sampled:data.sampled};
    if(feed!=='verification') {
      let left=data.events;
      const kinds=[];
      for(const {kind,events} of [...data.kinds].sort((a,b)=>b.events-a.events)) {
        if(events>=10&&safe(left-events)){kinds.push({kind,events});left-=events;}
      }
      packet[feed]={...flags,events:safe(data.events)?data.events:null,kinds};
      continue;
    }
    const categories=[], byAgent=[], remaining=new Map();
    const families=new Map(packet.bots.map(b=>[b.family,b.requests]));
    let left=data.requests;
    for(const {category,requests} of [...data.categories].sort((a,b)=>b.requests-a.requests)) {
      if(requests<10||!safe(left-requests))continue;
      categories.push({category,requests});remaining.set(category,requests);left-=requests;
    }
    for(const {category,family,requests} of [...data.byAgent].sort((a,b)=>b.requests-a.requests)) {
      if(requests<10||family===unknown||!families.has(family)||!remaining.has(category))continue;
      const f=families.get(family)-requests,c=remaining.get(category)-requests;
      if(!safe(f)||!safe(c))continue;
      families.set(family,f);remaining.set(category,c);
      byAgent.push({category,family,requests});
    }
    packet.verification={...flags,categories,byAgent};
  }
  return packet;
}
