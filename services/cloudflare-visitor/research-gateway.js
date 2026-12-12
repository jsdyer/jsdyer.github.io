// Public charts use fixed upstream operations. The visitor can select an
// origin or search terms, never a fetch destination, API method or credential.
const researchDay = 86400000;
const researchPaths = new Set(['/api/govgrade/history','/api/headlinevault/counts']);
function researchInvalid(message) { return apiThrow(400,'invalid_parameter',message); }
function researchMalformed() { return apiThrow(502,'invalid_source','The source did not return a complete, verifiable series.'); }

function researchOrigin(input) {
  const value=input.origin;
  const invalid=()=>researchInvalid('Use a public HTTP or HTTPS site without a path, port or credentials.');
  if (!onlyKeys(input,['origin']) || typeof value!=='string' || value.length>265 ||
      !/^https?:\/\/[a-z0-9.-]+$/i.test(value)) return invalid();
  let target;
  try { target=new URL(value); } catch { return invalid(); }
  const host=target.hostname;
  if (target.origin!==value.toLowerCase() || host.length>253 ||
      !/^(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+(?:[a-z]{2,63}|xn--[a-z0-9-]{2,59})$/.test(host) ||
      /\.(?:localhost|local|internal|lan|home|arpa|onion|test|invalid|example)$/.test(host)) return invalid();
  return target.origin;
}

function researchNews(input, now) {
  const mode=input.mode, text=input.query;
  if (!onlyKeys(input,['query','mode','end']) || !['phrase','all','any'].includes(mode) ||
      typeof text!=='string' || !/^[\p{L}\p{M}\p{N} .’'-]{1,80}$/u.test(text)) {
    return researchInvalid('Use ordinary words, up to 80 characters.');
  }
  const words=text.trim().normalize('NFC').split(/ +/);
  if (words.length>8 || words.some(w=>!/[\p{L}\p{N}]/u.test(w))) {
    return researchInvalid('Enter one to eight words.');
  }
  // Match the weekly publication window in Headline Vault. Do not use the
  // current partial week or the most recent three days of delayed indexing.
  const cutoff=new Date(now-3*researchDay);
  const last=Date.parse(dayOf(cutoff))-(cutoff.getUTCDay()||7)*researchDay;
  const end=input.end===undefined ? dayOf(new Date(last)) : input.end;
  const stop=new Date(end);
  if (typeof end!=='string' || !/^\d{4}-\d{2}-\d{2}$/.test(end) ||
      !Number.isFinite(stop.getTime()) || dayOf(stop)!==end || stop.getUTCDay()!==0 ||
      stop.getTime()>last || stop.getTime()<last-103*7*researchDay) {
    return researchInvalid('Choose a completed Sunday in the available range.');
  }
  const q=mode==='phrase' ? '"'+words.join(' ')+'"' :
    words.map(w=>'"'+w+'"').join(mode==='all'?' AND ':' OR ');
  return {q,cs:'34412234',platform:'onlinenews-mediacloud',start:dayOf(new Date(stop.getTime()-83*researchDay)),end};
}

function researchNumber(v) {
  return typeof v==='string' && /^\d+(?:\.\d+)?$/.test(v) ? Number(v) : v;
}

function researchCruxRows(data,origin) {
  const record=data?.record, periods=record?.collectionPeriods;
  if (record?.key?.origin?.replace(/\/$/,'')!==origin || record?.key?.formFactor!=='PHONE') researchMalformed();
  const values=record.metrics?.largest_contentful_paint?.percentilesTimeseries?.p75s;
  if (!values) return [];
  if (!Array.isArray(values) || !Array.isArray(periods) || periods.length!==values.length || periods.length>40) researchMalformed();
  const date=parts=>{
    const {year,month,day}=parts||{};
    if (![year,month,day].every(Number.isInteger)) researchMalformed();
    const ms=Date.UTC(year,month-1,day);
    if (!Number.isFinite(ms) || year<2008 || year>9999 || new Date(ms).getUTCDate()!==day || month<1 || month>12) researchMalformed();
    return ms;
  };
  const rows=[];
  let prev=0;
  for (let i=0;i<values.length;i++) {
    const a=date(periods[i]?.firstDate), b=date(periods[i]?.lastDate);
    if (b-a!==27*researchDay || b<=prev) researchMalformed();
    prev=b;
    const v=researchNumber(values[i]);
    if (v===null || v==='NaN') continue;
    if (!Number.isFinite(v) || v<0) researchMalformed();
    rows.push([dayOf(new Date(a)),dayOf(new Date(b)),v]);
  }
  return rows;
}

function researchNewsRows(data,start) {
  const values=data?.count_over_time?.counts;
  if (!Array.isArray(values) || values.length!==84) researchMalformed();
  const daily=new Map();
  for (const item of values) {
    const key=item?.date?.slice(0,10), n=researchNumber(item?.count), total=researchNumber(item?.total_count);
    if (!key || daily.has(key) || !Number.isSafeInteger(n) || !Number.isSafeInteger(total) || n<0 || total<n) researchMalformed();
    daily.set(key,[n,total]);
  }
  const rows=[];
  for(let i=0;i<84;i++){
    const day=dayOf(new Date(Date.parse(start)+i*researchDay));
    if (!daily.has(day)) researchMalformed();
    if (i%7===0) rows.push([day,0,0]);
    const week=rows[rows.length-1], [count,total]=daily.get(day);
    week[1]+=count;
    week[2]+=total;
  }
  return rows;
}

async function researchFetch(isNews,params,key) {
  const headers={'Accept':'application/json','User-Agent':apiUA};
  const target=isNews ? 'https://search.mediacloud.org/api/search/count-over-time?'+new URLSearchParams(params) :
    'https://chromeuxreport.googleapis.com/v1/records:queryHistoryRecord';
  if (isNews) headers['Authorization']='Token '+key;
  else {
    headers['X-Goog-Api-Key']=key;
    headers['Content-Type']='application/json';
  }
  const signal=AbortSignal.timeout(18000);
  let response;
  try {
    response=await fetch(target,{method:isNews?'GET':'POST',redirect:'manual',headers,signal,cache:'no-store',
      body:isNews?undefined:JSON.stringify({origin:params.origin,formFactor:'PHONE',collectionPeriodCount:40,metrics:['largest_contentful_paint']})});
  } catch {
    apiThrow(signal.aborted?504:502,signal.aborted?'source_timeout':'source_network','The data provider could not be reached.');
  }
  if (!response.ok) {
    await response.body?.cancel();
    if (!isNews && response.status===404) return [];
    if (response.status===429) apiThrow(429,'quota_wait','The provider is limiting requests. Please try later.',60);
    if ([401,403].includes(response.status)) apiThrow(503,'source_authentication','The provider connection is unavailable.');
    apiThrow(502,'source_failure','The provider did not return measurements.');
  }
  try {
    const raw=JSON.parse(await apiRead(response,256000));
    return isNews?researchNewsRows(raw,params.start):researchCruxRows(raw,params.origin);
  } catch(e) {
    if (e.api) throw e;
    researchMalformed();
  }
}

async function researchBudget(db,isNews,now) {
  if (!isNews) {
    // Leave capacity for the scheduled CrUX collector in this Google project.
    await apiBudget(db,'live-crux',now,60000,12);
    return;
  }
  // One atomic lease per account across all Cloudflare locations. Budget
  // leaves room for saved samples within the normal 4,000 requests/week.
  const lease=await db.prepare('INSERT INTO gateway_budget(id,hits,expiry) VALUES(?,1,?) ON CONFLICT(id) DO UPDATE SET expiry=excluded.expiry WHERE expiry<=? RETURNING expiry')
    .bind('live-news-lease',now+32000,now).first();
  if(!lease){
    const until=await db.prepare('SELECT expiry FROM gateway_budget WHERE id=?').bind('live-news-lease').first('expiry');
    apiThrow(429,'source_pacing','Another news count just ran. Please wait before searching again.',Math.max(1,Math.ceil(((until||now+32000)-now)/1000)));
  }
  await apiBudget(db,'live-news-day',now,researchDay,450);
}

async function researchHandle(request,env,url) {
  if (request.headers.get('Origin')!==ORIGIN) return apiFailure(403,'origin_denied','Use the search form on CoolCode.');
  if (request.method!=='POST') return apiFailure(405,'method_denied','Use the search form on CoolCode.');
  if (url.search || request.headers.get('content-type')?.split(';')[0].trim().toLowerCase()!=='application/json') {
    return apiFailure(400,'invalid_request','Use a JSON request without URL parameters.');
  }
  let input;
  try { input=await body(request,1024); }
  catch(e) {return apiFailure(e instanceof RangeError?413:400,'invalid_request','Check the search fields.');}
  const now=Date.now(), date=new Date(now), db=env.DB, isNews=url.pathname==='/api/headlinevault/counts';
  const params=isNews?researchNews(input,now):{origin:researchOrigin(input)};
  const key=(isNews?env.MEDIA_CLOUD_API_KEY:env.GOOGLE_WEB_PERF_API_KEY)?.trim();
  if (!key) return apiFailure(503,'not_configured','Live search is unavailable. Saved data is still available.');
  if (!db) return apiFailure(503,'storage_unavailable','The shared request limiter is unavailable.');
  if (!await allowed(db,request,date,isNews?'news-counts':'crux-history')) {
    return apiFailure(429,'client_wait','Too many lookups. Please try later.',300);
  }
  await apiSchema(db);
  // Cache only dated numeric rows, without query, URL, request headers or credentials.
  const salt=await db.prepare('SELECT secret FROM salts WHERE day=?').bind(dayOf(date)).first('secret');
  if(!salt) return apiFailure(503,'storage_unavailable','The shared request service is unavailable.');
  const hash=await crypto.subtle.digest('SHA-256',encoder.encode(JSON.stringify([salt,url.pathname,params])));
  const id='research-v1-'+Array.from(new Uint8Array(hash),x=>x.toString(16).padStart(2,'0')).join('');
  const cached=await db.prepare('SELECT payload FROM gateway_cache WHERE id=? AND expiry>?').bind(id,now).first('payload');
  let saved;
  if (cached) saved=JSON.parse(cached);
  else {
    await researchBudget(db,isNews,now);
    const rows=await researchFetch(isNews,params,key);
    const captured=Date.now();
    saved={rows,fetched_at:new Date(captured).toISOString()};
    await db.batch([
      db.prepare('DELETE FROM gateway_cache WHERE expiry<=?').bind(captured),
      db.prepare('DELETE FROM gateway_budget WHERE expiry<=?').bind(captured),
      db.prepare('INSERT INTO gateway_cache(id,payload,expiry,touched) VALUES(?,?,?,?) ON CONFLICT(id) DO UPDATE SET payload=excluded.payload,expiry=excluded.expiry,touched=excluded.touched')
        .bind(id,JSON.stringify(saved),captured+21600000,captured),
      db.prepare('DELETE FROM gateway_cache WHERE id IN (SELECT id FROM gateway_cache ORDER BY touched DESC,id DESC LIMIT -1 OFFSET 256)'),
    ]);
  }
  if (!saved.rows.length) return apiFailure(404,'no_data','No eligible phone history was published for this site.');
  return {body:{data:{...(isNews?{collection:34412234}:{origin:params.origin}),rows:saved.rows},fetched_at:saved.fetched_at}};
}
