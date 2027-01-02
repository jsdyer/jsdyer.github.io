// A row is shared by every arrival in the same daily source and landing group.
// No user ID, conversation address, search term or individual event is stored.
function aiLandingValid(value) {
  return typeof value==='string' && (value==='' || safeAiLanding(value)===value);
}
function aiToolValid(tool) {
  return known.has(tool) && !['noticeguide','pwncheck-kanon','admin'].includes(tool);
}
function aiChannelValid(signal) {
  return ['ref','tag','both'].includes(signal);
}
function aiCountry(value) {
  return typeof value==='string' && /^[A-Z]{2}$/.test(value) ? value : 'XX';
}
async function aiGroupMac(key,label) {
  return ownerHex(await crypto.subtle.sign('HMAC',key,encoder.encode('ai-group-v1|'+label))).slice(0,32);
}
// An action receipt identifies a bucket, never a browser. Every member gets
// the same receipt in a minute. Only the daily bucket is written to storage.
async function aiReceipt(key,code,minute) {
  const base=code+minute.toString(16).padStart(8,'0');
  return base+await aiGroupMac(key,'action|'+base);
}
async function shareAi(request,env) {
  const skip={status:204};
  if(request.method!=='POST')return errorResponse(405,'Use POST.');
  if(automationDetection(request).family!==null)return skip;
  if(!/^text\/plain(?:;|$)/i.test(request.headers.get('Content-Type')||''))
    return errorResponse(415,'Use text/plain.');
  const input=await body(request,512);
  const {service,signal,tool,path,eligible,action}=input;
  const receipt=Object.hasOwn(input,'action');
  if(new URL(request.url).search || (receipt?
    (!onlyKeys(input,['action'])||typeof action!=='string'||!/^[a-f0-9]{72}$/.test(action)):
    (!onlyKeys(input,['service','signal','tool','path','eligible'])||!aiDomains.has(service)||
     !aiChannelValid(signal)||!aiToolValid(tool)||!aiLandingValid(path)||typeof eligible!=='boolean')))
    return errorResponse(400,'Invalid assistant count.');
  const db=env.DB,secret=env.TOOL_REACH_KEY,now=new Date(),minute=Math.floor(now.getTime()/minuteMs);
  if(!secret||!exactAddress(request.headers.get('CF-Connecting-IP')))return skip;
  const key=await cohortKey(secret);
  const at=receipt?parseInt(action.slice(32,40),16):minute;
  if(receipt&&(at>minute||at<minute-30||action!==await aiReceipt(key,action.slice(0,32),at)))return skip;
  const status=await d1Status(db,now);
  if((status&&status.mode!=='normal')||await excludedTraffic(db,request,secret))return skip;
  if(!await allowed(db,request,now,'share-ai'))return errorResponse(429,'Please try again later.');
  const day=dayOf(new Date(at*minuteMs));
  if(receipt){
    // An action just after midnight belongs to the opening day.
    await db.prepare('UPDATE sharing_ai_counts SET actions=actions+1 WHERE day=? AND code=? AND actions<eligible')
      .bind(day,action.slice(0,32)).run();
    return skip;
  }
  const country=aiCountry(request.cf?.country);
  const code=await aiGroupMac(key,JSON.stringify([day,service,signal,tool,path,country]));
  const saved=await db.prepare(`INSERT INTO sharing_ai_counts(day,code,service,signal,tool,path,country,opens,eligible,actions)
    SELECT ?1,?2,?3,?4,?5,?6,?7,1,?8,0 WHERE
      EXISTS(SELECT 1 FROM sharing_ai_counts WHERE day=?1 AND code=?2)
      OR NOT EXISTS(SELECT 1 FROM sharing_ai_counts WHERE day=?1 LIMIT 1 OFFSET 511)
    ON CONFLICT(day,code) DO UPDATE SET opens=opens+1,eligible=eligible+excluded.eligible RETURNING opens`)
    .bind(day,code,service,signal,tool,path,country,Number(eligible)).first();
  if(!saved||!eligible)return skip;
  return {status:204,headers:{'X-CoolCode-AI':await aiReceipt(key,code,minute)}};
}

async function aiSharingRange(db,start,end) {
  const [first,counts,samples]=await Promise.all([
    db.prepare('SELECT MIN(day) AS first FROM sharing_ai_counts').first(),
    db.prepare('SELECT day,service,signal,tool,path,country,opens,eligible,actions FROM sharing_ai_counts WHERE day BETWEEN ? AND ? ORDER BY day,opens DESC').bind(start,end).all(),
    db.prepare('SELECT day,until_ms,summary FROM edge_ai_sample_days WHERE day BETWEEN ? AND ? ORDER BY day').bind(start,end).all()
  ]);
  const dates=new Map();
  function entry(day) {
    if(!validEdgeDay(day)||day<start||day>end)throw Error('Invalid assistant date');
    if(!dates.has(day))dates.set(day,{ai:[]});
    return dates.get(day);
  }
  function valid(service,path,country) {
    // The catalogue can change. Keep the old total even if a public path
    // no longer passes the current display rules.
    return aiDomains.has(service)&&typeof path==='string'&&aiCountry(country)===country;
  }
  for(const {day,service,signal,tool,path,country,opens,eligible,actions} of counts.results) {
    if(!valid(service,path,country)||!aiChannelValid(signal)||
       typeof tool!=='string'||tool.length>64||!experimentName.test(tool)||
       ![opens,eligible,actions].every(Number.isSafeInteger)||opens<1||actions<0||actions>eligible||eligible>opens)
      throw Error('Invalid assistant group');
    entry(day).ai.push({service,signal,tool,path:aiLandingValid(path)?path:'',country,opens,eligible,actions});
  }
  for(const {day,until_ms,summary} of samples.results) {
    const {from,rows}=JSON.parse(summary),lo=Date.parse(day),at=Date.parse(from);
    if(!Number.isFinite(at)||at<lo||at>=until_ms||!Number.isSafeInteger(until_ms)||until_ms>lo+dayMs)
      throw Error('Invalid assistant sample');
    const d=entry(day);
    d.aiSampleFrom=new Date(at).toISOString();
    d.aiSampleUntil=new Date(until_ms).toISOString();
    d.aiSample=rows.map(({service,path,country,views})=>{
      if(!valid(service,path,country)||!Number.isSafeInteger(views)||views<1)throw Error('Invalid assistant row');
      return {service,path:aiLandingValid(path)?path:'',country,views};
    });
  }
  return {first:first?.first??null,dates};
}
