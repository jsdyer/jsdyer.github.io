import {BlockList,isIP} from 'node:net';
import {createHash} from 'node:crypto';
import {existsSync,readFileSync} from 'node:fs';
import {d1} from './sqlite.mjs';

// https://api.cloudflare.com/client/v4/ips  (verify on every install).
// Apache overwrites x-cc-peer with CONN_REMOTE_ADDR even behind mod_remoteip.
const proxy=new BlockList();
for(const cidr of ('173.245.48.0/20 103.21.244.0/22 103.22.200.0/22 103.31.4.0/22 141.101.64.0/18 '+
 '108.162.192.0/18 190.93.240.0/20 188.114.96.0/20 197.234.240.0/22 198.41.128.0/17 '+
 '162.158.0.0/15 104.16.0.0/13 104.24.0.0/14 172.64.0.0/13 131.0.72.0/22 '+
 '2400:cb00::/32 2606:4700::/32 2803:f800::/32 2405:b500::/32 2405:8100::/32 2a06:98c0::/29 2c0f:f248::/32').split(' ')){
  const [ip,bits]=cidr.split('/');
  proxy.addSubnet(ip,Number(bits),isIP(ip)===6?'ipv6':'ipv4');
}
const origin='https://coolcode.ca';
export function trustedPeer(peer){
  const version=isIP(peer);
  return !!version && proxy.check(peer,version===6?'ipv6':'ipv4');
}
const cors={'Access-Control-Allow-Origin':origin,'Access-Control-Allow-Methods':'POST, GET, OPTIONS',
 'Access-Control-Allow-Headers':'Content-Type','Access-Control-Expose-Headers':'X-CoolCode-Referral',
 'Cache-Control':'no-store','X-Content-Type-Options':'nosniff'};
const reply=(status,headers={})=>new Response(null,{status,headers:{...cors,...headers}});
// The only upstream is the public poll GET. Reject new or personal fields
// before sharing a snapshot. Nothing in the original request is forwarded.
function publicPoll(data){
  const exact=(obj,keys)=>obj && typeof obj==='object' && !Array.isArray(obj) &&
    Object.keys(obj).length===keys.length && keys.every(k=>Object.hasOwn(obj,k));
  const text=(s,n)=>typeof s==='string' && s.length<=n;
  const id=s=>text(s,64) && /^[a-z0-9-]+$/.test(s);
  const ids=list=>Array.isArray(list) && list.length<=4 && list.every(id);
  if(!exact(data,['active','settings','v2']))return false;
  const {active:p,settings:s,v2}=data;
  if(!exact(s,['announcement','links']) || !text(s.announcement,400) ||
    !Array.isArray(s.links) || s.links.length>3 || !s.links.every(link=>exact(link,['title','url']) &&
      text(link.title,70) && text(link.url,500)) || !exact(v2,['opening','shortcuts','tools']) ||
    !id(v2.opening) || !ids(v2.shortcuts) || !ids(v2.tools))return false;
  if(p===null)return true;
  if(!exact(p,['poll','title','options','manual','created','closed','counts']) ||
    !id(p.poll) || !text(p.title,140) || !text(p.created,40) || p.closed!==null ||
    !Array.isArray(p.options) || p.options.length<2 || p.options.length>8 ||
    !p.options.every(o=>exact(o,['id','label']) && id(o.id) && text(o.label,90)))return false;
  const keys=p.options.map(o=>o.id);
  return new Set(keys).size===keys.length && [p.counts,p.manual].every(tally=>
    exact(tally,keys) && keys.every(k=>Number.isSafeInteger(tally[k]) && tally[k]>=0));
}

export function pollReader(get=fetch,now=Date.now,observe){
  let pending,snapshot,at,next=0;
  async function refresh(){
    let res;
    try{
      res=await get('https://coolcode-visitor-api.jeffdyer.workers.dev/poll',{
        method:'GET',redirect:'error',credentials:'omit',signal:AbortSignal.timeout(3000),
        headers:{Origin:origin,Accept:'application/json','User-Agent':'CoolCodePublicPoll/1.0 (+https://coolcode.ca/)'}});
    }finally{
      // Only actual refresh attempts, never the number of callers sharing one.
      try{observe?.(res?.status||0);}catch{ /* Diagnostics cannot delay serving a saved snapshot. */ }
    }
    if(res.status!==200 || !/^application\/json(?:;|$)/i.test(res.headers.get('Content-Type')||'')){
      await res.body?.cancel();
      return;
    }
    let length=0;
    const chunks=[];
    for await(const chunk of res.body){
      length+=chunk.length;
      if(length>16384)return;
      chunks.push(chunk);
    }
    const data=JSON.parse(Buffer.concat(chunks).toString());
    if(publicPoll(data)){
      snapshot=data;
      at=now();
    }
  }
  return async()=>{
    if(!pending && now()>=next){
      next=now()+300000;
      pending=refresh().catch(()=>{}).finally(()=>{pending=null;});
    }
    await pending;
    const age=now()-at;
    if(!snapshot || age>1800000 || age<0)return reply(503);
    return Response.json({...snapshot,ageSeconds:Math.floor(age/1000)},{headers:cors});
  };
}

export function publicRoutes(store,config,visitor,plan,preview){
  let cache,until=0,db;
  const poll=pollReader(fetch,Date.now,status=>store.traffic?.refresh(status));
  // The preview module also runs at the edge. Its only cache entry here is
  // an aggregate /total response with a short lifetime.
  globalThis.caches={default:{match:async()=>Date.now()<until?cache?.clone():undefined,
    put:async(_key,response)=>{cache=response;until=Date.now()+60000;}}};
  return async(path,method,headers,raw)=>{
    if(!trustedPeer(headers['x-cc-peer']))return reply(403);
    if(headers.origin && headers.origin!==origin)return reply(403);
    if(method==='OPTIONS')return reply(204);
    if(path==='/poll')return method==='GET' && !raw ? poll() : reply(405);
    if(!store.ready())return reply(503);
    db??=d1(store.db);
    if(path==='/total'&&method==='GET'){
      return preview.fetch(new Request('https://intake.coolcode.ca/total'),{COUNTS:db},{waitUntil(){}});
    }
    if(path!=='/event'||method!=='POST')return reply(405);
    if(headers.origin!==origin)return reply(403);
    if(headers.dnt==='1'||headers['sec-gpc']==='1')return reply(204);
    const client=headers['cf-connecting-ip'];
    if(!isIP(client))return reply(403);
    const id=/^text\/plain;\s*cc=([0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12})$/i.exec(headers['content-type']||'')?.[1];
    if(!id||Buffer.byteLength(raw)>1000)return reply(400);
    if(!existsSync(config+'/reach')||!existsSync(store.dir+'/reach.sha256'))return reply(503);
    const key=readFileSync(config+'/reach','utf8').trim();
    if(createHash('sha256').update(key).digest('hex')!==readFileSync(store.dir+'/reach.sha256','utf8').trim())return reply(503);
    let input;
    try{input=JSON.parse(raw);}catch{return reply(400);}
    if(!input||typeof input!=='object'||Array.isArray(input))return reply(400);
    // Match the Worker classifier's input budget. Preserve only the subrequest
    // marker so crawler range checks never attribute a Worker IP to a visitor.
    const request=new Request(origin+'/event',{method:'POST',headers:{Origin:origin,
      'CF-Connecting-IP':client,'User-Agent':(headers['user-agent']||'').slice(0,1024),
      ...(headers['cf-worker']!==undefined?{'CF-Worker':'1'}:{})}});
    const asn=headers['x-cc-asn'],verified=headers['x-cc-verified'];
    if(!/^[0-9]{1,10}$/.test(asn)||Number(asn)>4294967295||!['true','false'].includes(verified))return reply(503);
    request.cf={country:headers['cf-ipcountry'],asn:Number(asn),botManagement:{verifiedBot:verified==='true'}};
    const {result,items,limit,pulse}=await plan(request,{DB:db,TOOL_REACH_KEY:key,REPORTING_VPS:visitor},input);
    if(items.length){
      const ack=store.enqueue({id:id.toLowerCase(),items,limit,pulse});
      if(ack.limited)return reply(429);
      await store.pump();
    }
    return reply(result.status||204,result.headers);
  };
}
