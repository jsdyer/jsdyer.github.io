// A single public aggregate. No event collection, caller-supplied queries,
// identifiers, tool breakdowns, report access or database writes.
const headers = {
  'Access-Control-Allow-Origin':'https://coolcode.ca',
  'X-Robots-Tag':'noindex, nofollow',
  'X-Content-Type-Options':'nosniff',
};
export default {
  async fetch(request, env, ctx) {
    const url = new URL(request.url);
    if (url.pathname !== '/total' || url.search || request.method !== 'GET') {
      return new Response(null, {status:404, headers});
    }
    try {
      const key = new Request(url.origin + '/total');
      const hit = await caches.default.match(key);
      if (hit) return hit;
      const row = await env.COUNTS.prepare(
        "SELECT MIN(day) AS first, MAX(day) AS last, SUM(total) AS views FROM counts WHERE type='pageview'"
      ).first();
      if (!Number.isSafeInteger(row?.views) || row.views < 0 ||
          ![row.first,row.last].every(day => /^\d{4}-\d\d-\d\d$/.test(day))) throw Error();
      const result = Response.json({first:row.first,last:row.last,views:row.views},
        {headers:{...headers,'Cache-Control':'public, max-age=900'}});
      ctx.waitUntil(caches.default.put(key, result.clone()));
      return result;
    } catch {
      return new Response(null,{status:503,headers});
    }
  }
};
