// One small scheduled projection. Public requests only read saved totals.
const headers = {
  'Access-Control-Allow-Origin':'https://coolcode.ca',
  'X-Robots-Tag':'noindex, nofollow',
  'X-Content-Type-Options':'nosniff',
};
function validDay(day) {
  return typeof day==='string' && /^\d{4}-\d\d-\d\d$/.test(day) &&
    Number.isFinite(Date.parse(day)) && new Date(day).toISOString().slice(0,10)===day;
}
function totals(row) {
  if (row?.first===null && row.last===null && row.views===null) return null;
  if (!Number.isSafeInteger(row?.views) || row.views < 0 ||
      !validDay(row.first) || !validDay(row.last) || row.first>row.last) throw Error();
  return {first:row.first,last:row.last,views:row.views};
}

const saved=`SELECT p.first,p.last,p.views,p.fFirst,p.fLast,p.fViews,
  c.first AS oFirst,c.last AS oLast,c.kept AS oViews,c.checked
  FROM public_page_totals p LEFT JOIN counter_snapshot c
    ON c.id=1 AND c.kept>=0 AND min(c.toolShort,c.toolDistributed,c.siteShort,c.siteDistributed)>=0
    AND c.kept+c.toolShort+c.toolDistributed+c.siteShort+c.siteDistributed=c.eligible
  WHERE p.id=1`;
function subset(parent,first,last,views){
  try {
    const s=totals({first,last,views});
    if(s && first>=parent.first && last<=parent.last && views<=parent.views)return s;
  } catch {}
  return null;
}
export default {
  async fetch(request,env,ctx){
    const url=new URL(request.url);
    if(url.pathname!=='/total'||url.search||request.method!=='GET')
      return new Response(null,{status:404,headers});
    try {
      const key=new Request(url.origin+'/total-v7');
      const hit=await caches.default.match(key);
      if(hit)return hit;
      const r=await env.COUNTS.prepare(saved).first();
      const raw=totals(r);
      if(!raw)throw Error();
      const filtered=subset(raw,r.fFirst,r.fLast,r.fViews);
      let opens=subset(filtered||raw,r.oFirst,r.oLast,r.oViews);
      if(opens && Number.isSafeInteger(r.checked) && r.checked>=0 && r.checked<=Math.floor(Date.now()/60000)){
        const checked=new Date(r.checked*60000).toISOString();
        opens=opens.last<=checked.slice(0,10)?{...opens,checked}:null;
      }else opens=null;
      const result=Response.json({...raw,filtered,opens},
        {headers:{...headers,'Cache-Control':'public, max-age=60'}});
      ctx.waitUntil(caches.default.put(key,result.clone()));
      return result;
    }catch{
      return new Response(null,{status:503,headers:{...headers,'Cache-Control':'no-store'}});
    }
  }
};
