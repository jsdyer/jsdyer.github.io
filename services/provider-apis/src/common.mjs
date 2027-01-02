// All upstream URLs, headers, query shapes and diagnostic probes are defined here
// or by the local adapter. No cookies, client headers or upstream errors are relayed.
const origin = 'https://coolcode.ca';
const codes = {
  bad_request:400, denied:403, not_found:404, method:405, limited:429,
  missing:503, quota:503, invalid:502, upstream:502, rejected:502, unavailable:503
};
const statusCodes = new Set(['ok', 'missing', 'rejected', 'quota', 'upstream', 'invalid']);
class Failure extends Error {}
const fail = code => { throw new Failure(code); };
const valid = condition => { if (!condition) fail('invalid'); };
const requireInput = condition => { if (!condition) fail('bad_request'); };
const optional = x => typeof x === 'string' && x.trim() ? x.trim().slice(0,200) : null;
const credential = (env, key) => typeof env[key] === 'string' ? env[key].trim() : '';
const prepared = new WeakMap();

function reply(body, status=200) {
  return Response.json(body, {status, headers:{
    'Content-Type':'application/json; charset=utf-8', 'Cache-Control':'no-store',
    'Access-Control-Allow-Origin':origin, 'Vary':'Origin',
    'X-Content-Type-Options':'nosniff', 'Referrer-Policy':'no-referrer',
    'Content-Security-Policy':"default-src 'none'; frame-ancestors 'none'"
  }});
}

function database(env) {
  const db = env.API_BUDGET;
  if (!db) fail('unavailable');
  if (!prepared.has(db)) {
    const setup = db.batch([
      db.prepare('CREATE TABLE IF NOT EXISTS provider_health (id TEXT PRIMARY KEY, status TEXT NOT NULL, checked INTEGER NOT NULL, success INTEGER)'),
      db.prepare('CREATE TABLE IF NOT EXISTS provider_budget (id TEXT PRIMARY KEY, period INTEGER NOT NULL, hits INTEGER NOT NULL)'),
      db.prepare('CREATE TABLE IF NOT EXISTS provider_cache (id TEXT PRIMARY KEY, expiry INTEGER NOT NULL, payload TEXT NOT NULL)')
    ]).then(()=>db).catch(() => { prepared.delete(db); fail('unavailable'); });
    prepared.set(db,setup);
  }
  return prepared.get(db);
}

// Global atomic windows limit calls across points of presence. Fixed keys only.
// Starting a request consumes its slot even when the upstream request fails.
async function reserve(db, id, period, limit) {
  const row = await db.prepare(
    'INSERT INTO provider_budget (id,period,hits) VALUES (?, ?, 1) ON CONFLICT(id) DO UPDATE SET '+
    'hits=CASE WHEN period<excluded.period THEN 1 ELSE hits+1 END, period=excluded.period '+
    'WHERE period<excluded.period OR (period=excluded.period AND hits<?) RETURNING hits'
  ).bind(id,period,limit).first();
  if (!row) fail('limited');
}

async function persist(db, route, state, now) {
  valid(statusCodes.has(state));
  await db.prepare(
    'INSERT INTO provider_health(id,status,checked,success) VALUES(?,?,?,?) ON CONFLICT(id) DO UPDATE SET '+
    'status=excluded.status, checked=excluded.checked, success=COALESCE(excluded.success,provider_health.success) '+
    'WHERE excluded.checked>=provider_health.checked'
  ).bind(route.key,state,now,state==='ok'?now:null).run();
}

const iso = n => Number.isSafeInteger(n) && n>0 ? new Date(n).toISOString() : null;

async function diagnostics(env) {
  const db = await database(env);
  const rows = (await db.prepare('SELECT id,status,checked,success FROM provider_health').all()).results;
  return Object.values(routes).flatMap(({key,second})=>{
    const last = rows.find(x=>x.id===key);
    // A pair is one authenticated request. Never count a configured half as a success.
    const keys=second?[key,second]:[key];
    const complete=keys.every(name=>credential(env,name));
    return keys.map(name=>{
      const status = !credential(env,name) ? 'missing'
        : !complete || !last || last.status==='missing' ? 'pending'
        : statusCodes.has(last.status) ? last.status : 'invalid';
      const checkedAt = status===last?.status ? iso(last.checked) : null;
      return {key:name,status,checkedAt,lastSuccessAt:iso(last?.success)};
    });
  });
}

async function readJSON(url, init={}, maxBytes=1_000_000, allowNoContent=false) {
  const response = await fetch(url,{
    ...init, headers:{Accept:'application/json', ...init.headers},
    redirect:'manual', cache:'no-store', signal:AbortSignal.timeout(12000)
  });
  const status = response.status;
  if (allowNoContent && status===204) return null;
  if (!response.ok || !response.body || Number(response.headers.get('Content-Length'))>maxBytes) {
    await response.body?.cancel().catch(()=>{});
    if ([401,403].includes(status)) fail('rejected');
    if (status===429) fail('quota');
    if ([400,404,422].includes(status)) fail('bad_request');
    fail(response.ok ? 'invalid' : 'upstream');
  }
  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let bytes = 0, text = '';
  for (;;) {
    const {done, value} = await reader.read();
    if (done) break;
    bytes += value.byteLength;
    if (bytes>maxBytes) {
      await reader.cancel().catch(()=>{});
      fail('invalid');
    }
    text += decoder.decode(value,{stream:true});
  }
  let data;
  try { data = JSON.parse(text+decoder.decode()); } catch { fail('invalid'); }
  // Some gateways have returned a structured error with an HTTP success code.
  const error = data?.error || data?.Error || data?.message || data?.Message;
  if (typeof error==='string') {
    if (/invalid (?:api |subscription )?key|unauthori[sz]ed|invalid credentials|access denied|key (?:is )?(?:expired|invalid)/i.test(error)) fail('rejected');
    if (/quota|rate limit|too many requests/i.test(error)) fail('quota');
  }
  return data;
}

async function cacheId(key, input, keyed) {
  const bytes = new TextEncoder().encode(JSON.stringify([key,input,keyed]));
  const digest = await crypto.subtle.digest('SHA-256', bytes);
  return 'v1:'+Array.from(new Uint8Array(digest),n=>n.toString(16).padStart(2,'0')).join('');
}

async function lookup(route, input, env, probe=false) {
  const values = [credential(env,route.key)];
  if (route.second) values.push(credential(env,route.second));
  const secret = values.every(Boolean) ? (route.second ? values : values[0]) : '';
  const db = await database(env);
  const now = Date.now();
  if (!secret && (probe || !route.optional)) {
    if (probe) await persist(db,route,'missing',now);
    fail('missing');
  }
  const cache = probe || route.noStore ? null : await cacheId(route.key,input,!!secret);
  if (!probe) {
    const cached = cache && await db.prepare('SELECT payload FROM provider_cache WHERE id=? AND expiry>?').bind(cache,now).first('payload');
    if (cached) return JSON.parse(cached);
    // Cached output must never advance a check timestamp or clear a rejection.
    const last = await db.prepare('SELECT status,checked FROM provider_health WHERE id=?').bind(route.key).first();
    if (['rejected','quota','invalid','upstream'].includes(last?.status) && now-last.checked<60_000) fail(last.status);
    await reserve(db,route.key+':minute',Math.floor(now/60000),route.minute);
    await reserve(db,route.key+':day',Math.floor(now/86400000),route.day);
  } else {
    // Even duplicate cron deliveries should not spend the visitor budget.
    await reserve(db,route.key+':probe',Math.floor(now/86400000),8);
  }
  // The Swiss rolling quota covers scheduled probes and interactive lookups
  // together, even across UTC minute boundaries and different data centres.
  if (route.spacing) {
    const slot = await db.prepare(
      'INSERT INTO provider_budget (id,period,hits) VALUES (?, ?, 1) ON CONFLICT(id) DO UPDATE SET '+
      'period=excluded.period WHERE period<=excluded.period-? RETURNING hits'
    ).bind(route.key+':spacing',Date.now(),route.spacing).first();
    if (!slot) fail('limited');
  }
  let result;
  try {
    result = await route.load(input,secret,probe);
    valid(result && Array.isArray(result.results));
    if (probe) valid(result.results.length>0);
    // The only output persisted or returned comes from selected public fields.
    // Fail closed even if a provider echoes the credential in a public field.
    if (secret) {
      const clean = JSON.stringify(result);
      for (const value of values) valid(!clean.includes(value) && !clean.includes(encodeURIComponent(value)));
    }
  } catch(error) {
    let state = error instanceof Failure ? error.message : 'upstream';
    if (state==='bad_request' && !probe) throw error;
    if (!statusCodes.has(state)) state='invalid';
    if (secret) await persist(db,route,state,now);
    fail(state);
  }
  if (secret && (!route.second || result.results.length)) await persist(db,route,'ok',now);
  const output = {fetchedAt:iso(now),truncated:false,...result};
  if (cache) {
    const payload = JSON.stringify(output);
    if (new TextEncoder().encode(payload).byteLength<600000) {
      await db.prepare('INSERT INTO provider_cache(id,expiry,payload) VALUES(?,?,?) ON CONFLICT(id) DO UPDATE SET expiry=excluded.expiry,payload=excluded.payload WHERE excluded.expiry>provider_cache.expiry')
        .bind(cache,now+route.ttl*1000,payload).run();
    }
  }
  return output;
}

async function handle(request,env) {
  const url = new URL(request.url);
  const site = request.headers.get('Origin');
  if (site!==null && site!==origin) fail('denied');
  if (request.method!=='GET') fail('method');
  requireInput(url.search.length<=(routes[url.pathname]?.queryLimit || 180));
  if (url.pathname==='/api-health.json') {
    requireInput(!url.search);
    return reply(await diagnostics(env));
  }
  const route = routes[url.pathname];
  if (!route) fail('not_found');
  if (route.restricted && site!==origin && credential(env,route.key)) fail('denied');
  const query = {};
  for (const [k,v] of url.searchParams) {
    requireInput(route.params.includes(k) && !Object.hasOwn(query,k) && v.length>0);
    query[k]=v;
  }
  const input = route.validate(query);
  if (env.RATE_LIMITER) {
    const rate=await env.RATE_LIMITER.limit({key:request.headers.get('CF-Connecting-IP') || 'unknown'});
    if (!rate.success) fail('limited');
  }
  return reply(await lookup(route,input,env));
}

export default {
  async fetch(request,env) {
    try { return await handle(request,env); }
    catch(error) {
      const code = error instanceof Failure ? error.message : 'unavailable';
      return reply({error:{code}},codes[code] || 503);
    }
  },
  async scheduled(_event,env) {
    const db = await database(env);
    // Probe fixed, known records. No public URL can dispatch a health sweep.
    const outcomes = await Promise.allSettled(Object.values(routes).map(route=>
      lookup(route,route.test(),env,true)));
    await db.prepare('DELETE FROM provider_cache WHERE expiry<=?').bind(Date.now()).run();
    if (outcomes.some(x=>x.status==='rejected' && !(x.reason instanceof Failure))) {
      throw new Error('One or more provider checks could not be recorded.');
    }
  }
};
