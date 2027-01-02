// Separate from sampled page loads. Never take an arbitrary fragment, page,
// referrer path or visitor ID. The 2026-12-18 LAC index has IDs 1 through 29404.
async function shareOffice(request,env){
  const skip={status:204};
  if(request.method!=='POST')return errorResponse(405,'Use POST.');
  if(request.headers.get('Sec-GPC')==='1'||request.headers.get('DNT')==='1'||
     automationDetection(request).family!==null)return skip;
  if(!/^text\/plain(?:;|$)/i.test(request.headers.get('Content-Type')||''))
    return errorResponse(415,'Use text/plain.');
  const input=await body(request,300);
  const {office,domain}=input;
  if(new URL(request.url).search||!onlyKeys(input,['office','domain'])||
     !Number.isSafeInteger(office)||office<1||office>29404||
     !domain||domain==='coolcode.ca'||referralDomain(domain)!==domain)
    return errorResponse(400,'Invalid record.');
  const db=env.DB, secret=env.TOOL_REACH_KEY, now=new Date();
  if(!secret)return skip;
  const status=await d1Status(db,now);
  if((status && status.mode!=='normal')||await excludedTraffic(db,request,secret))return skip;
  if(!await allowed(db,request,now,'share-office'))return errorResponse(429,'Please try again later.');
  const day=dayOf(now);
  const key=await crypto.subtle.sign('HMAC',await cohortKey(secret),
    encoder.encode('share-office-v1|'+day+'|'+domain+'|'+office));
  // Admit at most 256 pairs each UTC day. Old pairs continue to count. Only
  // the third view reveals the pair. No join key with other tables or days.
  await db.prepare(`INSERT INTO sharing_records(day,code,domain,office,views)
    SELECT ?1,?2,NULL,NULL,1 WHERE
      EXISTS(SELECT 1 FROM sharing_records WHERE day=?1 AND code=?2)
      OR NOT EXISTS(SELECT 1 FROM sharing_records WHERE day=?1 LIMIT 1 OFFSET 255)
    ON CONFLICT(day,code) DO UPDATE SET
      domain=CASE WHEN views=2 THEN ?3 ELSE domain END,
      office=CASE WHEN views=2 THEN ?4 ELSE office END, views=views+1`)
    .bind(day,ownerHex(key.slice(0,16)),domain,office).run();
  return skip;
}
