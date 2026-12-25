// Private, aggregate evidence only. Never feed this table to public Robot Watch.
// The cursor and case replacements commit together. A retry replays the same
// open UTC hours, including a four-minute overlap at each window boundary.
const incidentSchema=[
  `CREATE TABLE IF NOT EXISTS traffic_archive_state(
    id INTEGER PRIMARY KEY, first INTEGER NOT NULL, through INTEGER NOT NULL,
    checked INTEGER NOT NULL, gaps INTEGER NOT NULL)`,
  `CREATE TABLE IF NOT EXISTS traffic_incidents(
    id TEXT PRIMARY KEY, first INTEGER NOT NULL, summary TEXT NOT NULL, minutes TEXT NOT NULL
  ) WITHOUT ROWID`
];
const incidentSum=(rows,key)=>rows.reduce((n,r)=>n+r[key],0);
function incidentCounts(rows,label,limit=40) {
  const counts=new Map();
  for(const row of rows) {
    const key=label(row);
    counts.set(key,(counts.get(key)||0)+row.views);
  }
  const out=Array.from(counts,([label,views])=>({label,views})).sort((a,b)=>b.views-a.views||a.label.localeCompare(b.label));
  if(out.length>limit)out.push({label:'Others combined',views:incidentSum(out.splice(limit),'views')});
  return out;
}
function incidentIndex(rows) {
  const index=new Map();
  for(const row of rows){
    if(!index.has(row.minute))index.set(row.minute,[]);
    index.get(row.minute).push(row);
  }
  return index;
}

// Evaluate overlapping five-minute windows, including across hour and day
// boundaries. A quiet period has no closing event to manufacture a new burst.
function incidentWindows(counts,errors,from) {
  const series=new Map();
  function add(key,row){
    if(!series.has(key))series.set(key,[]);
    series.get(key).push(row);
  }
  for(const row of counts){
    if(row.tool!=='site'&&reachExcluded.has(row.tool))continue;
    add(row.tool,row);
    if(row.tool!=='site')add('*',row);
  }
  for(const row of errors)add('!',row);
  const cases=[];
  for(const [tool,rows] of series){
    const active=new Map();
    let left=0,sum=0,group;
    for(let i=0;i<rows.length;i++){
      const r=rows[i];
      sum+=r.views;
      active.set(r.tool,(active.get(r.tool)||0)+1);
      while(rows[left].minute<r.minute-4){
        const gone=rows[left++];
        sum-=gone.views;
        const n=active.get(gone.tool)-1;
        if(n)active.set(gone.tool,n);else active.delete(gone.tool);
      }
      if(tool==='*'?sum<20||active.size<5:sum<10)continue;
      if(!group||r.minute>group.last+5){
        group={tool,first:rows[left].minute,last:r.minute};
        cases.push(group);
      }else group.last=r.minute;
    }
  }
  // Stable pieces are bounded in size even during sustained activity.
  // Split ONLY after detection, so a burst straddling midnight still survives.
  const pieces=[];
  for(const c of cases){
    for(let first=Math.max(c.first,from);first<=c.last;){
      const last=Math.min(c.last,first+59-first%60);
      pieces.push({tool:c.tool,first,last});
      first=last+1;
    }
  }
  return pieces;
}

function incidentSummary(piece,indices,interactionStart) {
  const {tool,first,last}=piece;
  const match=r=>tool==='*'?!reachExcluded.has(r.tool):r.tool===tool;
  const combined=new Uint32Array(128);
  let covered=0,peak=0;
  const minutes=[];
  for(let minute=first;minute<=last;minute++){
    const byMinute=key=>indices[key].get(minute)||[];
    const loads=byMinute('loads'), local=loads.filter(match);
    const evidence=byMinute('details').filter(match);
    const views=incidentSum(local,'views');
    const words=new Uint32Array(128);
    let sampled=0;
    for(const row of byMinute('reach')){
      if(tool!==row.tool)continue;
      sampled+=row.measured;
      // Only the scalar estimate survives. Never store a sketch or sum reach.
      for(const [k,v] of Object.entries(JSON.parse(row.bits))){
        if(!/^w\d{1,3}$/.test(k))continue;
        words[Number(k.slice(1))]|=Number(v);
        combined[Number(k.slice(1))]|=Number(v);
      }
    }
    covered+=sampled;
    const signals=byMinute('signals')[0]||{};
    minutes.push({minute,views,screened:incidentSum(local,'screened'),flagged:incidentSum(local,'flagged'),
      estimate:sampled===views&&views?reachEstimate(words,views):null,
      // Count presses in their own minute. We never link a press to an open.
      interactions:tool!=='!'&&!reachExcluded.has(tool)&&Number.isSafeInteger(interactionStart)&&minute>=interactionStart?
        incidentSum(byMinute('uses').filter(match),'views'):null,
      allTools:incidentSum(loads.filter(r=>!reachExcluded.has(r.tool)),'views'),
      signals:{measured:signals.measured||0,checked:signals.checked||0,verified:signals.verified||0,
        declared:signals.declared||0,automated:signals.automated||0},
      agents:incidentCounts(byMinute('agents').filter(match),r=>r.label),
      checks:incidentCounts(byMinute('checks').filter(match),r=>r.family+' · '+r.status),
      browsers:incidentCounts(evidence,r=>r.browser),reasons:incidentCounts(evidence,r=>r.reason),
      networks:incidentCounts(evidence,r=>r.asn?'AS'+r.asn:'Unknown'),
      navigation:incidentCounts(evidence,r=>r.nav),
      tools:tool==='*'?incidentCounts(local,r=>r.tool):[],
      errors:incidentCounts(byMinute('errors'),r=>r.kind)});
    peak=Math.max(peak,incidentSum(minutes.slice(-5),'views'));
  }
  const views=incidentSum(minutes,'views'), unusual=minutes.reduce((sum,m)=>sum+incidentSum(m.errors,'views'),0);
  const item={id:first+'-'+tool,tool,first,last,views,peak,unusual,
    screened:incidentSum(minutes,'screened'),flagged:incidentSum(minutes,'flagged'),
    estimate:covered===views&&views?reachEstimate(combined,views):null};
  return {item,minutes};
}

async function archiveTraffic(db,now) {
  const through=now-2,oldest=now-retentionMinutes;
  const setup=await db.batch([...incidentSchema.map(s=>db.prepare(s)),
    db.prepare(agentSchema[0]),db.prepare(crawlerSchema[0]),db.prepare('SELECT * FROM traffic_archive_state WHERE id=1')]);
  const prior=setup.at(-1).results[0];
  if(prior && prior.through>=through)return;
  // Re-read the last open hour plus enough history for overlapping windows.
  const from=Math.max(oldest,prior?Math.floor((prior.through-9)/60)*60:oldest);
  const start=Math.max(oldest,from-4);
  const column='abc'[Math.floor(now/1440)%3];
  const select=(fields,table)=>db.prepare('SELECT '+fields+' FROM '+table+
    ' WHERE minute>=? AND minute<? ORDER BY minute').bind(start,through);
  const batch=await db.batch([
    db.prepare(`WITH r AS (SELECT minute,tool,sum(total) AS views FROM count_minutes
        WHERE minute>=?1 AND minute<?2 AND type='pageview' GROUP BY minute,tool),
      s AS (SELECT minute,tool,sum(measured) AS screened,sum(measured-total) AS flagged FROM traffic_screened_minutes
        WHERE minute>=?1 AND minute<?2 GROUP BY minute,tool)
      SELECT minute,tool,views,coalesce(screened,0) AS screened,coalesce(flagged,0) AS flagged
      FROM r LEFT JOIN s USING(minute,tool) ORDER BY minute,tool`).bind(start,through),
    select('minute,kind,views','unusual_minutes'),
    select('minute,measured,checked,verified,declared,automated','automation_minutes'),
    select('minute,tool,asn,browser,reason,nav,views','detail_minutes'),
    select('minute,tool,label,raw AS views','agent_minutes'),
    select('minute,tool,family,status,views','crawler_minutes'),
    select('minute,tool,measured,'+column+' AS bits','reach_minutes'),
    select('minute,tool,views','use_minutes'),
    db.prepare('SELECT first_minute FROM open_start WHERE id=1')
  ]);
  const [loads,errors,signals,details,agents,checks,reach,uses,baseline]=batch.map(r=>r.results);
  const indices=Object.fromEntries(Object.entries({loads,errors,signals,details,agents,checks,reach,uses})
    .map(([key,rows])=>[key,incidentIndex(rows)]));
  const pieces=incidentWindows(loads,errors,from);
  const records=pieces.map(piece=>incidentSummary(piece,indices,baseline[0]?.first_minute));
  // Optimistic guard prevents a late or overlapping scan from rolling back
  // the high water mark or overwriting a newer copy of a case.
  const match='coalesce((SELECT through FROM traffic_archive_state WHERE id=1),0)=?';
  const last=prior?.through||0;
  const writes=[];
  let chunk=[],size=0;
  function flush() {
    if(!chunk.length)return;
    writes.push(db.prepare(`INSERT INTO traffic_incidents(id,first,summary,minutes)
      SELECT json_extract(value,'$.item.id'),json_extract(value,'$.item.first'),
        json_extract(value,'$.item'),json_extract(value,'$.minutes')
      FROM json_each(?) WHERE ${match}
      ON CONFLICT(id) DO UPDATE SET summary=excluded.summary,minutes=excluded.minutes
      WHERE excluded.summary<>traffic_incidents.summary OR excluded.minutes<>traffic_incidents.minutes`)
      .bind('['+chunk.join(',')+']',last));
    chunk=[];size=0;
  }
  for(const record of records){
    const value=JSON.stringify(record);
    if(size+value.length>350000)flush();
    chunk.push(value);size+=value.length;
  }
  flush();
  writes.push(db.prepare(`INSERT INTO traffic_archive_state(id,first,through,checked,gaps)
    SELECT 1,?,?,?,? WHERE ${match}
    ON CONFLICT(id) DO UPDATE SET through=excluded.through,checked=excluded.checked,gaps=excluded.gaps`)
    .bind(prior?.first??oldest,through,now,(prior?.gaps||0)+Number(!!prior&&last<oldest),last));
  await db.batch(writes);
}

async function archivedTraffic(db,url) {
  const id=url.searchParams.get('id'),before=url.searchParams.get('before');
  if((id!==null&&before!==null)||[id,before].some(v=>v!==null&&!/^\d{7,10}-(?:[a-z0-9_-]{1,100}|[*!])$/.test(v)))
    return errorResponse(400,'Invalid incident selection.');
  const boot=incidentSchema.map(s=>db.prepare(s));
  if(id){
    const found=await db.batch([...boot,db.prepare('SELECT summary,minutes FROM traffic_incidents WHERE id=?').bind(id)]);
    const row=found.at(-1).results[0];
    return row?{body:{item:JSON.parse(row.summary),minutes:JSON.parse(row.minutes)}}:errorResponse(404,'Incident unavailable.');
  }
  const result=await db.batch([...boot,db.prepare('SELECT first,through,checked,gaps FROM traffic_archive_state WHERE id=1'),
    db.prepare('SELECT summary FROM traffic_incidents WHERE id<? ORDER BY id DESC LIMIT 51').bind(before||'z')]);
  const state=result.at(-2).results[0]||{first:null,through:null,checked:null,gaps:0};
  const rows=result.at(-1).results;
  const items=rows.slice(0,50).map(r=>JSON.parse(r.summary));
  return {body:{...state,items,next:rows.length>50?items.at(-1).id:null}};
}
