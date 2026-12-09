// Bounded server adapters for the second discovery batch. No client-chosen upstreams.
// Existing DB binding and Secret values are reused; keys and request bodies are never logged.
const sbVersion = 'second-batch.v1';
const sbDay = 86400000;

async function sbHash(value) {
  const hash=await crypto.subtle.digest('SHA-256',encoder.encode(value));
  return Array.from(new Uint8Array(hash), b=>b.toString(16).padStart(2,'0')).join('');
}

async function sbSchema(db) {
  await db.batch([
    db.prepare('CREATE TABLE IF NOT EXISTS discovery_cache (id TEXT PRIMARY KEY,payload TEXT NOT NULL,expiry INTEGER NOT NULL)'),
    db.prepare('CREATE TABLE IF NOT EXISTS discovery_budget (id TEXT PRIMARY KEY,hits INTEGER NOT NULL,expiry INTEGER NOT NULL)'),
    db.prepare('CREATE TABLE IF NOT EXISTS measure_budget (month TEXT PRIMARY KEY,hits INTEGER NOT NULL,day TEXT NOT NULL,day_hits INTEGER NOT NULL,expiry INTEGER NOT NULL)'),
  ]);
}

async function sbBudget(db,id,now,expiry,maximum) {
  // One atomic conditional write. Simultaneous Worker instances cannot overspend.
  const row=await db.prepare('INSERT INTO discovery_budget(id,hits,expiry) VALUES(?,1,?) ON CONFLICT(id) DO UPDATE SET hits=hits+1 WHERE hits<? RETURNING hits').bind(id,expiry,maximum).first();
  if(!row) apiThrow(429,'quota_wait','This source has reached its shared allowance. Cached results and local calculations remain available.',Math.max(1,Math.ceil((expiry-now)/1000)));
}

async function sbCacheGet(db,id,now) {
  const value=await db.prepare('SELECT payload FROM discovery_cache WHERE id=? AND expiry>?').bind(id,now).first('payload');
  return value ? JSON.parse(value) : null;
}

async function sbCachePut(db,id,value,ttl,now) {
  const payload=JSON.stringify(value);
  if(encoder.encode(payload).byteLength>500000) return;
  await db.batch([
    db.prepare('DELETE FROM discovery_cache WHERE expiry<=?').bind(now),
    db.prepare('DELETE FROM discovery_budget WHERE expiry<=?').bind(now),
    db.prepare('DELETE FROM measure_budget WHERE expiry<=?').bind(now),
    db.prepare('INSERT INTO discovery_cache(id,payload,expiry) VALUES(?,?,?) ON CONFLICT(id) DO UPDATE SET payload=excluded.payload,expiry=excluded.expiry').bind(id,payload,now+ttl),
    db.prepare('DELETE FROM discovery_cache WHERE id IN (SELECT id FROM discovery_cache ORDER BY expiry DESC,id DESC LIMIT -1 OFFSET 512)'),
  ]);
}

async function sbRead(target,headers,limit=1000000,timeout=12000) {
  const signal=AbortSignal.timeout(timeout);
  try {
    const response=await fetch(target,{headers,redirect:'manual',signal});
    if(!response.ok){await response.body?.cancel();apiThrow(response.status===429?429:502,'source_unavailable','The upstream source could not complete this request. Try again later.',response.status===429?60:undefined);}
    return await apiRead(response,limit);
  } catch(error) {
    if(error.api) throw error;
    if(signal.aborted) apiThrow(504,'source_timeout','The upstream source took too long to respond. Please retry later.');
    apiThrow(502,'source_network','The upstream source could not be reached. Please retry later.');
  }
}

async function sbJson(target,headers,limit=1000000,timeout=12000) {
  const text=await sbRead(target,headers,limit,timeout);
  try{return JSON.parse(text);}catch{apiThrow(502,'invalid_source','The source returned invalid JSON.');}
}

function sbImage(path) {
  return typeof path==='string' && /^\/[A-Za-z0-9_-]+\.(jpg|png|webp)$/.test(path) ? 'https://image.tmdb.org/t/p/w342'+path : null;
}

function sbPerson(person,payload,wikidata) {
  if(!person || !Number.isSafeInteger(person.id) || person.id<=0 || typeof person.name!=='string' || !Array.isArray(payload.cast)) apiThrow(502,'invalid_source','The actor source returned an unexpected result.');
  if(payload.id!==undefined && payload.id!==person.id) apiThrow(502,'invalid_source','The source credits belong to a different person.');
  const seen=new Set();
  const credits=payload.cast.filter(x=>x && x.adult!==true && ['movie','tv'].includes(x.media_type) && Number.isSafeInteger(x.id) && x.id>0)
    .sort((a,b)=>(Number(b.vote_count)||0)-(Number(a.vote_count)||0))
    .filter(x=>{const key=x.media_type+':'+x.id;if(seen.has(key))return false;seen.add(key);return true;})
    .slice(0,30).map(x=>({id:x.id,media_type:x.media_type,title:String(x.title||x.name||'').slice(0,300),release_date:/^\d{4}-\d{2}-\d{2}$/.test(x.release_date||x.first_air_date||'') ? (x.release_date||x.first_air_date) : null,character:String(x.character||'').slice(0,500),url:`https://www.themoviedb.org/${x.media_type}/${x.id}`,poster:sbImage(x.poster_path)}));
  return {person:{wikidata,id:person.id,name:person.name.slice(0,200),profile:sbImage(person.profile_path),url:`https://www.themoviedb.org/person/${person.id}`},credits,attribution:'This product uses the TMDB API but is not endorsed or certified by TMDB.'};
}

async function sbPersonHandle(request,env,url,db,now) {
  if(url.pathname!=='/api/screenradar/person') return apiFailure(404,'unknown_endpoint','Unknown actor endpoint.');
  const p=apiParams(url,['wikidata']), wikidata=p('wikidata',/^Q[1-9]\d{0,11}$/);
  if(!env.TMDB_READ_ACCESS_TOKEN) return apiFailure(503,'not_configured','Actor credits are awaiting the site API configuration.');
  const id=sbVersion+':person:'+wikidata, cached=await sbCacheGet(db,id,now);
  if(cached) return {body:cached};
  const day=Math.floor(now/sbDay);
  await sbBudget(db,'tmdb-people:'+day,now,(day+1)*sbDay,1000);
  const headers={Accept:'application/json',Authorization:'Bearer '+env.TMDB_READ_ACCESS_TOKEN,'User-Agent':apiUA};
  const found=await sbJson(`https://api.themoviedb.org/3/find/${wikidata}?external_source=wikidata_id&language=en-US`,headers,524288);
  if(!Array.isArray(found.person_results)) apiThrow(502,'invalid_source','The actor source returned an unexpected result.');
  // Ambiguous mappings are not silently assigned to the first person.
  if(found.person_results.length!==1) {
    const result={fetched_at:new Date(now).toISOString(),data:null};
    await sbCachePut(db,id,result,3600000,now); return {body:result};
  }
  const person=found.person_results[0];
  if(!Number.isSafeInteger(person.id)||person.id<=0) apiThrow(502,'invalid_source','The actor source returned an invalid identifier.');
  const credits=await sbJson(`https://api.themoviedb.org/3/person/${person.id}/combined_credits?language=en-US`,headers);
  const captured=Date.now(), result={fetched_at:new Date(captured).toISOString(),data:sbPerson(person,credits,wikidata)};
  await sbCachePut(db,id,result,sbDay,captured); return {body:result};
}

function sbArchivePlan(url) {
  const p=apiParams(url,['domain','mode','from','to']);
  const domain=p('domain',/^[a-zA-Z0-9.-]{1,253}$/).toLowerCase();
  if(!domain.includes('.') || !/^[a-z]{2,63}$/.test(domain.split('.').at(-1)) || domain.split('.').some(x=>!x || x.length>63 || !/^[a-z0-9](?:[a-z0-9-]*[a-z0-9])?$/.test(x)) || /\.(?:localhost|local|internal|lan|home|test|invalid|example|onion)$/.test(domain)) apiThrow(400,'invalid_parameter','Enter a public domain name without a URL, path or IP address.');
  const mode=p('mode',/^(homepage|pages)$/,'homepage'),limit=mode==='homepage'?2500:500;
  const target=new URL('https://web.archive.org/cdx/search/cdx');
  target.searchParams.set('url',domain+'/');
  target.searchParams.set('matchType',mode==='homepage'?'exact':'host');
  target.searchParams.set('output','json');target.searchParams.set('fl','timestamp,original,statuscode,mimetype');
  target.searchParams.append('filter','statuscode:200');target.searchParams.append('filter','mimetype:text/html');
  target.searchParams.set('limit',String(limit+1));
  if(mode==='pages') {
    target.searchParams.set('collapse','urlkey');
    target.searchParams.append('filter','original:.*[/:](about|contact)([-_/][^?]*)?(\\.(html?|php|aspx?))?/?(\\?.*)?$');
  }
  let from='',to='';
  if(url.searchParams.has('from')) {from=p('from',/^(?:19|20)\d{2}$/);target.searchParams.set('from',from);}
  if(url.searchParams.has('to')) {to=p('to',/^(?:19|20)\d{2}$/);target.searchParams.set('to',to);}
  if(from && to && from>to) apiThrow(400,'invalid_parameter','The start year must not be after the end year.');
  return {domain,mode,limit,target};
}

function sbArchiveRows(payload,plan,now) {
  if(!Array.isArray(payload)) apiThrow(502,'invalid_source','The archive returned an unexpected result.');
  const header=['timestamp','original','statuscode','mimetype'];
  if(payload.length && JSON.stringify(payload[0])!==JSON.stringify(header)) apiThrow(502,'invalid_source','The archive returned an unexpected column layout.');
  const all=payload.slice(1), rows=[];
  let excluded=0;
  for(const row of all.slice(0,plan.limit)) {
    if(!Array.isArray(row)||row.length!==4||row.some(v=>typeof v!=='string')||!/^\d{14}$/.test(row[0])||row[2]!=='200'||row[3]!=='text/html'||row[1].length>2048) apiThrow(502,'invalid_source','The archive returned a malformed capture.');
    const stamp=row[0],iso=`${stamp.slice(0,4)}-${stamp.slice(4,6)}-${stamp.slice(6,8)}T${stamp.slice(8,10)}:${stamp.slice(10,12)}:${stamp.slice(12,14)}Z`,date=new Date(iso);
    if(!Number.isFinite(date.getTime())||date.toISOString().replace(/[-:TZ.]/g,'').slice(0,14)!==stamp || (plan.target.searchParams.has('from') && stamp.slice(0,4)<plan.target.searchParams.get('from')) || (plan.target.searchParams.has('to') && stamp.slice(0,4)>plan.target.searchParams.get('to'))) apiThrow(502,'invalid_source','The archive returned a capture outside the requested date range or with an invalid date.');
    let original;try{original=new URL(row[1]);}catch{apiThrow(502,'invalid_source','The archive returned an invalid original URL.');}
    // CDX canonicalization can group www1, duplicate slashes and query variants
    // with the exact key. Keep the original URL only when it passes every check.
    const sameHost=original.hostname.replace(/^www\./,'')===plan.domain.replace(/^www\./,'');
    const safe=['http:','https:'].includes(original.protocol) && !original.username && !original.password &&
      !original.port && !original.hash && !/[\x00-\x1f\\]/.test(row[1]);
    const matches=plan.mode==='homepage' ? original.pathname==='/' && !original.search :
      /(?:^|\/)(?:about|contact)(?:[-_/][^?]*)?(?:\.(?:html?|php|aspx?))?\/?$/i.test(original.pathname);
    if(!safe || !sameHost || !matches) {excluded++;continue;}
    rows.push(row);
  }
  // Do not turn an entirely mismatched provider response into a verified zero.
  if(excluded && !rows.length) apiThrow(502,'invalid_source','The archive returned no usable captures within the requested scope.');
  const capped=all.length>plan.limit;
  return {rows:[header,...rows],excluded,capped,truncated:capped||excluded>0,checked_at:new Date(now).toISOString(),scope:plan.mode,limit:plan.limit,source_url:plan.target.href};
}

async function sbArchiveHandle(request,env,url,db,now) {
  if(url.pathname!=='/api/domain-biography/archive') return apiFailure(404,'unknown_endpoint','Unknown archive endpoint.');
  const plan=sbArchivePlan(url),id=sbVersion+':archive-v2:'+await sbHash(plan.target.href),cached=await sbCacheGet(db,id,now);
  if(cached) return {body:cached};
  const day=Math.floor(now/sbDay);await sbBudget(db,'archive-cdx:'+day,now,(day+1)*sbDay,1000);
  const payload=await sbJson(plan.target.href,{Accept:'application/json','User-Agent':apiUA},1000000,18000);
  const captured=Date.now(),result={fetched_at:new Date(captured).toISOString(),data:sbArchiveRows(payload,plan,captured)};
  await sbCachePut(db,id,result,6*3600000,captured);return {body:result};
}

async function sbMeasureHandle(request,env,url,db,now) {
  if(url.pathname!=='/api/measurebench/answer') return apiFailure(404,'unknown_endpoint','Unknown calculation endpoint.');
  apiParams(url,[]);
  if(!/^application\/json(?:;|$)/i.test(request.headers.get('Content-Type')||'')) return apiFailure(415,'content_type','Send a JSON calculation request.');
  let value;try{value=await body(request,2048);}catch{return apiFailure(400,'invalid_request','Send one query of at most 300 characters.');}
  if(Object.keys(value).some(k=>k!=='query')||typeof value.query!=='string') return apiFailure(400,'invalid_request','Send one calculation query.');
  const query=value.query.trim().replace(/\s+/g,' ');
  if(!query||query.length>300||/[\x00-\x1f\x7f]/.test(query)) return apiFailure(400,'invalid_request','Use a query of 1–300 characters.');
  if(!env.WOLFRAM_APP_ID) return apiFailure(503,'not_configured','Optional Wolfram answers are awaiting the site API configuration. Local calculations are ready.');
  const id=sbVersion+':wolfram:'+await sbHash(query),cached=await sbCacheGet(db,id,now);
  if(cached) return {body:{...cached,cached:true}};
  const date=new Date(now),day=Math.floor(now/sbDay),month=date.toISOString().slice(0,7),monthEnd=Date.UTC(date.getUTCFullYear(),date.getUTCMonth()+1,1);
  // Reserve both limits in one atomic write, including failed provider calls.
  // Rejected daily requests cannot consume the rest of the month's allowance.
  const usage=await db.prepare('INSERT INTO measure_budget(month,hits,day,day_hits,expiry) VALUES(?,1,?,1,?) ON CONFLICT(month) DO UPDATE SET hits=hits+1,day=excluded.day,day_hits=CASE WHEN day=excluded.day THEN day_hits+1 ELSE 1 END WHERE hits<1000 AND CAST(day AS INTEGER)<=CAST(excluded.day AS INTEGER) AND (day<>excluded.day OR day_hits<50) RETURNING hits').bind(month,String(day),monthEnd).first();
  if(!usage) {
    const spent=await db.prepare('SELECT hits FROM measure_budget WHERE month=?').bind(month).first('hits');
    apiThrow(429,'quota_wait','The shared Wolfram allowance is reached (50 requests per UTC day, 1,000 per calendar month). Cached answers and local calculations remain available.',Math.ceil(((spent>=1000?monthEnd:(day+1)*sbDay)-now)/1000));
  }
  const target=new URL('https://api.wolframalpha.com/v1/result');
  target.searchParams.set('i',query);target.searchParams.set('appid',env.WOLFRAM_APP_ID);target.searchParams.set('units','metric');target.searchParams.set('timeout','5');
  const answer=(await sbRead(target.href,{Accept:'text/plain','User-Agent':apiUA},16384,8000)).trim();
  if(!answer||answer.length>8000||/^(?:Error\b|Invalid appid|Appid missing|<html|<!DOCTYPE)/i.test(answer)||answer.includes(env.WOLFRAM_APP_ID)) apiThrow(502,'no_answer','Wolfram could not provide a short answer for this query.');
  const captured=Date.now(),result={answer,source:'Wolfram Alpha',cached:false,fetched_at:new Date(captured).toISOString()};
  await sbCachePut(db,id,result,7*sbDay,captured);return {body:result};
}

async function secondBatchApiHandle(request,env,ctx) {
  try {
    const url=new URL(request.url),origin=request.headers.get('Origin'),measure=url.pathname.startsWith('/api/measurebench/');
    if(origin && origin!==ORIGIN) return apiFailure(403,'origin_denied','Origin is not allowed.');
    if(request.method==='OPTIONS') return {status:204};
    if(request.method!==(measure?'POST':'GET')) return apiFailure(405,'method_denied',measure?'Use POST for optional calculation requests.':'Use GET for public data requests.');
    if(measure && origin!==ORIGIN) return apiFailure(403,'origin_denied','Optional calculation requests must come from CoolCode.');
    const db=env.DB,now=Date.now();if(!db) return apiFailure(503,'storage_unavailable','The shared request limiter is unavailable.');
    if(!await allowed(db,request,new Date(now),'discovery-api')) return apiFailure(429,'client_wait','Too many requests. Please retry later.',300);
    await sbSchema(db);
    if(measure) return await sbMeasureHandle(request,env,url,db,now);
    if(url.pathname.startsWith('/api/screenradar/')) return await sbPersonHandle(request,env,url,db,now);
    return await sbArchiveHandle(request,env,url,db,now);
  }catch(error){
    if(error.api) return apiFailure(error.status,error.code,error.message,error.retry);
    return apiFailure(503,'temporarily_unavailable','The source or shared request service is temporarily unavailable. Local tools remain available.');
  }
}

// A transient, first-page citation list. Neither searches nor results enter D1.
const mintRoute="/api/mintmarks/search";
async function mintSearch(request,env) {
  const headers={'Cache-Control':'private, no-store','CDN-Cache-Control':'no-store',Vary:'Origin',
    'X-Content-Type-Options':'nosniff','Referrer-Policy':'no-referrer','Content-Type':'text/html; charset=utf-8',
    'Content-Security-Policy':"default-src 'none'; frame-ancestors 'none'; base-uri 'none'"};
  const reply=(status,html=null)=>new Response(html,{status,headers});
  if(request.headers.get('Origin')!==ORIGIN)return reply(403);
  Object.assign(headers,{'Access-Control-Allow-Origin':ORIGIN,'Access-Control-Allow-Methods':'POST, OPTIONS','Access-Control-Allow-Headers':'Content-Type'});
  if(request.method==='OPTIONS')return reply(204);
  if(request.method!=='POST')return reply(405);
  if(new URL(request.url).search||!/^application\/json(?:;|$)/i.test(request.headers.get('Content-Type')||''))return reply(400);
  let data;
  try{data=await body(request,1024);}catch{return reply(400);}
  const detail=new URL(request.url).pathname===mintDetailRoute;
  if(detail&&(!Number.isSafeInteger(data?.id)||data.id<1||typeof data.ticket!=='string'||!/^\w{8}-(?:\w{4}-){3}\w{12}$/.test(data.ticket)||Object.keys(data).length!==2))return reply(400);
  const q=typeof data?.q==='string'?data.q.trim():'';
  if(!detail&&(q.length<2||q.length>100||/[\u0000-\u001f\u007f]/u.test(q)||Object.keys(data).length!==1))return reply(400);
  const db=env.DB;
  if(!db||!env.NUMISTA_API_KEY)return reply(503);
  try{
    await sbSchema(db);
    const now=Date.now(),date=new Date(now),month=date.toISOString().slice(0,7);
    await db.prepare('DELETE FROM discovery_budget WHERE expiry<=?').bind(now).run();
    const grant=detail?'mint-ticket:'+await sbHash(data.ticket+'/'+data.id):'';
    if(detail&&!await db.prepare('SELECT hits FROM discovery_budget WHERE id=? AND expiry>?').bind(grant,now).first())return reply(403);
    // A shared two-second gap and an eight-second upstream timeout keep concurrent calls below ten.
    const slot=await db.prepare("INSERT INTO discovery_budget(id,hits,expiry) VALUES('mint-gap',1,?) ON CONFLICT(id) DO UPDATE SET expiry=excluded.expiry WHERE expiry<=? RETURNING hits").bind(now+2000,now).first();
    if(!slot)return reply(429);
    if(detail&&!await db.prepare('DELETE FROM discovery_budget WHERE id=? AND expiry>? RETURNING hits').bind(grant,now).first())return reply(403);
    await sbBudget(db,'mint-month:'+month,now,Date.UTC(date.getUTCFullYear(),date.getUTCMonth()+1,1),1900);
    if(detail){
      const x=await sbJson('https://api.numista.com/v3/types/'+data.id+'?lang=en',{'Numista-API-Key':env.NUMISTA_API_KEY,Accept:'application/json'},500000,8000);
      if(x.id!==data.id)return reply(502);
      const html=coinDetails(x);return html.includes(env.NUMISTA_API_KEY)?reply(502):reply(200,html);
    }
    const target=new URL('https://api.numista.com/v3/types');
    const canadian=/^Canada (1|5|10|25) cents? (\d{4})$/i.exec(q);
    const options=canadian?{q:canadian[1]+(canadian[1]==='1'?' cent':' cents'),issuer:'canada',year:canadian[2],count:'40'}:{q,count:'8'};
    target.search=new URLSearchParams({...options,lang:'en'}).toString();
    const result=await sbJson(target.href,{'Numista-API-Key':env.NUMISTA_API_KEY,Accept:'application/json'},500000,8000);
    if(!Array.isArray(result.types))return reply(502);
    const escape=s=>s.replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;');
    let html='<p>Catalogue information from <a href="https://en.numista.com/">Numista</a></p>';
    const matches=canadian?result.types.filter(row=>row.issuer?.name==='Canada' && new RegExp('^'+canadian[1]+' cents?\\b','i').test(row.title) && (!row.min_year||row.min_year<=+canadian[2]) && (!row.max_year||row.max_year>=+canadian[2])):result.types;
    for(const row of matches.slice(0,8)){
      if(!Number.isSafeInteger(row.id)||row.id<=0||typeof row.title!=='string'||row.title.includes(env.NUMISTA_API_KEY))continue;
      // A matched type may be opened once. Only a short-lived digest survives the search.
      const ticket=crypto.randomUUID();
      await sbBudget(db,'mint-ticket:'+await sbHash(ticket+'/'+row.id),now,Math.min(now+900000,(Math.floor(now/sbDay)+1)*sbDay),1);
      html+='<p><a data-ticket="'+ticket+'" data-n="'+row.id+'" href="https://en.numista.com/'+row.id+'">N#'+row.id+' · '+escape([row.issuer?.name,row.title,row.min_year&&[row.min_year,row.max_year!==row.min_year?row.max_year:null].filter(Boolean).join('–')].filter(Boolean).join(' · ').slice(0,220))+'</a></p>';
    }
    return html.includes(env.NUMISTA_API_KEY)?reply(502):reply(200,html);
  }catch(e){return reply(e?.status===429?429:502);}
}

// Search on request. No third-party bodies, query strings, or keys enter storage.
const publicCatalogues = new Map([
  ["/api/arttimeline/harvard", "HARVARD_ART_MUSEUMS_API_KEY"],
  ["/api/headlinevault/trove", "TROVE_API_KEY"],
  ["/api/datasetexplorer/us", "DATA_GOV_API_KEY"],
]);
const catText = (s, n = 200) =>
  typeof s === "string"
    ? s
        .replace(/<[^>]*>/g, " ")
        .replace(/\s+/g, " ")
        .trim()
        .slice(0, n)
    : "";
const catLine = (...fields) =>
  fields
    .map((v) => catText(v))
    .filter(Boolean)
    .join(" · ");
const catURL = (s, host) => {
  try {
    const u = new URL(s);
    return u.protocol === "https:" &&
      !u.username &&
      !u.password &&
      host.test(u.hostname)
      ? u.href
      : "";
  } catch {
    return "";
  }
};
async function catalogueLookup(path, q, key) {
  const headers = { Accept: "application/json" };
  let url;
  if (path.endsWith("/harvard")) {
    url = new URL("https://api.harvardartmuseums.org/object");
    url.search = new URLSearchParams({
      apikey: key,
      keyword: q,
      size: "10",
      fields:
        "id,title,dated,datebegin,culture,medium,people,dimensions,classification,copyright,creditline,objectnumber",
    });
  } else if (path.endsWith("/trove")) {
    url = new URL("https://api.trove.nla.gov.au/v3/result");
    url.search = new URLSearchParams({
      q,
      category: "newspaper",
      encoding: "json",
      n: "10",
      reclevel: "brief",
    });
    headers["X-API-KEY"] = key;
  } else {
    url = new URL("https://api.gsa.gov/technology/datagov/v4/search");
    url.search = new URLSearchParams({ q, per_page: "10" });
    headers["X-Api-Key"] = key;
  }
  const data = await sbJson(url.href, headers, 4000000, 15000);
  let rows;
  if (path.endsWith("/harvard")) {
    rows = data.records
      .filter((x) => Number.isSafeInteger(x.id) && x.id > 0)
      .map((x) => ({
        title: catText(x.title) || "Object " + x.id,
        url: "https://harvardartmuseums.org/collections/object/" + x.id,
        info: catLine(
          x.dated,
          x.people?.map((p) => p.name).join(", "),
          x.culture,
          x.medium || x.classification,
          x.dimensions,
        ),
        note: catLine(x.creditline, x.objectnumber, x.copyright),
        // Harvard serves some images only inside its own viewer.
        year: Number.isInteger(x.datebegin) && x.datebegin > -99999 && x.datebegin < 3000 ? x.datebegin : null,
      }));
  } else if (path.endsWith("/trove")) {
    if (!Array.isArray(data.category)) throw Error();
    const set = data.category.find((x) => x.code === "newspaper")?.records;
    if (set && Number(set.total) > 0 && !Array.isArray(set.article))
      throw Error();
    rows = (set?.article || [])
      .filter((x) => /^\d+$/.test(String(x.id)))
      .map((x) => ({
        title: catText(x.heading) || "Newspaper article",
        url: "https://trove.nla.gov.au/newspaper/article/" + x.id,
        info: catLine(
          x.date,
          x.title?.title || x.title,
          x.page ? "page " + x.page : "",
          x.category,
        ),
      }));
  } else {
    rows = data.results
      .filter((x) => /^[\w-]+$/.test(x.slug || ""))
      .map((x) => ({
        title: catText(x.title) || x.slug,
        url: "https://catalog.data.gov/dataset/" + x.slug,
        info: catLine(
          x.publisher,
          catText(x.dcat?.modified).slice(0, 10),
          x.has_download ? "Download listed" : "",
          x.dcat?.license,
        ),
        note: catText(x.description || x.dcat?.description, 260),
      }));
  }
  return rows.slice(0, 10);
}
async function publicCatalogue(request, env, path) {
  const headers = {
    "Cache-Control": "private, no-store",
    "CDN-Cache-Control": "no-store",
    Vary: "Origin",
    "Content-Type": "application/json",
    "X-Content-Type-Options": "nosniff",
  };
  const reply = (status, s = null) => new Response(s, { status, headers });
  if (request.headers.get("Origin") !== ORIGIN) return reply(403);
  Object.assign(headers, {
    "Access-Control-Allow-Origin": ORIGIN,
    "Access-Control-Allow-Methods": "POST, OPTIONS",
    "Access-Control-Allow-Headers": "Content-Type",
  });
  if (request.method === "OPTIONS") return reply(204);
  if (request.method !== "POST") return reply(405);
  if (
    new URL(request.url).search ||
    !/^application\/json(?:;|$)/i.test(
      request.headers.get("Content-Type") || "",
    )
  )
    return reply(400);
  let input;
  try {
    input = await body(request, 1024);
  } catch {
    return reply(400);
  }
  const q = typeof input?.q === "string" ? input.q.trim() : "";
  if (
    q.length < 2 ||
    q.length > 100 ||
    /[\u0000-\u001f\u007f]/.test(q) ||
    Object.keys(input).length !== 1
  )
    return reply(400);
  const key = env[publicCatalogues.get(path)],
    db = env.DB;
  if (!key || !db) return reply(503);
  try {
    const now = Date.now(),
      day = Math.floor(now / sbDay),
      min = Math.floor(now / 60000);
    if (!(await allowed(db, request, new Date(now), "catalogue")))
      return reply(429);
    await sbSchema(db);
    await db
      .prepare("DELETE FROM discovery_budget WHERE expiry<=?")
      .bind(now)
      .run();
    await sbBudget(db, path + ":minute:" + min, now, (min + 1) * 60000, 30);
    await sbBudget(db, path + ":day:" + day, now, (day + 1) * sbDay, 1500);
    const text = JSON.stringify({ rows: await catalogueLookup(path, q, key) });
    return text.includes(key) || text.includes(encodeURIComponent(key))
      ? reply(502)
      : reply(200, text);
  } catch (e) {
    return reply(e?.status === 429 ? 429 : 502);
  }
}
const mintDetailRoute = "/api/mintmarks/detail";
const coinEscape = (s) =>
  String(s)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
function coinDetails(x) {
  const facts = [
    catText(x.composition?.text),
    catText(x.technique?.text),
    ...["weight", "size", "thickness"].map((k, i) =>
      Number.isFinite(x[k]) ? k + " " + x[k] + (i ? " mm" : " g") : "",
    ),
    catText(
      x.mints
        ?.map((m) => m.name)
        .filter(Boolean)
        .join(", "),
    ),
  ].filter(Boolean);
  let photos = "";
  for (const [side, label] of [
    ["obverse", "Front"],
    ["reverse", "Back"],
  ]) {
    const face = x[side];
    if (!face) continue;
    const image = catURL(
      String(face.thumbnail || face.picture).replace(/^http:/, "https:"),
      /(^|\.)numista\.com$/,
    );
    const credit = catText(face.picture_copyright, 500),
      licence = catURL(
        String(face.license_url).replace(/^http:/, "https:"),
        /^(www\.)?creativecommons\.org$/,
      );
    const owner = catURL(face.picture_copyright_url, /./);
    const open =
      licence &&
      /^\/(licenses\/by(-sa)?|publicdomain\/(zero|mark))\/[0-9]+\.[0-9]+(?:\/|$)/.test(
        new URL(licence).pathname,
      );
    // Keep the photographer and stated terms visible even when only the source can show the picture.
    if (credit && !(image && open))
      facts.push(
        label +
          " photo at Numista · " +
          credit +
          " · " +
          (catText(face.license_name) ||
            licence ||
            "Check rights on the record"),
      );
    if (image && credit && open)
      photos +=
        '<span data-photo="' +
        coinEscape(image) +
        '" data-side="' +
        label +
        '" data-credit="' +
        coinEscape(credit) +
        '" data-owner="' +
        coinEscape(owner) +
        '" data-license="' +
        coinEscape(licence) +
        '" data-label="' +
        coinEscape(catText(face.license_name) || licence) +
        '"></span>';
  }
  const summary =
    facts.join(" · ") || "See the catalogue record for specifications.";
  return (
    '<p>Source <a href="https://en.numista.com/' +
    x.id +
    '">Numista N#' +
    x.id +
    "</a></p><p>" +
    coinEscape(summary) +
    "</p>" +
    photos
  );
}
