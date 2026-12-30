// Fixed, site-wide source groups. Never persist referring hosts, paths, search
// terms, tool IDs, address buckets or individual arrivals in this report.
const searchSources=new Map([
  ['google',['google.com','google.ca']],['googleOther',['google.com','google.ca']],
  ['duckduckgo',['duckduckgo.com']],['bing',['bing.com']]
]);
const searchDailySchema=`CREATE TABLE IF NOT EXISTS search_referral_days (
  day TEXT NOT NULL, source TEXT NOT NULL, total INTEGER NOT NULL,
  opens INTEGER NOT NULL, actions INTEGER NOT NULL,
  PRIMARY KEY(day,source)) WITHOUT ROWID`;
const searchCalendar=new Intl.DateTimeFormat('en-CA',{
  timeZone:'America/Los_Angeles',year:'numeric',month:'2-digit',day:'2-digit'
});
function searchDay(now){
  const parts=Object.fromEntries(searchCalendar.formatToParts(now).map(({type,value})=>[type,value]));
  return parts.year+'-'+parts.month+'-'+parts.day;
}
// Every eligible landing in a source group on one Pacific date gets the
// SAME code. No user IDs, individual times, cookies or per-visit lookup.
// The standard 30-minute observer returns that code on its first action.
async function sourceGroupCode(secret,day,source){
  const group=day+'|'+source;
  const signed=await crypto.subtle.sign('HMAC',await cohortKey(secret),encoder.encode('search-day-v1|'+group));
  return group+'|'+Array.from(new Uint8Array(signed,0,12),b=>b.toString(16).padStart(2,'0')).join('');
}
async function searchArrival(db,input,now,secret,clear,nav,actionReady){
  const source=input.searchSource;
  if(!searchSources.get(source)?.includes(input.via) || nav==='history'||nav==='reload')return;
  const day=searchDay(now),opened=Number(isOpen(clear,nav));
  await db.batch([db.prepare(searchDailySchema),db.prepare(
    `INSERT INTO search_referral_days(day,source,total,opens,actions) VALUES(?,?,1,?,0)
      ON CONFLICT(day,source) DO UPDATE SET total=total+1,opens=opens+excluded.opens`)
    .bind(day,source,opened)]);
  if(opened&&actionReady)return sourceGroupCode(secret,day,source);
}
async function recordReferralAction(db,input,now,secret){
  if(typeof input.referral!=='string'||input.referral.length>60||input.nav!=='navigate'||!secret)return;
  const [day,source]=input.referral.split('|');
  if(!searchSources.has(source) || (day!==searchDay(now) && day!==searchDay(new Date(now.getTime()-30*minuteMs))))return;
  if(input.referral!==await sourceGroupCode(secret,day,source))return;
  // Never create an action-only row. As with the other aggregate counts,
  // the client supplies the one-shot signal. Counts cannot identify people.
  await db.prepare(`UPDATE search_referral_days SET actions=actions+1
    WHERE day=? AND source=? AND actions<opens`).bind(day,source).run();
}
async function searchReferralReport(db,url,now){
  const params=url.searchParams,today=searchDay(now),through=params.get('through')??today;
  const n=params.get('days')??'30',days=Number(n);
  if([...params].length!==Number(params.has('days'))+Number(params.has('through')) ||
     !/^[1-9]\d{0,2}$/.test(n)||days>365||!/^\d{4}-\d\d-\d\d$/.test(through)||
     !Number.isFinite(Date.parse(through))||dayOf(new Date(through))!==through||
     through>today||through<'2026-01-01')return errorResponse(400,'Choose 1–365 days and a valid Pacific end date.');
  const from=dayOf(new Date(Date.parse(through)-(days-1)*dayMs));
  const result=await db.batch([db.prepare(searchDailySchema),db.prepare(referralSchema),db.prepare(recordingSchema),
    db.prepare('SELECT min(day) began FROM search_referral_days'),
    db.prepare('SELECT day,source,total,opens,actions FROM search_referral_days WHERE day BETWEEN ? AND ?').bind(from,through),
    db.prepare(`SELECT day,site,SUM(total) n FROM source_days
      WHERE day BETWEEN ? AND ? AND total>=3 AND site IN ('google.ca','google.com','duckduckgo.com','bing.com')
      GROUP BY day,site ORDER BY day`).bind(from,through),
    db.prepare(`SELECT day FROM recording_health WHERE stage='Referrers' AND failures>0
      AND day BETWEEN ? AND date(?, '+1 day')`).bind(from,through)
  ]);
  const began=result[3].results[0]?.began??null;
  const failures=new Set(result[6].results.map(r=>r.day));
  // Reserve can omit non-opens from raw search totals. Do not present a
  // Pacific day overlapping an affected UTC date as a full comparison.
  const reserves=await db.prepare(`SELECT day FROM d1_budget_days WHERE reserveAt IS NOT NULL
    AND day BETWEEN ? AND date(?, '+1 day')`).bind(from,through).all().catch(e=>{
      if(/no such table: (?:main\.)?d1_budget_days/i.test(String(e)))return {results:[]};
      throw e;
    });
  for(const row of reserves.results)failures.add(row.day);
  const rows=Array.from({length:days},(_,i)=>{
    const day=dayOf(new Date(Date.parse(from)+i*dayMs)),covered=began&&day>=began;
    // UTC write diagnostics overlap two Pacific dates. Mark both conservatively.
    const next=dayOf(new Date(Date.parse(day)+dayMs));
    const partial=!covered||day===began||day===today||failures.has(day)||failures.has(next)
      ||day>=searchDay(new Date(now.getTime()-30*minuteMs));
    return {day,current:day===today,partial,...Object.fromEntries(
      Array.from(searchSources.keys(),k=>[k,covered?{total:0,opens:0,actions:0}:null]))};
  });
  for(const {day,source,total,opens,actions} of result[4].results){
    if(!searchSources.has(source))continue;
    rows[(Date.parse(day)-Date.parse(from))/dayMs][source]={total,opens,actions};
  }
  // Domain totals are UTC and can include non-search services. They can't
  // be moved to a Pacific day or used to invent missing past conversions.
  const legacy=new Map();
  for(const {day,site,n} of result[5].results){
    const key=site==='bing.com'?'bing':site==='duckduckgo.com'?'duckduckgo':'google';
    if(!legacy.has(day))legacy.set(day,{day,google:null,duckduckgo:null,bing:null});
    const row=legacy.get(day);
    row[key]=(row[key]??0)+n;
  }
  return {body:{from,through,days,began,rows,legacy:Array.from(legacy.values())}};
}
