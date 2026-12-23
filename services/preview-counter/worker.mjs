// A single public aggregate. No event collection, caller-supplied queries,
// identifiers, tool breakdowns, report access or database writes.
const headers = {
  'Access-Control-Allow-Origin':'https://coolcode.ca',
  'X-Robots-Tag':'noindex, nofollow',
  'X-Content-Type-Options':'nosniff',
};
function totals(row) {
  if (row?.first===null && row.last===null && row.views===null) return null;
  if (!Number.isSafeInteger(row?.views) || row.views < 0 ||
      ![row.first,row.last].every(day => /^\d{4}-\d\d-\d\d$/.test(day))) throw Error();
  return {first:row.first,last:row.last,views:row.views};
}

async function count(db, cache, origin, ctx, now) {
  // Start a new subtotal after midnight. Allow pending writes to settle first.
  const day = now.toISOString().slice(0,10);
  const split = now.getUTCHours() || now.getUTCMinutes()>=5 ? day :
    new Date(now.getTime()-86400000).toISOString().slice(0,10);
  const older = new Request(origin + '/subtotal-v1/' + split);
  const cached = await cache.match(older);
  const sql = "SELECT MIN(day) AS first, MAX(day) AS last, SUM(total) AS views FROM counts WHERE type='pageview' AND day";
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
      const key = new Request(url.origin + "/total-v3");
      const hit = await caches.default.match(key);
      if (hit) return hit;
      const row = await count(env.COUNTS,caches.default,url.origin,ctx,new Date());
      if (!row) throw Error();
      const result = Response.json({first:row.first,last:row.last,views:row.views},
        {headers:{...headers,'Cache-Control':'public, max-age=60'}});
      ctx.waitUntil(caches.default.put(key, result.clone()));
      return result;
    } catch {
      return new Response(null,{status:503,headers});
    }
  }
};
