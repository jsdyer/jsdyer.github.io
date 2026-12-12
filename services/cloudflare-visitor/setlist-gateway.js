// Setlist Atlas. Direct, non-commercial display only. Never persist results or queries.
async function setlistApiHandle(request,env,url) {
  if(request.headers.get('Origin')!==ORIGIN) return apiFailure(403,'origin_denied','Open Setlist Atlas on CoolCode.');
  if(request.method!=='POST') return apiFailure(405,'method_denied','Use POST for concert searches.');
  if(url.search || request.headers.get('Content-Type')?.split(';')[0].trim().toLowerCase()!=='application/json')
    return apiFailure(400,'invalid_parameter','Send the search fields in a JSON body.');
  let input;
  try { input=await body(request,4096); }
  catch(error){return apiFailure(error instanceof RangeError?413:400,'invalid_parameter','Check the search fields.');}
  const target=new URL('https://api.setlist.fm/rest/1.0/search/setlists');
  const text=/^[^\u0000-\u001f\u007f]{1,150}$/u;
  const fields={artistName:text,cityName:text,cityId:/^[1-9]\d{0,9}$/,countryCode:/^[A-Z]{2}$/,venueName:text,
    tourName:text,year:/^\d{4}$/,date:/^(0[1-9]|[12]\d|3[01])-(0[1-9]|1[0-2])-\d{4}$/,p:/^[1-9]\d{0,7}$/};
  for(const [name,value] of Object.entries(input)) {
    if(!Object.hasOwn(fields,name) || typeof value!=='string' || value.trim()!==value || !fields[name].test(value))
      return apiFailure(400,'invalid_parameter','Check the concert search fields.');
    target.searchParams.set(name,value);
  }
  if(!['artistName','cityName','cityId','countryCode','venueName','tourName','year','date'].some(name=>input[name]) ||
     input.date && input.year || input.cityId && input.cityName)
    return apiFailure(400,'invalid_parameter','Use one or more concert filters.');
  const token=env.SETLIST_FM_API_KEY?.trim(),db=env.DB,now=Date.now();
  if(!token) return apiFailure(503,'not_configured','Live concert search is offline. You can compare your own lists.');
  if(!db) return apiFailure(503,'storage_unavailable','The shared request limiter is unavailable.');
  if(!await allowed(db,request,new Date(now),'tool-api'))
    return apiFailure(429,'client_wait','Please wait a few minutes between groups of searches.',300);
  await apiSchema(db);
  const lease=await db.prepare('INSERT INTO gateway_budget(id,hits,expiry) VALUES(?,1,?) ON CONFLICT(id) DO UPDATE SET expiry=excluded.expiry WHERE expiry<=? RETURNING hits')
    .bind('setlist:pace',now+1000,now).first();
  if(!lease) {
    const until=await db.prepare('SELECT expiry FROM gateway_budget WHERE id=?').bind('setlist:pace').first('expiry');
    return apiFailure(429,'source_pacing','Please pause between concert searches.',Math.max(1,Math.ceil((Number(until||now)-now)/1000)));
  }
  await apiBudget(db,'setlist:day',now,86400000,1400);
  let response;
  try {
    response=await fetch(target.href,{headers:{Accept:'application/json','Accept-Language':'en','User-Agent':apiUA,'x-api-key':token},
      signal:AbortSignal.timeout(12000),redirect:'manual',cache:'no-store'});
  } catch {return apiFailure(502,'source_network','The concert service could not be reached.');}
  const fetched_at=new Date().toISOString();
  if(!response.ok) {
    await response.body?.cancel();
    if(response.status===404) return {body:{fetched_at,data:{total:0,page:Number(input.p||1),itemsPerPage:20,setlist:[]}}};
    if(response.status===429) {
      const delay=Math.max(60,Math.min(86400,Number(response.headers.get('Retry-After'))||60));
      await db.prepare('UPDATE gateway_budget SET expiry=MAX(expiry,?) WHERE id=?').bind(Date.now()+delay*1000,'setlist:pace').run();
      return apiFailure(429,'source_busy','The concert service is taking a break. Please try later.',delay);
    }
    return apiFailure(502,[401,403].includes(response.status)?'source_authentication':'source_failure','Live concert search is unavailable. Please try again later.');
  }
  try {
    const raw=await apiRead(response,2000000);
    const data=JSON.parse(raw);
    if(JSON.stringify(data).includes(token) || !Array.isArray(data?.setlist) || !Number.isInteger(data.total) ||
        !Number.isInteger(data.page) || !Number.isInteger(data.itemsPerPage) ||
        !data.setlist.every(s=>s?.artist?.name && s.venue?.name && s.url && s.id && s.eventDate)) throw new Error();
    return {body:{fetched_at,data}};
  } catch(error) {
    if(error.api) throw error;
    return apiFailure(502,'invalid_source','The concert service sent an unexpected reply.');
  }
}
