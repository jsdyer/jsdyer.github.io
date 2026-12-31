// Three public traffic totals. No per-tool counts, event collection, caller
// filters, visitor information or database writes.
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

// The filtered series begins on the first day with coverage, even if every
// load that day was flagged. Sum included loads directly, never infer past ones.
const recordedSQL = "SELECT MIN(day) AS first, MAX(day) AS last, SUM(total) AS views FROM counts WHERE type='pageview' AND day";
const filteredSQL = "SELECT MIN(day) AS first, MAX(day) AS last, SUM(total) AS views FROM traffic_screened_days WHERE day";
// The hourly visitor job has already reconciled tool and site evidence.
// Do not serve the old unreviewed total if the snapshot is absent or invalid.
async function reviewed(db,now){
  const row=await db.prepare(`SELECT first,last,kept AS views,checked FROM counter_snapshot
    WHERE id=1 AND kept>=0 AND min(toolShort,toolDistributed,siteShort,siteDistributed)>=0
    AND kept+toolShort+toolDistributed+siteShort+siteDistributed=eligible`).first();
  if(!Number.isSafeInteger(row?.checked)||row.checked<0||row.checked>Math.floor(now.getTime()/60000))return null;
  const checked=new Date(row.checked*60000).toISOString();
  const result=totals(row);
  if(!result||result.last>checked.slice(0,10))return null;
  return {...result,checked};
}
async function count(db, cache, origin, ctx, split, sql, name) {
  const older = new Request(origin + '/' + name + 'subtotal-v1/' + split);
  const cached = await cache.match(older);
  let past;
  if (cached) {
    const saved = await cached.json();
    past = saved===null ? null : totals(saved);
  } else {
    past = totals(await db.prepare(sql+' < ?').bind(split).first());
    ctx.waitUntil(cache.put(older, Response.json(past,{headers:{'Cache-Control':'public, max-age=86400'}})));
  }
  const recent = totals(await db.prepare(sql+' >= ?').bind(split).first());
  if (!past) return recent;
  if (!recent) return past;
  return totals({first:past.first,last:recent.last,views:past.views+recent.views});
}

export default {
  async fetch(request, env, ctx) {
    const url = new URL(request.url);
    if (url.pathname !== '/total' || url.search || request.method !== 'GET') {
      return new Response(null, {status:404, headers});
    }
    try {
      const key = new Request(url.origin + "/total-v6");
      const hit = await caches.default.match(key);
      if (hit) return hit;
      // Only raw and screened pageviews use the five-minute daily cutoff.
      // A reviewed day can change after that cutoff, including after a pause.
      const now = new Date();
      const split = (now.getUTCHours() || now.getUTCMinutes()>=5 ? now :
        new Date(now.getTime()-86400000)).toISOString().slice(0,10);
      const read = (sql,name) => count(env.COUNTS,caches.default,url.origin,ctx,split,sql,name);
      const [opens,filtered,row] = await Promise.all([
        reviewed(env.COUNTS,now).catch(()=>null),read(filteredSQL,'filtered-').catch(()=>null),
        read(recordedSQL,'')]);
      if (!row) throw Error();
      // Keep the original top-level contract for earlier pages and Admin.
      // A partial outage must never substitute the raw count for the filtered one.
      const valid = filtered && filtered.views<=row.views && filtered.first>=row.first && filtered.last<=row.last;
      const parent = valid ? filtered : row;
      const included = opens && opens.views<=parent.views && opens.first>=parent.first && opens.last<=parent.last;
      const result = Response.json({...row,filtered:valid ? filtered : null,opens:included ? opens : null},
        {headers:{...headers,'Cache-Control':'public, max-age=60'}});
      ctx.waitUntil(caches.default.put(key, result.clone()));
      return result;
    } catch {
      return new Response(null,{status:503,headers:{...headers,'Cache-Control':'no-store'}});
    }
  }
};
