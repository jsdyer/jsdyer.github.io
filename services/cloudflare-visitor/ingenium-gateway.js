// Signal Relics: live object metadata under Ingenium's non-commercial display permission.
// No background collection, image retrieval, search/result persistence or raw provider errors.
const ingeniumFields=['id','objCatalogueNumber','objName','objModel','objManufacturer_Name','objManufacturer_City','objManufacturer_State','objManufacturer_Country','objManufactured_DateFrom','objManufactured_DateTo','objManufactured_DateQualifier'];
const ingeniumPageSize=20;
const ingeniumSearchText=/^[\p{L}\p{N}]+(?: [\p{L}\p{N}]+)*$/u;
function ingeniumText(value) {
  if(Array.isArray(value)) return value.filter(v=>typeof v==='string').map(v=>v.slice(0,300)).join('; ').slice(0,600);
  return typeof value==='string'?value.slice(0,600):'';
}
function ingeniumYear(value) {
  const n=typeof value==='number'?value:typeof value==='string'&&/^-?\d{1,4}$/.test(value)?Number(value):NaN;
  return Number.isInteger(n)&&n!==0&&Math.abs(n)<=9999?n:null;
}
function ingeniumNumber(value) {
  return (typeof value==='number'||typeof value==='string'&&/^\d+$/.test(value))&&Number.isSafeInteger(Number(value))&&Number(value)>=0?Number(value):null;
}
function ingeniumProjection(data,offset,token) {
  const total=ingeniumNumber(data?.total), start=ingeniumNumber(data?.offset), limit=ingeniumNumber(data?.limit);
  if(total===null||start!==offset||limit!==ingeniumPageSize||!Array.isArray(data?.docs)||data.docs.length>limit||
     data.docs.length>Math.max(0,total-offset)||JSON.stringify(data).includes(token)) throw new Error('Unexpected source response');
  const records=data.docs.map(doc=>{
    if(!doc||typeof doc!=='object'||Array.isArray(doc)) throw new Error('Malformed object');
    // The API id is the full record identifier, including the part number.
    // objCatalogueNumber identifies the whole object and is NOT a public record URL.
    const number=typeof doc.id==='string'?doc.id.trim():'';
    if(!/^\d{4}\.\d{1,12}\.\d{1,12}(?:\.\d{1,12})*$/.test(number)||number.length>80) throw new Error('Invalid record identifier');
    const accession=ingeniumText(doc.objCatalogueNumber).trim();
    return {number,accession:/^\d{4}\.\d{1,12}$/.test(accession)?accession:number,title:ingeniumText(doc.objName)||'Untitled object',model:ingeniumText(doc.objModel),
      maker:ingeniumText(doc.objManufacturer_Name),location:[doc.objManufacturer_City,doc.objManufacturer_State,doc.objManufacturer_Country].map(ingeniumText).filter(Boolean).join(', '),
      from:ingeniumYear(doc.objManufactured_DateFrom),to:ingeniumYear(doc.objManufactured_DateTo),qualifier:ingeniumText(doc.objManufactured_DateQualifier),
      url:'https://collections.ingenium.ca/en/id/'+encodeURIComponent(number)+'/'};
  });
  return {total,offset,limit,records};
}
async function ingeniumApiHandle(request,env,url) {
  const invalid=()=>apiFailure(400,'invalid_parameter','Enter a search of 2–100 letters, digits and spaces.');
  if(request.headers.get('Origin')!==ORIGIN) return apiFailure(403,'origin_denied','Open Signal Relics on CoolCode.');
  if(request.method!=='POST') return apiFailure(405,'method_denied','Use the collection search form.');
  if(url.search||request.headers.get('Content-Type')?.split(';')[0].trim().toLowerCase()!=='application/json') return invalid();
  let input;
  try {input=await body(request,1024);} catch {return invalid();}
  if(Object.keys(input).length!==2||typeof input.query!=='string'||input.query.length<2||input.query.length>100||
     !ingeniumSearchText.test(input.query)||!Number.isSafeInteger(input.page)||input.page<1||input.page>10) return invalid();
  const token=env.INGENIUM_API_TOKEN?.trim(), db=env.DB, now=Date.now();
  if(!token) return apiFailure(503,'not_configured','Live Ingenium search is not connected yet. Open the museum catalogue or browse the reviewed selection.');
  if(!db) return apiFailure(503,'storage_unavailable','The request limiter is temporarily unavailable.');
  if(!await allowed(db,request,new Date(now),'ingenium-search')) return apiFailure(429,'client_wait','Please pause between groups of searches.',60);
  await apiSchema(db);
  const lease=await db.prepare('INSERT INTO gateway_budget(id,hits,expiry) VALUES(?,1,?) ON CONFLICT(id) DO UPDATE SET expiry=excluded.expiry WHERE expiry<=? RETURNING hits')
    .bind('ingenium:pace',now+1000,now).first();
  if(!lease) {
    const until=await db.prepare('SELECT expiry FROM gateway_budget WHERE id=?').bind('ingenium:pace').first('expiry');
    return apiFailure(429,'source_pacing','Please wait between collection searches.',Math.max(1,Math.ceil((Number(until||now)-now)/1000)));
  }
  await apiBudget(db,'ingenium:day',now,86400000,1000);
  await db.prepare('DELETE FROM gateway_budget WHERE expiry<=?').bind(now).run();
  const offset=(input.page-1)*ingeniumPageSize;
  let response;
  try {
    response=await fetch('https://api.ingenium.ca/collection/v1/search',{method:'POST',headers:{
      Accept:'application/json','Content-Type':'application/json',Authorization:'Bearer '+token,'User-Agent':apiUA
    },body:JSON.stringify({query:input.query,query_op:'AND',lang:'en',fields:ingeniumFields,itemType:'obj',
      limit:ingeniumPageSize,offset,sort:'score',dir:'desc'}),signal:AbortSignal.timeout(12000),redirect:'manual',cache:'no-store'});
  } catch {return apiFailure(502,'source_network','The museum search could not be reached. Try again later.');}
  if(!response.ok||response.status===204) {
    await response.body?.cancel();
    if(response.status===204) return {body:{fetched_at:new Date().toISOString(),data:{total:0,offset,limit:ingeniumPageSize,records:[]}}};
    if(response.status===429) {
      const delay=Math.max(60,Math.min(86400,Number(response.headers.get('Retry-After'))||60));
      await db.prepare('UPDATE gateway_budget SET expiry=MAX(expiry,?) WHERE id=?').bind(Date.now()+delay*1000,'ingenium:pace').run();
      return apiFailure(429,'source_busy','Ingenium is limiting requests. Try again later.',delay);
    }
    return apiFailure(502,[401,403].includes(response.status)?'source_authentication':'source_failure','Live collection search is temporarily unavailable.');
  }
  try {
    const data=ingeniumProjection(JSON.parse(await apiRead(response,512000)),offset,token);
    return {headers:{'Cache-Control':'private, no-store'},body:{fetched_at:new Date().toISOString(),data}};
  } catch(error) {
    if(error.api) throw error;
    return apiFailure(502,'invalid_source','Ingenium sent an unexpected response.');
  }
}
