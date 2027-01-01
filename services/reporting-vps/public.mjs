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
const cors={'Access-Control-Allow-Origin':origin,'Access-Control-Allow-Methods':'POST, GET, OPTIONS',
 'Access-Control-Allow-Headers':'Content-Type','Access-Control-Expose-Headers':'X-CoolCode-Referral',
 'Cache-Control':'no-store','X-Content-Type-Options':'nosniff'};
const reply=(status,headers={})=>new Response(null,{status,headers:{...cors,...headers}});
export function publicRoutes(store,config,visitor,plan,preview){
  let cache,until=0,db;
  // The preview module also runs at the edge. Its only cache entry here is
  // an aggregate /total response with a short lifetime.
  globalThis.caches={default:{match:async()=>Date.now()<until?cache?.clone():undefined,
    put:async(_key,response)=>{cache=response;until=Date.now()+60000;}}};
  return async(path,method,headers,raw)=>{
    const peer=headers['x-cc-peer'];
    if(!isIP(peer)||!proxy.check(peer,isIP(peer)===6?'ipv6':'ipv4'))return reply(403);
    if(headers.origin && headers.origin!==origin)return reply(403);
    if(method==='OPTIONS')return reply(204);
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
