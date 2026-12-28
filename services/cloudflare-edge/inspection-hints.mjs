// Dedicated to the private inspection planner. No parameters or arbitrary
// analytics queries, no D1 writes and no change to the public projections.
import {zoneRows} from './collector.mjs';
import {classify} from './labels.mjs';
import {FIRST,iso,searchFamily} from './history.mjs';

const query=`query Rechecks($zone:String!, $start:Time!, $end:Time!){
 viewer{zones(filter:{zoneTag:$zone}){httpRequestsAdaptiveGroups(limit:5000,
 filter:{datetime_geq:$start,datetime_lt:$end,requestSource:"eyeball",
 clientRequestHTTPHost:"coolcode.ca",clientRequestHTTPMethodName:"GET",
 verifiedBotCategory:"Search Engine Crawler",userAgent_like:"%Googlebot%"}) {
 dimensions{datetimeMinute clientRequestPath userAgent edgeResponseStatus}
 avg{sampleInterval}}}}}`;
const headers={'Cache-Control':'private, no-store','X-Content-Type-Options':'nosniff'};
const hour=3600000;
async function fingerprint(text){
  const digest=await crypto.subtle.digest('SHA-256',new TextEncoder().encode(text));
  return Array.from(new Uint8Array(digest),b=>b.toString(16).padStart(2,'0')).join('');
}
export async function inspectionHints(request,env,now=Date.now(),read=zoneRows){
  const key=/^Bearer ([a-f0-9]{64})$/.exec(request.headers.get('Authorization')||'')?.[1];
  if(request.method!=='GET'||new URL(request.url).search||!key||
      await fingerprint(key)!==env.INSPECTION_HINT_DIGEST)
    return new Response('Not found',{status:404,headers});
  const end=Math.floor(now/60000)*60000-8*60000;
  const start=Math.max(Date.parse(FIRST),end-72*hour);
  const hits=new Map();
  let sampled=false;
  try{
    // Four-hour windows reduce adaptive sampling. Keep concurrency bounded.
    for(let base=start;base<end;base+=12*hour){
      const windows=[];
      for(let from=base;from<Math.min(end,base+12*hour);from+=4*hour){
        const stop=Math.min(from+4*hour,end);
        windows.push((async()=>{
          const rows=await read(env,{start:iso(from),end:iso(stop)},query,'httpRequestsAdaptiveGroups');
          if(!Array.isArray(rows)||rows.length>=5000)throw Error('truncated');
          for(const {dimensions:d,avg} of rows){
            const path=d.clientRequestPath,code=d.edgeResponseStatus,at=Date.parse(d.datetimeMinute);
            if(!Number.isFinite(at)||at%60000||at>=stop||at+60000<=from||
               typeof path!=='string'||typeof d.userAgent!=='string'||!(avg?.sampleInterval>=1))
              throw Error('incomplete');
            sampled ||= avg.sampleInterval>1;
            if(!/^\/(?!\/)/.test(path)||/[?#\\\s]/.test(path)||path.length>2048||
               !(code>=200&&code<300||code===304))continue;
            const ua=d.userAgent.slice(0,1024).replace(/https?:\/\/[^\s;)]+/gi,'');
            if(searchFamily(classify(path,d.userAgent,code).family,ua)!=='Googlebot')continue;
            const previous=hits.get(path);
            if(!previous||at>previous[0]||(at===previous[0]&&code<previous[1]))hits.set(path,[at,code]);
          }
        })());
      }
      await Promise.all(windows);
    }
    if(hits.size>10000)throw Error('size');
    const visits=await Promise.all([...hits].map(async([path,[at,code]])=>[await fingerprint(path),iso(at),code]));
    return Response.json({schema:1,from:iso(start),until:iso(end),sampled,visits},{headers});
  }catch{
    return new Response('Inspection hints unavailable',{status:503,headers});
  }
}
