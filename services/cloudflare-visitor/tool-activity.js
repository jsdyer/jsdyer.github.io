// Published definitions only. Keep the allowlist identical to the client.
const activityTools = /** @type {Record<string,{title:string,features:Record<string,{label:string,choices?:Record<string,string>,finishes?:string}>}>} */ (/* ACTIVITY_DEFINITIONS */);
const activityFields=new Set(['type','tool','nav','automated','used','marks']);
const markFields=new Set(['id','first','choice']);
const knownActivity=tool=>typeof tool==='string' && Object.hasOwn(activityTools,tool);

// An extra aggregate, never a write to counts or any pageview-derived table.
async function saveActivity(db,now,tool,rows){
  const values=rows.map(()=>'(?,?,?,?,?,1)').join(',');
  await db.prepare('INSERT INTO tool_activity_daily(day,tool,dimension,feature,value,total) VALUES '+values+
    ' ON CONFLICT(day,tool,dimension,feature,value) DO UPDATE SET total=total+1')
    .bind(...rows.flatMap(row=>[dayOf(now),tool,...row])).run();
}
async function recordActivity(db,request,input,now,secret){
  const {tool,used,marks,nav}=input;
  const bad=()=>errorResponse(400,'Unknown tool activity.');
  if(!knownActivity(tool)||Object.keys(input).some(key=>!activityFields.has(key))||
     !Array.isArray(marks)||!marks.length||marks.length>6||
     (used!==undefined&&used!==true))return bad();
  if(!isOpen(automationDetection(request,input.automated).family===null,navigationKind(nav)))return {status:204};
  const features=activityTools[tool].features;
  const rows=[],seen=new Set();
  for(const mark of marks){
    if(!mark||typeof mark!=='object'||Object.keys(mark).some(key=>!markFields.has(key)))return bad();
    const {id,first,choice}=mark;
    if(typeof id!=='string'||!Object.hasOwn(features,id)||(first!==undefined&&first!==true))return bad();
    if(first===true){
      if(seen.has(id))return bad();
      seen.add(id);
      rows.push(['feature',id,'']);
    }
    if(choice!==undefined){
      if(typeof choice!=='string'||!Object.hasOwn(features[id].choices||{},choice)||seen.has(id+'|'+choice))return bad();
      seen.add(id+'|'+choice);
      rows.push(['choice',id,choice]);
    }else if(!first)return bad();
  }
  if(used){
    if(!marks.some(mark=>mark.first))return bad();
    rows.push(['use','','']);
  }
  if(!await allowed(db,request,now,'tool-activity'))return errorResponse(429,'Please try again later.');
  await saveActivity(db,now,tool,rows);
  // Reuse the document's first accepted feature batch, never each choice.
  // An unavailable reach estimate must not break the daily feature totals.
  if(used && secret && !reachExcluded.has(tool)){
    const addr=request.headers.get('CF-Connecting-IP');
    if(addr)await saveActionReach(db,now,tool,secret,addr).catch(()=>{});
  }
  return {status:204};
}

async function toolActivityReport(db,url,now){
  const options=url.searchParams.getAll('days');
  if(options.length>1||(options.length&&!['7','30','90','365'].includes(options[0])))
    return errorResponse(400,'Choose 7, 30, 90 or 365 UTC days.');
  const days=Number(options[0]||7),through=dayOf(now),from=dayOf(new Date(now.getTime()-(days-1)*dayMs));
  const [coverage,totals]=await db.batch([
    db.prepare('SELECT MIN(day) AS began FROM tool_activity_daily'),
    db.prepare('SELECT tool,dimension,feature,value,SUM(total) AS n FROM tool_activity_daily '+
      'WHERE day BETWEEN ? AND ? GROUP BY tool,dimension,feature,value ORDER BY n DESC,value').bind(from,through)
  ]);
  const tools=Object.entries(activityTools).map(([id,definition])=>{
    const features=Object.entries(definition.features).map(([key,spec])=>({
      id:key,label:spec.label,count:0,...(spec.finishes?{finishes:spec.finishes}:{}),
      choices:/** @type {Array<{id:string,label:string,count:number}>} */ ([])
    }));
    const index=new Map(features.map(f=>[f.id,f]));
    let opens=0,uses=0;
    for(const row of totals.results){
      if(row.tool!==id)continue;
      if(row.dimension==='open')opens=row.n;
      if(row.dimension==='use')uses=row.n;
      const feature=index.get(row.feature);
      if(!feature)continue;
      if(row.dimension==='feature')feature.count=row.n;
      const labels=definition.features[feature.id].choices;
      if(row.dimension==='choice'&&labels&&Object.hasOwn(labels,row.value))
        feature.choices.push({id:row.value,label:labels[row.value],count:row.n});
    }
    return {id,title:definition.title,opens,uses,features};
  });
  return {body:{days,from,through,availableFrom:coverage.results[0].began,tools}};
}

// The recent ranking uses a separate purpose and only tool-local marks.
// Keep coverage in the same sparse minute row, independent of pageviews.
// No cross-tool map or per-address rows are needed for this question.
function actionMaintenance(db,minute) {
  return [
    db.prepare('CREATE TABLE IF NOT EXISTS action_reach_start(id INTEGER PRIMARY KEY,first_minute INTEGER NOT NULL)'),
    db.prepare(`CREATE TABLE IF NOT EXISTS action_reach_minutes(
      minute INTEGER NOT NULL,tool TEXT NOT NULL,opens INTEGER NOT NULL DEFAULT 0,
      measured INTEGER NOT NULL DEFAULT 0,a TEXT NOT NULL DEFAULT '{}',
      b TEXT NOT NULL DEFAULT '{}',c TEXT NOT NULL DEFAULT '{}',
      PRIMARY KEY(minute,tool)) WITHOUT ROWID`),
    db.prepare('DELETE FROM action_reach_minutes WHERE minute<?').bind(minute-48*60)
  ];
}

async function saveActionReach(db,now,tool,secret=null,addr=null){
  const minute=Math.floor(now.getTime()/minuteMs);
  const batch=actionMaintenance(db,minute);
  batch.push(db.prepare(`INSERT INTO action_reach_start(id,first_minute) VALUES(1,?)
    ON CONFLICT(id) DO UPDATE SET first_minute=excluded.first_minute
    WHERE excluded.first_minute<first_minute`).bind(minute));
  if(!addr) {
    batch.push(db.prepare(`INSERT INTO action_reach_minutes(minute,tool,opens) VALUES(?,?,1)
      ON CONFLICT(minute,tool) DO UPDATE SET opens=opens+1`).bind(minute,tool));
  } else {
    const bits=await reachBits('tool-action-v1|'+secret,addr,tool,Math.floor(minute/minutesPerDay));
    const updates=['a','b','c'].map(col=>col+'=json_set('+col+',?,coalesce(json_extract('+col+',?),0) | ?)');
    batch.push(db.prepare(`INSERT INTO action_reach_minutes(minute,tool,measured,a,b,c) VALUES(?,?,1,?,?,?)
      ON CONFLICT(minute,tool) DO UPDATE SET measured=measured+1,${updates.join(',')}`)
      .bind(minute,tool,...bits.map(([word,value])=>JSON.stringify({[word]:value})),
        ...bits.flatMap(([word,value])=>['$.'+word,'$.'+word,value])));
  }
  await db.batch(batch);
}

async function recordToolAction(db,request,input,now,secret) {
  const {tool,nav,automated}=input;
  if(!onlyKeys(input,['type','tool','nav','automated']) || !known.has(tool) ||
      knownActivity(tool) || reachExcluded.has(tool) || (automated!==undefined && typeof automated!=='boolean'))
    return errorResponse(400,'Unknown tool action.');
  const addr=request.headers.get('CF-Connecting-IP');
  if(!addr || !secret || !isOpen(automationDetection(request,automated).family===null,navigationKind(nav)))
    return {status:204};
  if(!await allowed(db,request,now,'tool-action'))return errorResponse(429,'Please try again later.');
  await saveActionReach(db,now,tool,secret,addr);
  return {status:204};
}

async function readActionReach(db,start,end,minute) {
  // Use one generation for the entire interval, even across two midnights.
  const column=['a','b','c'][Math.floor(minute/minutesPerDay)%3];
  const result=await db.batch([...actionMaintenance(db,minute),
    db.prepare('SELECT first_minute FROM action_reach_start WHERE id=1'),
    db.prepare(`SELECT tool,opens,measured,${column} AS bits FROM action_reach_minutes
      WHERE minute>=? AND minute<? ORDER BY minute,tool`).bind(start,end)]);
  const first=result.at(-2).results[0]?.first_minute;
  const maps=new Map();
  for(const {tool,opens,measured,bits} of result.at(-1).results) {
    if(!maps.has(tool))maps.set(tool,{words:new Uint32Array(reachSize/32),opens:0,measured:0});
    const row=maps.get(tool);
    row.opens+=opens;
    row.measured+=measured;
    if(measured)for(const [word,mask] of Object.entries(JSON.parse(bits)))
      row.words[Number(word.slice(1))]|=mask;
  }
  const actionReach=Array.from(maps,([tool,{opens,measured,words}])=>({
    tool,opens,measured,estimate:measured?reachEstimate(words,measured):0
  }));
  return {actionReach,actionReachBegan:Number.isSafeInteger(first)?new Date(first*minuteMs).toISOString():null};
}
