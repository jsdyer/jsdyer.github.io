// Private HTTP comparison. Return a half-open interval of UTC minutes that
// can also be counted exactly from the browser aggregates. No HTTP fetch,
// table creation or write on an Admin read. Unknown coverage is never zero.
async function edgePeriod(db,startMinute,endMinute) {
  const launchDay=Date.parse('2026-12-25')/60000;
  const launched=launchDay+7*60+10; // Proxy began at 07:09:07, inside a minute.
  const day=1440;
  if(!Number.isSafeInteger(startMinute)||!Number.isSafeInteger(endMinute)||
     startMinute>=endMinute||endMinute-startMinute>365*day)return null;
  // Once the browser minutes for launch day have expired, only complete
  // calendar days can be compared with its longer-lived daily records.
  const lower=Math.max(startMinute,endMinute-launched>2*day?launchDay+day:launched);
  if(lower>=endMinute)return null;
  const date=m=>new Date(m*60000).toISOString().slice(0,10);
  const first=date(lower),last=date(endMinute-1);
  try {
    // Keep only the scalar summary of each intervening full day. D1 can
    // return a full year without transferring its individual time points.
    const {results}=await db.prepare(`SELECT day,until_ms,limited,
      CASE WHEN day IN (?1,?2) OR until_ms%86400000<>0 THEN summary
        ELSE json_remove(summary,'$.cuts') END AS info
      FROM edge_days WHERE day BETWEEN ?1 AND ?2 ORDER BY day`).bind(first,last).all();
    const firstDay=Math.floor(lower/day)*day;
    let start=null,end=null,requests=0,sampled=false,limited=false;
    const valid=n=>Number.isSafeInteger(n)&&n>=0;
    for(const [i,row] of results.entries()) {
      const expected=firstDay+i*day;
      // A stale summary, missing day or incomplete interior day invalidates
      // the comparison. A lagging tail can end at its latest known boundary.
      const s=JSON.parse(row.info);
      if(!s||!valid(s.requests)||typeof s.sampled!=='boolean'||s.until!==row.until_ms||
         row.day!==date(expected)||![0,1].includes(row.limited)||
         (end!==null&&end!==expected))return null;
      const until=s.until/60000-expected;
      if(!(until>0&&until<=day)||(until<day&&i<results.length-1))return null;
      const full=row.day!==first&&row.day!==last&&until===day;
      const points=full?[[day,s.requests]]:s.cuts;
      if(!Array.isArray(points))return null;
      const takeFrom=Math.max(lower-expected,0);
      let left=takeFrom===0?[0,0]:null,right=null,prior=0,sum=0;
      for(const [offset,count] of points) {
        if(!valid(offset)||offset<=prior||offset>until||!valid(count)||count<sum||count>s.requests)return null;
        prior=offset;sum=count;
        if(offset>=takeFrom&&!left)left=[offset,count];
        if(expected+offset<=endMinute)right=[offset,count];
      }
      if(Number.isInteger(until)&&(prior!==until||sum!==s.requests))return null;
      if(!left||!right||right[0]<=left[0])continue;
      start??=expected+left[0];
      end=expected+right[0];
      requests+=right[1]-left[1];
      sampled ||= s.sampled;
      limited ||= Boolean(row.limited);
    }
    return start!==null&&end>start&&valid(requests)?{start,end,requests,sampled,limited}:null;
  } catch {
    // A missing column during rollout or malformed metadata must leave the
    // independent browser reports usable.
    return null;
  }
}
