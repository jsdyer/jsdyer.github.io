// Hourly on D1, every 15 minutes on the VPS. Never review on a page load. Retain
// only daily counts and the latest lifetime snapshot, not page selections,
// browser labels, minute series, addresses or network identifiers.
const counterDaysSchema=`CREATE TABLE IF NOT EXISTS counter_days(
  day TEXT PRIMARY KEY,checked INTEGER NOT NULL,sealed INTEGER NOT NULL,
  eligible INTEGER NOT NULL, toolShort INTEGER NOT NULL, toolDistributed INTEGER NOT NULL,
  siteShort INTEGER NOT NULL,siteDistributed INTEGER NOT NULL) WITHOUT ROWID`;
const counterSnapshotSchema=`CREATE TABLE IF NOT EXISTS counter_snapshot(
  id INTEGER PRIMARY KEY CHECK(id=1), checked INTEGER NOT NULL, first TEXT NOT NULL,last TEXT NOT NULL,
  eligible INTEGER NOT NULL,toolShort INTEGER NOT NULL,toolDistributed INTEGER NOT NULL,
  siteShort INTEGER NOT NULL,siteDistributed INTEGER NOT NULL,kept INTEGER NOT NULL)`;
const counterRollup=`INSERT INTO counter_snapshot
  SELECT 1,?,min(day),max(day),sum(eligible),sum(toolShort),sum(toolDistributed),
    sum(siteShort),sum(siteDistributed),sum(eligible-toolShort-toolDistributed-siteShort-siteDistributed)
  FROM counter_days HAVING count(*)>0
  ON CONFLICT(id) DO UPDATE SET checked=excluded.checked,first=excluded.first,last=excluded.last,
    eligible=excluded.eligible,toolShort=excluded.toolShort,toolDistributed=excluded.toolDistributed,
    siteShort=excluded.siteShort,siteDistributed=excluded.siteDistributed,kept=excluded.kept
  WHERE excluded.checked>=counter_snapshot.checked`;
async function privateCounterReview(db){
  const row=await db.prepare(`SELECT eligible,toolShort,toolDistributed,siteShort,siteDistributed,kept,checked
    FROM counter_snapshot WHERE id=1`).first();
  return row?{...row,checked:new Date(row.checked*minuteMs).toISOString()}:null;
}

// The public archive stores only complete UTC dates closed for another
// 24 hours. No tool names, timestamps, server load or private SQL counters.
// Use the immutable review as recorded. Older dates may lack later rules.
async function openReviewFeed(db){
  const cutoff=dayOf(new Date(Date.now()-2*dayMs));
  const {results}=await db.prepare(`SELECT day,eligible,toolShort,toolDistributed,siteShort,siteDistributed
    FROM counter_days WHERE sealed=1 AND day<=? ORDER BY day DESC LIMIT 366`).bind(cutoff).all();
  const days=[];
  const allowed=n=>n===0||n>=10;
  for(const {day,eligible,toolShort,toolDistributed,siteShort,siteDistributed} of results){
    const parts=[toolShort,toolDistributed,siteShort,siteDistributed];
    const short=toolShort+siteShort,distributed=toolDistributed+siteDistributed;
    const excluded=short+distributed,kept=eligible-excluded;
    if(!validEdgeDay(day)||day>cutoff||![eligible,...parts,short,distributed,excluded,kept]
        .every(n=>Number.isSafeInteger(n)&&n>=0))throw Error('Invalid counter review');
    // A released distributed tool case can expose its own total. Publishing
    // only a combined exclusion must not reveal a small remainder either.
    if(eligible<10||![excluded,kept,excluded-toolDistributed].every(allowed))continue;
    const split=parts.every(allowed);
    days.push({day,eligible,short:split?short:null,distributed:split?distributed:null,kept});
  }
  return {body:{version:1,days:days.reverse()},headers:{'Cache-Control':'public, max-age=1800'}};
}

// D1 knows the approved page key separately from the browser and network
// totals. Attribute a browser only for a reconciled, homogeneous minute.
// Only single-page minutes can supply evidence of network diversity.
function siteCounterReview(interval,day,expected){
  const {site,pages,review}=interval;
  const groups=new Map(),details=new Map(site.map(r=>[r.minute,r]));
  let total=0;
  for(const row of pages){
    if(minuteDate(row.minute)===day)total+=row.views;
    if(!groups.has(row.minute))groups.set(row.minute,[]);
    groups.get(row.minute).push(row);
  }
  if(total!==expected)return null;
  const counts=new Map(),rows=[];
  for(const [minute,list] of groups){
    const detail=details.get(minute);
    if(!detail?.browser||['Unknown','Other'].includes(detail.browser)||
       detail.views!==list.reduce((s,r)=>s+r.views,0))continue;
    const ids=JSON.parse(detail.networks);
    if(!ids.length||ids.some(id=>!Number.isSafeInteger(id)||id<=0))continue;
    for(const {page,views} of list){
      if(!/^[a-f0-9]{16}$/.test(page))continue;
      counts.set(page,(counts.get(page)||0)+views);
      rows.push({...detail,tool:page,views,networks:list.length===1?detail.networks:'[]'});
    }
  }
  // Site pages have no first-press counters. Reuse the uniform short-window
  // threshold per approved page. Never let pooled site visits flag a tool.
  const byPage=reviewWindows({rows,began:true},[],Array.from(counts,([tool,views])=>({tool,views})));
  // A crawl across site pages alone can also meet the full distributed
  // rule. Keep it independent of tool rankings and of Robot Watch cases.
  distributedWindows(byPage,[],[]);
  const nearWave=new Set();
  for(const r of review.values())for(const at of r.distributed){
    if(minuteDate(at)!==day)continue;
    const family=r.times.get(at).browser;
    for(let m=at-8;m<=at+8;m++)nearWave.add(family+'|'+m);
  }
  let siteShort=0,siteDistributed=0;
  for(const r of byPage.values()){
    const candidates=new Map();
    for(const [minute,row] of r.times){
      if(minuteDate(minute)!==day)continue;
      if(r.distributed.has(minute)){siteDistributed+=row.n;continue;}
      if(r.skip.has(minute)){siteShort+=row.n;continue;}
      if(!nearWave.has(row.browser+'|'+minute))continue;
      if(!candidates.has(row.browser))candidates.set(row.browser,[]);
      candidates.get(row.browser).push([minute,row]);
    }
    for(const list of candidates.values()){
      list.sort((a,b)=>a[0]-b[0]);
      let from=0;
      for(let i=1;i<=list.length;i++)if(i===list.length||list[i][0]-list[i-1][0]>8){
        const networks=new Set();
        let active=0,opens=0,all=0;
        for(let j=from;j<i;j++){
          const row=list[j][1];
          all+=row.n;
          if(!row.networks.size)continue;
          for(const id of row.networks)networks.add(id);
          active++;opens+=row.n;
        }
        if(opens>=10&&active>=8&&networks.size>=8)siteDistributed+=all;
        from=i;
      }
    }
  }
  return {siteShort,siteDistributed};
}

function counterDayWrite(db,day,minute,sealed,totals,report,siteCounts){
  const {eligible,site,tools}=totals;
  const held=report?.held??0,distributed=report?.distributed??0;
  const {siteShort,siteDistributed}=siteCounts;
  if(![eligible,site,tools,held,distributed,siteShort,siteDistributed].every(n=>Number.isSafeInteger(n)&&n>=0)||
     site+tools>eligible||held>tools||distributed>held||siteShort+siteDistributed>site||
     (report&&(report.day!==day||report.opens!==tools||report.kept!==tools-held)))
    throw Error('Counter totals do not reconcile');
  return db.prepare(`INSERT INTO counter_days VALUES(?,?,?,?,?,?,?,?)
    ON CONFLICT(day) DO UPDATE SET checked=excluded.checked,sealed=excluded.sealed,
    eligible=excluded.eligible,toolShort=excluded.toolShort,toolDistributed=excluded.toolDistributed,
    siteShort=excluded.siteShort,siteDistributed=excluded.siteDistributed
    WHERE counter_days.sealed=0 AND (excluded.sealed=1 OR excluded.checked>counter_days.checked)`)
    .bind(day,minute,Number(sealed),eligible,held-distributed,distributed,siteShort,siteDistributed);
}

// Bootstrap from saved daily reviews, then read only new closed dates on
// rollover. Never infer exclusions from a spike, a partial review or a ratio.
async function publishCounter(db,minute,summary,input){
  const today=minuteDate(minute),yesterday=minuteDate(minute-minutesPerDay);
  if(!input||summary.partial||summary.day!==today)return;
  const siteCounts=siteCounterReview(input.interval,today,input.site);
  if(!siteCounts)return; // a late write crossed the two reads, retry next tick
  const last=await db.prepare('SELECT day FROM counter_days WHERE sealed=1 ORDER BY day DESC LIMIT 1').first();
  const writes=[];
  if(!last||last.day<yesterday){
    const {results}=await db.prepare(`WITH totals AS (
        SELECT day,sum(total) eligible,sum(CASE WHEN tool='site' THEN total ELSE 0 END) site,
          sum(CASE WHEN tool NOT IN ('site','noticeguide','pwncheck-kanon') THEN total ELSE 0 END) tools
        FROM traffic_open_days WHERE day>? AND day<? GROUP BY day)
      SELECT t.*,coalesce(d.report,g.summary) report FROM totals t
      LEFT JOIN growth_history g USING(day) LEFT JOIN distributed_reviews d ON d.day=t.day AND d.sealed=1
      ORDER BY t.day`).bind(last?.day??'',today).all();
    for(const row of results){
      const old=row.report?JSON.parse(row.report):null;
      // Prior releases or late arrivals can leave one date unreconciled.
      // Never use it to erase opens or stall later dates.
      const report=old&&!old.partial&&old.day===row.day&&old.opens===row.tools&&
        Number.isSafeInteger(old.held)&&old.held>=0&&old.held<=row.tools&&old.kept===row.tools-old.held&&
        Number.isSafeInteger(old.distributed??0)&&(old.distributed??0)>=0&&(old.distributed??0)<=old.held?old:null;
      let counts={siteShort:0,siteDistributed:0};
      if(row.day===yesterday&&row.site>0&&dateMinute(yesterday)-4>=minute-retentionMinutes){
        const start=dateMinute(yesterday);
        const interval=await reviewInterval(db,start-4,start+minutesPerDay+2,true);
        counts=siteCounterReview(interval,yesterday,row.site)??counts;
      }
      writes.push(counterDayWrite(db,row.day,minute,true,row,report,counts));
    }
  }
  // A quiet start to a UTC date must not extend the observation range past
  // the last screened pageview. A measured zero still has a coverage row.
  if(input.covered)writes.push(counterDayWrite(db,today,minute,false,
    {eligible:input.eligible,tools:summary.opens,site:input.site},summary,siteCounts));
  writes.push(db.prepare(counterRollup).bind(minute));
  await db.batch(writes);
}

// id=1 contains the immutable prefix before split and the last public totals.
// Bootstrap once, then start each scan at the previous split (indexed UTC day).
// Prefix and current totals advance in one statement, even after missed ticks.
const pageTotalsSchema=`CREATE TABLE IF NOT EXISTS public_page_totals(
  id INTEGER PRIMARY KEY CHECK(id=1), stamp INTEGER NOT NULL, split TEXT NOT NULL,
  past INTEGER NOT NULL, pastIncluded INTEGER NOT NULL,
  first TEXT NOT NULL,last TEXT NOT NULL,views INTEGER NOT NULL,
  fFirst TEXT,fLast TEXT,fViews INTEGER)`;
const pageTotalsRollup=`WITH
  prev AS (SELECT * FROM public_page_totals WHERE id=1),
  tail AS (
    SELECT day,total raw,CASE WHEN screened>0 THEN included END clear
    FROM counts WHERE day>=coalesce((SELECT split FROM prev),'') AND day<=?3 AND type='pageview'
    UNION ALL
    SELECT day,NULL,total FROM screened_days
    WHERE day>=coalesce((SELECT split FROM prev),'') AND day<=?3
  ),
  totals AS (
    SELECT min(CASE WHEN raw IS NOT NULL THEN day END) rf,
      max(CASE WHEN raw IS NOT NULL THEN day END) rl,
      min(CASE WHEN clear IS NOT NULL THEN day END) ff,
      max(CASE WHEN clear IS NOT NULL THEN day END) fl,
      coalesce((SELECT past FROM prev),0) + coalesce(sum(raw),0) nr,
      coalesce((SELECT pastIncluded FROM prev),0) + coalesce(sum(clear),0) nf,
      coalesce((SELECT past FROM prev),0) + coalesce(sum(CASE WHEN day<?2 THEN raw END),0) pr,
      coalesce((SELECT pastIncluded FROM prev),0) + coalesce(sum(CASE WHEN day<?2 THEN clear END),0) pf
    FROM tail
  )
  INSERT INTO public_page_totals
  SELECT 1,?1,?2,pr,pf,coalesce(p.first,rf),coalesce(rl,p.last),nr,
    coalesce(p.fFirst,ff),coalesce(fl,p.fLast),CASE WHEN coalesce(p.fFirst,ff) IS NOT NULL THEN nf END
  FROM totals LEFT JOIN prev p ON 1
  WHERE coalesce(p.first,rf) IS NOT NULL AND nr>=nf AND nf>=0
    AND (p.id IS NULL OR (p.stamp<?1 AND p.split<=?2 AND nr>=p.views AND nf>=coalesce(p.fViews,0)))
  ON CONFLICT(id) DO UPDATE SET stamp=excluded.stamp,split=excluded.split,
    past=excluded.past,pastIncluded=excluded.pastIncluded,first=excluded.first,last=excluded.last,
    views=excluded.views,fFirst=excluded.fFirst,fLast=excluded.fLast,fViews=excluded.fViews`;
function pageTotalsParams(now){
  const day=d=>d.toISOString().slice(0,10);
  // Keep yesterday mutable for five minutes to allow late writes.
  return [Math.floor(now.getTime()/60000),day(new Date(now.getTime()-300000)),day(now)];
}
async function refreshPageTotals(db,now){
  await db.prepare(pageTotalsSchema).run();
  await db.prepare(pageTotalsRollup).bind(...pageTotalsParams(now)).run();
}
