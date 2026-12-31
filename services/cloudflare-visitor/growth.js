// Daily, private site-wide estimates. Never add tool estimates or daily
// estimates. A tool-specific offset obscures overlap in the sparse minute
// counters. Only this UTC date's aggregate positions are aligned in memory.
const growthSchema=`CREATE TABLE IF NOT EXISTS growth_history(
  day TEXT PRIMARY KEY, summary TEXT NOT NULL) WITHOUT ROWID`;
const growthToolSchema=`CREATE TABLE IF NOT EXISTS growth_tool_history(
  day TEXT PRIMARY KEY, summary TEXT NOT NULL) WITHOUT ROWID`;
const growthPurpose=secret=>'daily-action-growth-v1|'+secret;
async function growthMark(secret,addr,minute,tool) {
  const day=Math.floor(minute/minutesPerDay),key=await cohortKey(growthPurpose(secret));
  const [bin,offset]=await Promise.all([cohortBin(key,'action|'+day+'|'+addr),offsetFor(key,day,tool)]);
  const bit=(bin+offset)&65535,word='b'+(bit>>>5);
  return {word,path:'$.growth.'+word,mask:2**(bit%32)};
}

async function growthReach(db,start,end,secret,skips,keptActions) {
  if(!secret||keptActions==null)return null;
  if(!keptActions)return 0;
  const {results}=await db.prepare(`SELECT minute,tool,measured,json_extract(a,'$.growth') marks
    FROM action_reach_minutes WHERE minute>=? AND minute<? AND measured>0`).bind(start,end).all();
  const maps=new Map();
  let measured=0;
  for(const {minute,tool,measured:n,marks} of results){
    if(reachExcluded.has(tool)||skips.get(tool)?.skip.has(minute))continue;
    const bits=marks&&JSON.parse(marks);
    if(bits?.n!==n)return null;
    if(!maps.has(tool))maps.set(tool,{spots:new Set(),measured:0,covered:0});
    const row=maps.get(tool);
    row.measured+=n;row.covered+=n;measured+=n;
    for(const [word,mask] of Object.entries(bits)){
      if(!word.startsWith('b'))continue;
      const base=Number(word.slice(1))*32;
      for(let i=0;i<32;i++)if(Number(mask)&(1<<i))row.spots.add(base+i);
    }
  }
  if(measured!==keptActions)return null;
  const tools=Array.from(maps,([tool,row])=>({tool,views:row.measured}));
  const summary=await breadthSummary(maps,tools,Math.floor(start/minutesPerDay),growthPurpose(secret));
  if(!summary?.total||summary.measured!==keptActions)return null;
  return Math.min(measured,Math.round(-65536*Math.log1p(-summary.total/65536)));
}

// Review the same UTC minutes as the ranking job, including boundary context
// from either side of midnight. Ignore the context in the day's actual totals.
async function growthDay(db,day,minute,secret,began,sealed,intervals=null,withSite=false){
  const start=dateMinute(day),end=Math.min(start+minutesPerDay,minute+1);
  const current=day===minuteDate(minute);
  const [views,actions]=await db.batch([
    db.prepare(`SELECT tool,sum(total) views FROM traffic_open_days
      WHERE day=? ${withSite?'':"AND total>0 AND tool!='site'"} GROUP BY tool`).bind(day),
    ...(began.action==null?[]:[db.prepare('SELECT tool,opens,measured FROM action_days WHERE day=?').bind(day)])
  ]);
  const tools=views.results.filter(r=>r.views>0&&!reachExcluded.has(r.tool));
  const activity=actions?.results.filter(r=>!reachExcluded.has(r.tool))??[];
  const opens=tools.reduce((n,r)=>n+r.views,0);
  let reviewed=toolMap(sealed?.full),skips=null,counterInput=null;
  // Historical totals take precedence, even on dates where a new rule
  // could classify the same burst differently. No synthetic daily points
  // from overlapping 48-hour or seven-day ranking summaries.
  if(!sealed||secret&&['revised','distributed'].includes(sealed.rule)&&start>=minute-retentionMinutes){
    const interval=await reviewInterval(db,start-4,Math.min(minute+1,end+2),withSite);
    if(withSite)counterInput={interval,covered:views.results.length>0,eligible:views.results.reduce((sum,r)=>sum+r.views,0),
      site:views.results.find(r=>r.tool==='site')?.views??0};
    if(intervals)intervals.set(day,interval);
    skips=interval.review;
    if(!sealed){
      reviewed=new Map();
      for(const {minute:at,views,tool} of interval.rows){
        if(at<start||at>=end||!skips.has(tool))continue;
        if(!reviewed.has(tool))reviewed.set(tool,{kept:0,held:0,distributed:0,removed:0,a:{}});
        if(skips.get(tool).distributed.has(at))reviewed.get(tool).distributed+=views;
        reviewed.get(tool)[skips.get(tool).skip.has(at)?'held':'kept']+=views;
      }
      const {results}=activity.length?await db.prepare(`SELECT tool,minute,measured FROM action_reach_minutes
        WHERE minute>=? AND minute<? AND measured>0`).bind(start,end).all():{results:[]};
      for(const row of results){
        if(!reviewed.has(row.tool))reviewed.set(row.tool,{kept:0,held:0,removed:0,a:{}});
        const r=reviewed.get(row.tool);
        if(skips.get(row.tool)?.skip.has(row.minute))r.removed+=row.measured;
        else r.a.n=(r.a.n||0)+row.measured;
      }
    }
  }
  const complete=tools.every(({tool,views})=>{
    const r=reviewed.get(tool);
    return r&&r.held+r.kept===views;
  });
  const held=complete?tools.reduce((n,r)=>n+reviewed.get(r.tool).held,0):null;
  const partial=!complete||began.open==null||began.open>start||(!current&&!sealed);
  const measured=began.action!=null&&began.action<end&&activity.length>0;
  const actionOpens=measured?activity.reduce((n,r)=>n+r.opens,0):null;
  const actionSignals=measured?activity.reduce((n,r)=>n+r.measured,0):null;
  let keptActions=null,actionTools=null,actionIps=null;
  if(measured&&complete&&activity.every(({tool,measured})=>{
    const r=reviewed.get(tool);
    return ((r?.a.n||0)+(r?.removed||0))===measured;
  })){
    const counts=activity.map(({tool})=>reviewed.get(tool)?.a.n||0);
    keptActions=counts.reduce((n,v)=>n+v,0);
    actionTools=counts.filter(n=>n>0).length;
    if(skips)actionIps=await growthReach(db,start,end,secret,skips,keptActions);
  }
  const rule=sealed?(sealed.rule||'original'):'distributed';
  const summary={day,current,rule,
    ...(rule==='distributed'?{distributed:complete?tools.reduce((n,r)=>n+(reviewed.get(r.tool).distributed||0),0):null}:{}),
    partial,opens,held,kept:complete?opens-held:null,actionOpens,actionSignals,
    actionPartial:partial||!measured||began.action>start||actionOpens!==opens||keptActions==null,
    keptActions,actionTools,actionIps};
  // A missing day is a gap. A sealed day with zero opens can still have a
  // first action on a page opened immediately before midnight.
  const file=skips&&!partial&&rule==='distributed'?distributedCase(skips,day):null;
  if(!sealed||partial||current)return {summary,file,breakdown:null,counterInput};
  const counts=toolMap(tools),coverage=toolMap(activity);
  const actionComplete=keptActions!=null&&began.action<=start;
  const counters=[];
  for(const tool of new Set([...counts.keys(),...coverage.keys()])){
    const opens=counts.get(tool)?.views??0,record=reviewed.get(tool);
    const counter=coverage.get(tool),actionOpens=counter?.opens??0;
    if(!opens&&!actionOpens&&!counter?.measured)continue;
    counters.push({tool,opens,...(rule==='distributed'?{distributed:record?.distributed??0}:{}),held:record?.held??0,kept:record?.kept??0,actionOpens,
      keptActions:actionComplete&&(actionOpens||counter?.measured)?record?.a.n??0:null});
  }
  // Never carry review maps, addresses, minute series or tool IP estimates
  // into this table. Parent/section grouping belongs to the reading client.
  return {summary,file,breakdown:{day,rule:summary.rule,actionComplete,tools:counters}};
}

async function growthHistory(db,minute,secret,from,through,mode,intervals=null){
  const archive=mode==='archive',byTool=mode==='tools';
  const missing=archive?'g.day IS NULL OR t.day IS NULL':byTool?'t.day IS NULL':'g.day IS NULL';
  const [starts,pending,saved]= (await db.batch([
    db.prepare(distributedSchema),db.prepare(growthSchema),db.prepare(growthToolSchema),db.prepare(reviewDaySchema),
    db.prepare('CREATE TABLE IF NOT EXISTS open_start(id INTEGER PRIMARY KEY,first_minute INTEGER NOT NULL)'),
    db.prepare('CREATE TABLE IF NOT EXISTS action_reach_start(id INTEGER PRIMARY KEY,first_minute INTEGER NOT NULL)'),
    db.prepare(`SELECT (SELECT min(first_minute) FROM open_start) AS open,
      (SELECT min(first_minute) FROM action_reach_start) AS action`),
    db.prepare(`SELECT r.day,r.counts,g.summary AS existing,t.day AS archived FROM review_days r
      LEFT JOIN growth_history g ON r.day=g.day LEFT JOIN growth_tool_history t ON r.day=t.day
      WHERE r.day BETWEEN ? AND ? AND (${missing}) ORDER BY r.day`).bind(from,through),
    ...(archive?[]:[db.prepare(`SELECT g.summary,d.overlay,d.evidence FROM ${byTool?'growth_tool_history':'growth_history'} g
      LEFT JOIN distributed_reviews d ON g.day=d.day AND d.overlay=1 AND d.sealed=1
      WHERE g.day BETWEEN ? AND ? ORDER BY g.day`).bind(from,through)])
  ])).slice(6);
  const began=starts.results[0];
  const rows=archive?[]:saved.results.map(r=>r.overlay?
    overlayDistributed(JSON.parse(r.summary),JSON.parse(r.evidence),byTool):JSON.parse(r.summary));
  if(began.open==null)return rows;
  const writes=[];
  for(const {day,counts,existing,archived} of pending.results){
    if(day<minuteDate(began.open)||day>=minuteDate(minute))continue;
    const original=existing?JSON.parse(existing):null;
    if(original?.partial)continue;
    const {summary,file,breakdown}=await growthDay(db,day,minute,existing?null:secret,began,JSON.parse(counts));
    if(archive&&!existing&&!summary.partial&&summary.rule==='distributed'&&
       (file?.opens??0)===summary.distributed)
      writes.push(saveDistributed(db,minute,summary,file,true));
    if(archive&&!existing)
      writes.push(db.prepare('INSERT OR IGNORE INTO growth_history VALUES(?,?)').bind(day,JSON.stringify(summary)));
    if(!archive&&!byTool)rows.push(summary);
    if(!breakdown||archived)continue;
    // Backfill only from still-available sealed days that reconcile with
    // the original headline. Never replace either saved record at read time.
    if(original&&['rule','opens','held','kept','actionOpens','actionSignals','keptActions']
      .some(key=>original[key]!==summary[key]))continue;
    if(archive)writes.push(db.prepare('INSERT OR IGNORE INTO growth_tool_history VALUES(?,?)')
      .bind(day,JSON.stringify(breakdown)));
    else if(byTool)rows.push(breakdown);
  }
  if(archive){
    if(writes.length)await db.batch(writes);
    return;
  }
  // Never persist a running day or a provisional estimate before the
  // quarter-hour job has sealed yesterday. Older missing reviews stay gaps.
  if(!byTool)for(const day of [minuteDate(minute-minutesPerDay),minuteDate(minute)]){
    if(day>=from&&day<=through&&day>=minuteDate(began.open)&&!rows.some(r=>r.day===day))
      rows.push((await growthDay(db,day,minute,secret,began,null,intervals)).summary);
  }
  return rows.sort((a,b)=>a.day.localeCompare(b.day));
}
async function saveGrowth(db,minute,secret){
  return growthHistory(db,minute,secret,minuteDate(minute-6*minutesPerDay),minuteDate(minute),'archive');
}
async function growthReport(db,url,now,secret,byTool=false,intervals=null){
  const last=byTool?dayOf(new Date(now.getTime()-dayMs)):dayOf(now);
  const p=url.searchParams,through=p.get('through')??last,length=p.get('days')??'30';
  const limit=byTool?730:365;
  if([...p].length!==Number(p.has('through'))+Number(p.has('days'))||
    !/^[1-9]\d{0,2}$/.test(length)||Number(length)>limit||
    !/^\d{4}-\d{2}-\d{2}$/.test(through)||!Number.isFinite(Date.parse(through))||
    dayOf(new Date(through))!==through||through>last||through<'2026-01-01')
    return errorResponse(400,`Choose 1 to ${limit} days and a UTC end date through ${last}.`);
  const days=Number(length),from=dayOf(new Date(Date.parse(through)-(days-1)*dayMs));
  const rows=await growthHistory(db,Math.floor(now.getTime()/minuteMs),secret,from,through,byTool?'tools':'site',intervals);
  return {body:{from,through,days,rows}};
}
async function growthToolsReport(db,url,now){
  return growthReport(db,url,now,null,true);
}
