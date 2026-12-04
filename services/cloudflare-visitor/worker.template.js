// Public and explicitly unlisted tool IDs accepted by reports and aggregate counts.
const toolList = /* CATALOGUE_TOOL_IDS */;

const ORIGIN = 'https://coolcode.ca';
const OWNER = 911357;
const known = new Set([...toolList, 'site']);
const categories = new Set(['bug', 'data', 'accessibility', 'other']);
const variants = new Set(['a', 'b']);
const experimentName = /^[a-z0-9]+(?:-[a-z0-9]+)*$/;
const encoder = new TextEncoder();
const dayOf = date => date.toISOString().slice(0,10);
const errorResponse = (status,message) => ({status, body:{error:message}});
const cacheControl = 'no-store';

/* PUBLIC_API_GATEWAY */

async function body(request, limit) {
  if (Number(request.headers.get('content-length')) > limit) throw new RangeError();
  if (!request.body) throw new SyntaxError();
  const reader = request.body.getReader();
  const chunks = [];
  let length = 0;
  while (true) {
    const {done,value} = await reader.read();
    if (done) break;
    length += value.length;
    if (length > limit) { await reader.cancel(); throw new RangeError(); }
    chunks.push(value);
  }
  const bytes = new Uint8Array(length);
  let offset = 0;
  for (const chunk of chunks) { bytes.set(chunk,offset); offset += chunk.length; }
  let text;
  try { text = new TextDecoder('utf-8',{fatal:true,ignoreBOM:false}).decode(bytes); }
  catch { throw new SyntaxError('Invalid UTF-8 request.'); }
  const value = JSON.parse(text);
  if (!value || Array.isArray(value) || typeof value !== 'object') throw new SyntaxError();
  return value;
}

function eventRecord(value) {
  if (!known.has(value.tool) || value.tool==='site' && value.type!=='pageview') return null;
  if (value.type==='pageview') return {type:'pageview',tool:value.tool,experiment:'',variant:''};
  if (!['impression','click'].includes(value.type) || !variants.has(value.variant) ||
      typeof value.experiment!=='string' || value.experiment.length>48 || !experimentName.test(value.experiment)) return null;
  return {type:value.type,tool:value.tool,experiment:value.experiment,variant:value.variant};
}

function reportRecord(value) {
  if (!known.has(value.tool) || !categories.has(value.category) || typeof value.description!=='string' ||
      (value.website!=null && value.website!=='') || !value.description.trim() || value.description.trim().length>2000) return null;
  return {tool:value.tool,category:value.category,description:value.description.trim()};
}

// Discard prior daily salts and expired counters the first time a new UTC day is used.
async function allowed(db, request, now, kind) {
  const day = dayOf(now);
  const ms = now.getTime();
  let salt = await db.prepare('SELECT secret FROM salts WHERE day=?').bind(day).first('secret');
  if (!salt) {
    await db.batch([
      db.prepare('INSERT OR IGNORE INTO salts(day,secret) VALUES(?,?)').bind(day,crypto.randomUUID()),
      db.prepare('DELETE FROM salts WHERE day<?').bind(day),
      db.prepare('DELETE FROM limits WHERE expiry<=?').bind(ms),
    ]);
    salt = await db.prepare('SELECT secret FROM salts WHERE day=?').bind(day).first('secret');
  }
  const addr = request.headers.get('CF-Connecting-IP') || 'shared';
  const raw = await crypto.subtle.digest('SHA-256',encoder.encode(salt+'|'+addr+'|'+kind));
  const client = Array.from(new Uint8Array(raw).slice(0,16),b=>b.toString(16).padStart(2,'0')).join('');
  const width = kind==='report' ? 3600000 : 300000;
  const maximum = kind==='report' ? 8 : 240;
  const bucket = Math.floor(ms/width);
  const record = await db.prepare(
    'INSERT INTO limits(bucket,kind,client,hits,expiry) VALUES(?,?,?,1,?) ON CONFLICT(bucket,kind,client) DO UPDATE SET hits=hits+1 WHERE hits<? RETURNING hits'
  ).bind(bucket,kind,client,(bucket+1)*width,maximum).first();
  return Boolean(record);
}

async function owner(request) {
  const auth = request.headers.get('authorization') || '';
  if (!/^Bearer [^\s]{8,512}$/i.test(auth)) return errorResponse(401,'Owner sign-in is required.');
  let response;
  try {
    response=await fetch('https://api.github.com/user',{headers:{Authorization:auth,Accept:'application/vnd.github+json','User-Agent':'CoolCode-owner-check','X-GitHub-Api-Version':'2022-11-28'},redirect:'manual',signal:AbortSignal.timeout(6000)});
    if (response.status===401) return errorResponse(401,'GitHub did not accept this sign-in.');
    if (!response.ok) return errorResponse(503,'GitHub identity check is unavailable.');
    const user=await response.json();
    if (user.id!==OWNER) return errorResponse(403,'This account does not own CoolCode.');
    return null;
  } catch { return errorResponse(503,'GitHub identity check is unavailable.'); }
}

async function stats(db,url,now) {
  const days=Number(url.searchParams.get('days') || 7);
  if (![7,28].includes(days)) return errorResponse(400,'Choose 7 or 28 days.');
  const through=dayOf(now), from=dayOf(new Date(now.getTime()-(days-1)*86400000));
  const run=sql=>db.prepare(sql).bind(from,through);
  const [tools,daily,experiments,cards,reportCount]=await db.batch([
    run("SELECT tool,SUM(total) views FROM counts WHERE day BETWEEN ? AND ? AND type='pageview' GROUP BY tool ORDER BY views DESC,tool"),
    run("SELECT day,SUM(total) views FROM counts WHERE day BETWEEN ? AND ? AND type='pageview' GROUP BY day ORDER BY day"),
    run("SELECT experiment,variant,SUM(CASE WHEN type='impression' THEN total ELSE 0 END) impressions,SUM(CASE WHEN type='click' THEN total ELSE 0 END) clicks FROM counts WHERE day BETWEEN ? AND ? AND type IN ('impression','click') GROUP BY experiment,variant ORDER BY experiment,variant"),
    run("SELECT experiment,variant,tool,SUM(CASE WHEN type='impression' THEN total ELSE 0 END) impressions,SUM(CASE WHEN type='click' THEN total ELSE 0 END) clicks FROM counts WHERE day BETWEEN ? AND ? AND type IN ('impression','click') GROUP BY experiment,variant,tool ORDER BY experiment,variant,tool"),
    db.prepare("SELECT COUNT(*) count FROM reports WHERE status='open'"),
  ]);
  return {body:{days,from,through,totalViews:tools.results.reduce((n,row)=>n+row.views,0),openReports:reportCount.results[0].count,tools:tools.results,daily:daily.results,experiments:experiments.results,cards:cards.results}};
}

async function reports(db,url) {
  const before=url.searchParams.get('before');
  if (before && !/^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d{3}Z~[\da-f-]{36}$/.test(before)) return errorResponse(400,'Invalid report cursor.');
  const [when,id] = before ? before.split('~') : ['9999',''];
  const result=await db.prepare('SELECT id,tool,category,description,created,status FROM reports WHERE (created,id)<(?,?) ORDER BY created DESC,id DESC LIMIT 101').bind(when,id).all();
  const rows=result.results.slice(0,100), last=rows.at(-1);
  return {body:{reports:rows,next:result.results.length>100 ? last.created+'~'+last.id : null}};
}

// Keep this list explicit. A new route must never put arbitrary path segments,
// query strings, response bodies or provider messages in the operations log.
const monitoredRoutes = new Set([
  '/api/browserreceipt/connection','/api/channelqueue/channel','/api/channelqueue/playlist',
  '/api/channelqueue/search','/api/channelqueue/videos','/api/corporateghosts/corporation',
  '/api/distropilot/project','/api/domain-biography/archive','/api/feedharbour/feed',
  '/api/halifaxnext/realtime','/api/inspectiontrail/report','/api/inspectiontrail/search',
  '/api/measurebench/answer','/api/newspapers/search','/api/parcelbench/office',
  '/api/parcelbench/offices','/api/parcelbench/rates','/api/parcelbench/tracking',
  '/api/planehere/nearby','/api/podcastroute/episodes','/api/podcastroute/feed',
  '/api/podcastroute/search','/api/recipemath/food','/api/recipemath/search',
  '/api/screenplaces/title','/api/screenradar/person'
]);
const sharedLimits = new Set(['quota_wait','source_pacing','source_cooldown','source_busy',
  'source_wait','daily_limit','source_unavailable']);
const failureCodes = new Set([...sharedLimits,'configuration','empty_source','inspection_source_changed',
  'inspection_source_unavailable','invalid_feed','invalid_source','loc_timeout','loc_connection',
  'not_configured','source','source_authentication','source_encoding','source_failure','source_network',
  'source_redirect','source_timeout','source_too_large','stale_source','storage_unavailable',
  'temporarily_unavailable','tracking_unavailable']);
const outcomeSchema = `CREATE TABLE IF NOT EXISTS api_outcomes (
  day TEXT NOT NULL, route TEXT NOT NULL, status INTEGER NOT NULL, code TEXT NOT NULL,
  hits INTEGER NOT NULL, first_at TEXT NOT NULL, last_at TEXT NOT NULL,
  PRIMARY KEY(day,route,status,code)) WITHOUT ROWID`;
const outcomeStart = (now,days) => dayOf(new Date(now.getTime()-(days-1)*86400000));
function outcomeMaintenance(db,now) {
  return [db.prepare(outcomeSchema),
    db.prepare('DELETE FROM api_outcomes WHERE day < ?').bind(outcomeStart(now,30))];
}

async function recordOutcome(db,route,status,reason,now) {
  const success=status>=200 && status<300;
  if (!monitoredRoutes.has(route)) return;
  const archiveRefusal=route==='/api/newspapers/search' && [401,403].includes(status) && reason==='loc_http_'+status;
  if (!success && !archiveRefusal && !(status>=500 && status<=599) && !(status===429 && sharedLimits.has(reason))) return;
  const knownCode=failureCodes.has(reason) || (typeof reason==='string' && /^loc_http_[45][0-9]{2}$/.test(reason));
  const code=success?'ok':knownCode?reason:'worker_failure';
  const minute=now.toISOString().slice(0,16)+':00.000Z';
  // Success is just a last-seen marker. Repeated successes in a minute need no write.
  // Concurrent requests can complete in either order.
  const upsert=db.prepare(`INSERT INTO api_outcomes(day,route,status,code,hits,first_at,last_at)
    VALUES(?,?,?,?,?,?,?) ON CONFLICT(day,route,status,code) DO UPDATE SET
    hits=api_outcomes.hits+excluded.hits,
    first_at=MIN(api_outcomes.first_at,excluded.first_at),
    last_at=MAX(api_outcomes.last_at,excluded.last_at)
    WHERE excluded.hits>0 OR excluded.last_at>api_outcomes.last_at`)
    .bind(dayOf(now),route,success?200:status,code,success?0:1,minute,minute);
  await db.batch([...outcomeMaintenance(db,now),upsert]);
}

async function outcomeReport(db,url,now) {
  const days=Number(url.searchParams.get('days') ?? 7);
  if (![1,7,30].includes(days)) return errorResponse(400,'Choose 1, 7 or 30 days.');
  const query=db.prepare(`WITH recent AS (
      SELECT * FROM api_outcomes WHERE day BETWEEN ? AND ?
    ), good AS (
      SELECT route,MAX(last_at) AS last_ok_at FROM recent WHERE status=200 GROUP BY route
    )
    SELECT r.route,r.status,r.code,SUM(r.hits) AS count,MIN(r.first_at) AS first_at,
      MAX(r.last_at) AS last_at,g.last_ok_at
    FROM recent r LEFT JOIN good g ON g.route=r.route WHERE r.status<>200
    GROUP BY r.route,r.status,r.code,g.last_ok_at
    ORDER BY MAX(r.last_at) DESC,r.route,r.status,r.code LIMIT 251`)
    .bind(outcomeStart(now,days),dayOf(now));
  const result=await db.batch([...outcomeMaintenance(db,now),query]);
  const rows=result[2].results;
  return {body:{generated_at:now.toISOString(),days,rows:rows.slice(0,250),truncated:rows.length>250}};
}

async function handle(request,env,ctx) {
  const db=env.DB, url=new URL(request.url),path=url.pathname;
  if (path.startsWith('/api/')) return apiHandle(request,env,ctx);
  const origin=request.headers.get('Origin');
  const publicPath=['/event','/report'].includes(path);
  const adminPath=['/admin/stats','/admin/reports','/admin/errors'].includes(path)||/^\/admin\/reports\/[\da-f-]{36}$/.test(path);
  // Public catalogue IDs only: read-only deployment verification, no visitor data or writes.
  if (path === '/registry' && request.method === 'GET') {
    return {body: {schema: 'coolcode.tool-registry.v1', tool_ids: toolList}};
  }
  if (path === '/health' && request.method === 'GET') {
    // Compile against the expected tables without reading any visitor records.
    await db.prepare('SELECT counts.day, limits.bucket, reports.id, salts.day FROM counts, limits, reports, salts LIMIT 0').all();
    return {body: {ok: true}};
  }
  if (!publicPath && !adminPath) return errorResponse(404, 'Unknown endpoint.');
  if ((publicPath && origin!==ORIGIN) || (origin && origin!==ORIGIN)) return errorResponse(403,'Origin is not allowed.');
  if (request.method==='OPTIONS') return {status:204};
  if (adminPath) {
    const denied=await owner(request);
    if (denied) return denied;
    if (path==='/admin/errors'&&request.method==='GET') return outcomeReport(db,url,new Date());
    if (path==='/admin/stats'&&request.method==='GET') return stats(db,url,new Date());
    if (path==='/admin/reports'&&request.method==='GET') return reports(db,url);
    if (path.startsWith('/admin/reports/')&&request.method==='PATCH') {
      const input=await body(request,300);
      if (!['open','resolved'].includes(input.status)) return errorResponse(400,'Unknown report status.');
      const row=await db.prepare('UPDATE reports SET status=? WHERE id=? RETURNING id,status').bind(input.status,path.split('/').pop()).first();
      return row ? {body:{ok:true,...row}} : errorResponse(404,'Report not found.');
    }
    return errorResponse(405,'Unsupported method.');
  }
  if (request.method!=='POST') return errorResponse(405,'Unsupported method.');
  const isReport=path==='/report';
  const mime=(request.headers.get('content-type')||'').split(';')[0].trim().toLowerCase();
  if (!(isReport ? ['application/json'] : ['application/json','text/plain']).includes(mime)) return errorResponse(415,'Unsupported content type.');
  const input=await body(request,isReport?10000:1000);
  const row=isReport ? reportRecord(input) : eventRecord(input);
  if (!row) return errorResponse(400,isReport?'Check the tool, category and description.':'Invalid event.');
  const now=new Date();
  if (!await allowed(db,request,now,isReport?'report':'event')) return errorResponse(429,'Please try again later.');
  if (isReport) {
    const id=crypto.randomUUID();
    await db.prepare("INSERT INTO reports(id,tool,category,description,created,status) VALUES(?,?,?,?,?,'open')").bind(id,row.tool,row.category,row.description,now.toISOString()).run();
    return {status:201,body:{ok:true,id}};
  }
  await db.prepare('INSERT INTO counts(day,tool,experiment,variant,type,total) VALUES(?,?,?,?,?,1) ON CONFLICT(day,tool,experiment,variant,type) DO UPDATE SET total=total+1').bind(dayOf(now),row.tool,row.experiment,row.variant,row.type).run();
  return {status:204};
}

export default {
  async fetch(request,env,ctx) {
    if(request.method==='POST' && env.LOC_DIAGNOSTIC_CONFIG){
      const diagnostic=await newspaperDiagnostic(request,env);
      if(diagnostic) return diagnostic;
    }
    const headers={'Cache-Control':cacheControl,Vary:'Origin','X-Content-Type-Options':'nosniff','Referrer-Policy':'no-referrer'};
    if (request.headers.get('Origin')===ORIGIN) {
      headers['Access-Control-Allow-Origin']=ORIGIN;
      headers['Access-Control-Allow-Methods']='GET, POST, PATCH, OPTIONS';
      headers['Access-Control-Allow-Headers']='Authorization, Content-Type';
      headers['Access-Control-Max-Age']='600';
      headers['Access-Control-Expose-Headers']='Retry-After, X-CoolCode-Fetched-At';
    }
    let result;
    try { result=await handle(request,env,ctx); }
    catch (e) {
      if (e instanceof RangeError) result=errorResponse(413,'Request is too large.');
      else if (e instanceof SyntaxError) result=errorResponse(400,'Invalid JSON request.');
      else result=errorResponse(503,'Service temporarily unavailable.');
    }
    // Schedule after the response is known. Never read a stream or pass the
    // request, response or free-form error text to the database writer.
    const route=new URL(request.url).pathname;
    if (ctx?.waitUntil && request.method!=='OPTIONS' && monitoredRoutes.has(route)) {
      const status=result.rawResponse?.status ?? result.status ?? 200;
      const reason=result.body?.error?.code;
      ctx.waitUntil(recordOutcome(env.DB,route,status,reason,new Date()).catch(()=>{
        console.warn('CoolCode API outcome storage unavailable');
      }));
    }
    if (result.rawResponse) {
      const raw=result.rawResponse;
      for(const name of ['Content-Type','X-CoolCode-Fetched-At']){
        const value=raw.headers.get(name);if(value)headers[name]=value;
      }
      return new Response(raw.body,{status:raw.status,headers});
    }
    if (result.body) headers['Content-Type']='application/json; charset=utf-8';
    return new Response(result.body?JSON.stringify(result.body):null,{status:result.status||200,headers:{...headers,...result.headers}});
  },
};
