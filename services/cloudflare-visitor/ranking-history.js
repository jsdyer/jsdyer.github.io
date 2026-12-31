// Re-use existing tool-local week marks. Only these short-lived copies are
// minute-specific. The date summaries below contain no browser or timeline.
const reviewMarkSchema=`CREATE TABLE IF NOT EXISTS review_marks(
  minute INTEGER NOT NULL,tool TEXT NOT NULL,
  v TEXT NOT NULL DEFAULT '{}',a TEXT NOT NULL DEFAULT '{}',
  PRIMARY KEY(minute,tool)) WITHOUT ROWID`;
function reviewMark(db,minute,tool,column,marks){
  const values={...marks,n:1},args=[];
  const terms=Object.entries(values).map(([key,value])=>{
    const path='$.'+key;
    args.push(path,path,value);
    return '?,coalesce(json_extract('+column+',?),0) '+(key==='n'?'+':'|')+' ?';
  });
  return db.prepare(`INSERT INTO review_marks(minute,tool,${column}) VALUES(?,?,?)
    ON CONFLICT(minute,tool) DO UPDATE SET ${column}=json_set(${column},${terms.join(',')})`)
    .bind(minute,tool,JSON.stringify(values),...args);
}
const reviewDaySchema=`CREATE TABLE IF NOT EXISTS review_days(
  day TEXT PRIMARY KEY,counts TEXT NOT NULL) WITHOUT ROWID`;
const rankingSchema=`CREATE TABLE IF NOT EXISTS ranking_history(
  period TEXT NOT NULL,day TEXT NOT NULL,summary TEXT NOT NULL,
  PRIMARY KEY(period,day)) WITHOUT ROWID`;
const minuteDate=m=>dayOf(new Date(m*minuteMs));
const dateMinute=d=>Date.parse(d)/minuteMs;
const toolMap=rows=>new Map((rows||[]).map(row=>[row.tool,row]));
function reviewResults(review,reach){
  return Array.from(review,([tool,r])=>({
    tool,held:r.held,kept:r.kept,
    estimate:r.kept===0?0:reach&&r.covered===r.kept?reachEstimate(r.words,r.covered):null,
    actionEstimate:r.actionEstimate??null
  }));
}
function reviewMaintenance(db,minute){
  return [db.prepare(reviewMarkSchema),db.prepare(reviewDaySchema),db.prepare(rankingSchema),
    db.prepare('DELETE FROM review_marks WHERE minute<?').bind(minute-retentionMinutes),
    db.prepare("DELETE FROM review_days WHERE day<date(?*60,'unixepoch','-6 days')").bind(minute)];
}
// One definition for rolling reports, saved snapshots and seven-date reports.
// Combine browser families within a minute before applying the existing rule.
async function reviewInterval(db,start,end,withSite=false){
  const [detail,press,pages]=await db.batch([
    db.prepare(`SELECT minute,tool,SUM(views) views,json_group_array(DISTINCT asn) networks,CASE WHEN min(browser)=max(browser)
      THEN min(browser) END browser,'clear' reason,'navigate' nav FROM detail_minutes
      WHERE minute>=? AND minute<? AND reason='clear' AND nav IN ('navigate','history')
      ${withSite?'':"AND tool!='site'"} GROUP BY minute,tool`).bind(start,end),
    db.prepare(`SELECT tool,json_group_object(minute,views) timeline,SUM(views) views
      FROM use_minutes WHERE minute>=? AND minute<? GROUP BY tool`).bind(start,end),
    ...(withSite?[db.prepare(`SELECT minute,experiment page,SUM(total) views FROM traffic_open_minutes
      WHERE minute>=? AND minute<? AND tool='site' AND total>0 GROUP BY minute,experiment`).bind(start,end)]:[])]);
  const rows=withSite?detail.results.filter(r=>r.tool!=='site'):detail.results;
  const counts=new Map();
  for(const r of rows)counts.set(r.tool,(counts.get(r.tool)||0)+r.views);
  const review=reviewWindows({rows,began:true},press.results,
    Array.from(counts,([tool,views])=>({tool,views})));
  await reviewDistributed(db,review,press.results,start,end);
  return {review,rows,press:press.results,...(withSite?{
    site:detail.results.filter(r=>r.tool==='site'),pages:pages.results}: {})};
}
function combineWeek(target,source){
  for(const [key,n] of Object.entries(source))
    target[key]=key==='n'?(target[key]||0)+n:((target[key]||0)|Number(n))>>>0;
}
function weekEstimate(bits,minute){
  const words=new Uint32Array(reachSize/32),prefix='d'+(Math.floor(minute/minutesPerDay)%7)+'w';
  for(const [key,n] of Object.entries(bits))if(key.startsWith(prefix))words[Number(key.slice(3))]|=Number(n);
  return reachEstimate(words,bits.n);
}
// Include up to two minutes either side when closing a UTC day so a burst
// at midnight does not get split. Only the requested minutes contribute.
async function reduceReview(db,start,end,from=start,through=end){
  const {review,rows}=await reviewInterval(db,from,through);
  const totals=new Map(),series=new Map();
  for(const {tool,minute,views} of rows){
    if(!series.has(tool))series.set(tool,new Map());
    series.get(tool).set(minute,views);
  }
  function entry(tool){
    if(!totals.has(tool))totals.set(tool,{tool,held:0,distributed:0,kept:0,v:{},a:{},removed:0,active:0,peak:0,five:0});
    return totals.get(tool);
  }
  for(const {minute,tool,views} of rows){
    if(minute<start||minute>=end||!review.has(tool))continue;
    const r=entry(tool);
    r.active++;
    r.peak=Math.max(r.peak,views);
    let five=0;
    for(let j=0;j<5;j++)five+=series.get(tool).get(minute-j)||0;
    r.five=Math.max(r.five,five);
    if(review.get(tool).distributed.has(minute))r.distributed+=views;
    if(review.get(tool).skip.has(minute))r.held+=views;
    else r.kept+=views;
  }
  const marks=await db.prepare('SELECT minute,tool,v,a FROM review_marks WHERE minute>=? AND minute<?').bind(start,end).all();
  for(const {minute,tool,v,a} of marks.results){
    const r=entry(tool);
    if(review.get(tool)?.skip.has(minute))r.removed+=JSON.parse(a).n||0;
    else {combineWeek(r.v,JSON.parse(v));combineWeek(r.a,JSON.parse(a));}
  }
  return Array.from(totals.values());
}
async function weeklyReview(db,first,end,tools,extra){
  const minute=end-1,start=dateMinute(first),today=Math.floor(minute/minutesPerDay)*minutesPerDay;
  const data=await db.batch([...reviewMaintenance(db,minute),
    db.prepare('SELECT day,counts FROM review_days WHERE day>=? AND day<? ORDER BY day').bind(first,minuteDate(minute))]);
  const totals=new Map();
  function add(day){
    for(const row of day){
      if(!totals.has(row.tool))totals.set(row.tool,{held:0,kept:0,v:{},a:{},removed:0,active:0,peak:0,five:0});
      const r=totals.get(row.tool);
      r.active+=row.active;
    r.peak=Math.max(r.peak,row.peak);r.five=Math.max(r.five,row.five);
    r.held+=row.held;r.kept+=row.kept;r.removed+=row.removed;
      combineWeek(r.v,row.v);combineWeek(r.a,row.a);
    }
  }
  let live=Math.max(start,minute-retentionMinutes);
  for(const {day,counts} of data.at(-1).results){
    const at=dateMinute(day);
    if(live<at)add(await reduceReview(db,live,at,live,at+2));
    const sealed=JSON.parse(counts);
    add(day===first&&sealed.first?sealed.first:sealed.full);
    live=Math.max(live,dateMinute(day)+minutesPerDay);
  }
  add(await reduceReview(db,live,end,Math.max(start,live-4),end));
  // Today uses the minute counter for both its signal count and IP estimate.
  // Adapt it locally so the same completeness checks apply to burst marks.
  const daily=toolMap(extra.dailyActions??extra.actionReach),views=toolMap(extra.weekViews);
  const actions=toolMap(extra.weeklyActionReach??extra.actionReach?.map(({tool,measured,estimate})=>
    ({tool,covered:measured,estimate})));
  // A tool may have all its traffic within the surviving minute counters
  // even in a longer report. Use a single complete estimate in that case.
  // Never combine different generations, or add daily unique estimates.
  let fallback=new Map(),recentViews=new Map(),recentActions=new Map();
  if(start<today && (tools.some(r=>r.views && !reachExcluded.has(r.tool) && views.get(r.tool)?.measured!==r.views) ||
      [...daily.values()].some(r=>r.measured && actions.get(r.tool)?.covered!==r.measured))){
    const lower=Math.max(start,minute-retentionMinutes);
    const {review}=await reviewInterval(db,lower,end);
    const reach=await readReach(db,lower,end,minute,tools,null,null,'opens',0,review);
    const action=await readActionReach(db,lower,end,minute,review);
    recentViews=toolMap(reach);recentActions=toolMap(action.actionReach);
    fallback=toolMap(reviewResults(review,reach));
  }
  const result=[];
  extra.minuteSummary=[];
  for(const {tool,views:n} of tools){
    if(reachExcluded.has(tool))continue;
    const r=totals.get(tool),a=daily.get(tool),old=fallback.get(tool);
    const recent=recentViews.get(tool),useRecent=recent?.measured===n && views.get(tool)?.measured!==n;
    if(useRecent && Array.isArray(extra.weekViews))views.set(tool,recent);
    const ra=recentActions.get(tool),useAction=a?.measured && ra?.measured===a.measured &&
      actions.get(tool)?.covered!==a.measured;
    if(useAction && Array.isArray(extra.weeklyActionReach))actions.set(tool,{tool,estimate:ra.estimate,covered:a.measured});
    // Missing evidence is unknown. Never classify the uncovered balance as kept.
    if(!r||r.kept+r.held!==n)continue;
    const same=old&&old.kept===r.kept&&old.held===r.held;
    const estimate=!r.kept?0:r.v.n===r.kept?weekEstimate(r.v,minute):
      !r.held&&views.get(tool)?.measured===n?views.get(tool).estimate:
      same?old.estimate:null;
    const actionEstimate=!a?null:!a.measured?0:!r.held&&actions.get(tool)?.covered===a.measured?
      actions.get(tool).estimate:(r.a.n||0)+r.removed===a.measured?(r.a.n?weekEstimate(r.a,minute):0):
      same&&ra?.measured===a.measured?old.actionEstimate:null;
    extra.minuteSummary.push({tool,active:r.active,peak:r.peak,five:r.five});
    result.push({tool,held:r.held,kept:r.kept,estimate,actionEstimate});
  }
  if(Array.isArray(extra.weekViews))extra.weekViews=Array.from(views.values());
  if(Array.isArray(extra.weeklyActionReach))extra.weeklyActionReach=Array.from(actions.values());
  return result;
}

// Only immutable scalar measurements pass into long-term history. Save each
// reporting window together so true zeroes can be distinguished from missing
// dates without writing a row per quiet tool. The cutoff is exclusive.
async function rankingSnapshot(db,period,end,minute){
  const rolling=period==='48h',day=minuteDate(end-1);
  const start=rolling?end-retentionMinutes:dateMinute(day)-6*minutesPerDay;
  const first=minuteDate(start);
  const totals=await db.batch([
    db.prepare('SELECT min(first_minute) began FROM open_start'),
    db.prepare(rolling?`SELECT tool,sum(total) views,max(total) peak,count(*) active,
      json_group_object(minute,total) series FROM traffic_open_minutes
      WHERE minute>=? AND minute<? AND tool!='site' AND total>0 GROUP BY tool`:
      `SELECT tool,sum(total) views,max(total) peak FROM traffic_open_days
      WHERE day BETWEEN ? AND ? AND tool!='site' AND total>0 GROUP BY tool`)
      .bind(rolling?start:first,rolling?end:day),
    db.prepare(rolling?'SELECT tool,sum(views) views FROM use_minutes WHERE minute>=? AND minute<? GROUP BY tool':
      'SELECT tool,sum(views) views FROM use_days WHERE day BETWEEN ? AND ? GROUP BY tool')
      .bind(rolling?start:first,rolling?end:day)]);
  const tools=totals[1].results,counts=toolMap(tools),press=toolMap(totals[2].results);
  let views,actions,covered,bursts,began,pulses=new Map();
  if(rolling){
    const {review}=await reviewInterval(db,start,end);
    const reach=await readReach(db,start,end,end-1,tools,null,null,'opens',0,review);
    const recent=await readActionReach(db,start,end,end-1,review);
    views=toolMap(reach);actions=toolMap(recent.actionReach);began=recent.actionReachBegan;
    covered=actions;
    bursts=toolMap(reviewResults(review,reach));
  }else{
    const extra={weeklyActionReach:null,...await actionHistoryReport(db,first,day,end-1,true),...await readWeekViews(db,first,day,end-1,'opens')};
    bursts=toolMap(await weeklyReview(db,first,end,tools,extra));
    pulses=toolMap(extra["minuteSummary"]);
    views=toolMap(extra.weekViews);actions=toolMap(extra.dailyActions);
    covered=toolMap(extra.weeklyActionReach);began=extra.actionReachBegan;
  }
  const openStart=totals[0].results[0].began;
  const partial=Boolean(end%minutesPerDay || !openStart || start<openStart || !began || start<dateMinute(began) ||
    (rolling && minute-end>0));
  const summary={end:new Date(end*minuteMs).toISOString(),partial,
    toolViews:tools.reduce((n,r)=>n+r.views,0),tools:{}};
  for(const tool of known){
    if(reachExcluded.has(tool))continue;
    const row=counts.get(tool),a=actions.get(tool),ip=views.get(tool),c=covered.get(tool),r=bursts.get(tool);
    const inputs=press.get(tool)?.views??0,opens=row?.views??0;
    if(!opens&&!a&&!inputs){summary.tools[tool]=0;continue;}
    const measured=ip?.measured??0,actionCovered=rolling?a?.measured:c?.covered;
    const valid=r&&r.kept+r.held===opens;
    let peak=row?.peak??0,busiest=peak;
    if(rolling&&row){
      const times=JSON.parse(row.series);
      for(const m of Object.keys(times)){
        let n=0;
        for(let j=0;j<5;j++)n+=times[Number(m)+j]||0;
        busiest=Math.max(busiest,n);
      }
    }
    const pulse=pulses.get(tool);
    summary.tools[tool]={
      partial:partial||measured!==opens||Boolean(opens&&(!valid||!ip?.estimate||a?.opens!==opens))||
        Boolean(a&&a.measured!==actionCovered),
      opens,inputs,measured,estimate:ip?.estimate??null,actionOpens:a?.opens??null,
      actionSignals:a?.measured??null,actionCovered:actionCovered??null,actionIps:c?.estimate??null,
      held:valid?r.held:null,kept:valid?r.kept:null,keptIps:valid?r.estimate:null,
      keptActionIps:valid?r.actionEstimate:null,peak,outsidePeak:opens-busiest,
      activeMinutes:rolling?row?.active??0:pulse?.active??null,
      ...(!rolling&&pulse?{minutePeak:pulse.peak,fiveViews:pulse.five}:{})
    };
  }
  await db.prepare(`INSERT INTO ranking_history VALUES(?,?,?) ON CONFLICT(period,day)
    DO UPDATE SET summary=excluded.summary WHERE json_extract(excluded.summary,'$.end')>
      json_extract(ranking_history.summary,'$.end')`).bind(period,day,JSON.stringify(summary)).run();
}
async function saveRankings(db,minute){
  const offset=minute%minutesPerDay,midnight=minute-offset;
  const [status,closed]=(await db.batch([...reviewMaintenance(db,minute),
    db.prepare('SELECT count(*) n FROM ranking_history WHERE day=?').bind(minuteDate(minute-1)),
    db.prepare('SELECT day FROM review_days WHERE day=?').bind(minuteDate(midnight-1))])).slice(-2);
  // Wait until both sides of midnight are known before closing a day.
  if(offset>=3&&!closed.results.length){
    const start=midnight-minutesPerDay;
    // The first selected date must never borrow opens from the preceding date.
    const full=await reduceReview(db,start,midnight,start-4,midnight+2);
    const first=await reduceReview(db,start,midnight,start,midnight+2);
    await db.prepare('INSERT OR IGNORE INTO review_days VALUES(?,?)')
      .bind(minuteDate(midnight-1),JSON.stringify({rule:'distributed',full,first:JSON.stringify(full)===JSON.stringify(first)?null:first})).run();
  }
  // A provisional sample survives a missed midnight job. The closing run
  // replaces it, never vice versa. No admin session is required.
  if(status.results[0].n<2 || offset%360===0 || offset===minutesPerDay-15){
    await rankingSnapshot(db,'48h',minute,minute);
    await rankingSnapshot(db,'7d',minute+(offset?1:0),minute);
  }
}
async function rankingReport(db,url,now){
  const params=url.searchParams;
  const tool=params.get('tool'),window=params.get('window'),period=params.get('days');
  const through=params.get('through')??dayOf(now);
  if([...params].length!==(params.has('through')?4:3) || !known.has(tool)||reachExcluded.has(tool)||
      !/^\d{4}-\d{2}-\d{2}$/.test(through)||!Number.isFinite(Date.parse(through))||
      dayOf(new Date(through))!==through||through>dayOf(now)||through<'2026-01-01'||
      !['48h','7d'].includes(window)||!['30','90','365'].includes(period))
    return errorResponse(400,'Choose one public tool, window and history length.');
  const days=Number(period),from=dayOf(new Date(Date.parse(through)-(days-1)*dayMs));
  const data=await db.batch([db.prepare(rankingSchema),db.prepare(`SELECT day,json_extract(summary,'$.end') cutoff,
    json_extract(summary,'$.partial') incomplete,json_extract(summary,'$.toolViews') toolViews,
    json_extract(summary,?) item FROM ranking_history WHERE period=? AND day BETWEEN ? AND ? ORDER BY day DESC`)
    .bind('$.tools."'+tool+'"',window,from,through)]);
  const rows=[];
  for(const {day,cutoff,incomplete,toolViews,item} of data[1].results){
    if(item==null)continue;
    const row=item===0?{opens:0,inputs:0,measured:0,peak:0,outsidePeak:0,activeMinutes:0,
      partial:Boolean(incomplete)}:JSON.parse(item);
    rows.push({day,end:cutoff,toolViews,...row});
  }
  return {body:{tool,window,days,from,through,rows}};
}
