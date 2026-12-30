// Published definitions only. Keep the allowlist identical to the client.
const activityTools = /** @type {Record<string,{title:string,features:Record<string,{label:string,choices?:Record<string,string>,finishes?:string}>}>} */ (/* ACTIVITY_DEFINITIONS */);
const activityFields=new Set(['type','tool','nav','automated','used','marks','referral']);
const markFields=new Set(['id','first','choice']);
const knownActivity=tool=>typeof tool==='string' && Object.hasOwn(activityTools,tool);

// An extra aggregate, never a write to counts or any pageview-derived table.
async function saveActivity(db,now,tool,rows){
  const values=rows.map(()=>'(?,?,?,?,?,1)').join(',');
  await db.prepare('INSERT INTO tool_activity_daily(day,tool,dimension,feature,value,total) VALUES '+values+
    ' ON CONFLICT(day,tool,dimension,feature,value) DO UPDATE SET total=total+1')
    .bind(...rows.flatMap(row=>[dayOf(now),tool,...row])).run();
}
async function recordActivity(db,request,input,now,secret,marked=false){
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
    if(addr) {
      await saveActionReach(db,now,tool,secret,addr,marked).catch(()=>{});
      if(input.referral)await trackWrite(db,'Referrers',now,recordReferralAction(db,input,now,secret));
    }
  }
  return {status:204};
}

// Fixed public catalogue keys only. The two counts are independent of
// pageviews, tool controls, address marks and navigation histories.
const suggestionSchema=`CREATE TABLE IF NOT EXISTS question_days(
  day TEXT NOT NULL,tool TEXT NOT NULL,target TEXT NOT NULL,
  shown INTEGER NOT NULL,followed INTEGER NOT NULL,PRIMARY KEY(day,tool,target)) WITHOUT ROWID`;
async function recordQuestion(db,request,input,now){
  const {tool,target,nav,kind,automated}=input;
  if(!onlyKeys(input,['type','tool','target','kind','nav','automated'])||
    ![tool,target].every(id=>typeof id==='string'&&known.has(id)&&!reachExcluded.has(id))||
    tool===target||!['show','follow'].includes(kind)||(automated!==undefined&&typeof automated!=='boolean'))
    return errorResponse(400,'Unknown related question.');
  if(!isOpen(automationDetection(request,automated).family===null,navigationKind(nav)))return {status:204};
  if(!await allowed(db,request,now,'suggestion'))return errorResponse(429,'Please try again later.');
  await db.batch([db.prepare(suggestionSchema),
    db.prepare(`INSERT INTO question_days VALUES(?,?,?,?,?) ON CONFLICT(day,tool,target)
      DO UPDATE SET shown=shown+excluded.shown,followed=followed+excluded.followed`)
      .bind(dayOf(now),tool,target,Number(kind==='show'),Number(kind==='follow'))]);
  return {status:204};
}
async function questionReport(db,from,through){
  const [,first,rows]=await db.batch([db.prepare(suggestionSchema),
    db.prepare('SELECT min(day) began FROM question_days'),
    db.prepare(`SELECT tool,target,sum(shown) shown,sum(followed) followed FROM question_days
      WHERE day BETWEEN ? AND ? GROUP BY tool,target ORDER BY followed DESC,shown DESC,tool,target`).bind(from,through)]);
  return {began:first.results[0].began,rows:rows.results};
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
  return {body:{days,from,through,availableFrom:coverage.results[0].began,tools,questions:await questionReport(db,from,through).catch(()=>null)}};
}

// The ranking still uses only tool-local words. A separate daily aggregate
// for the overall growth chart expires with these same minute rows.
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

// Keep count-only history even after all matching data has expired. Copy
// the pre-upgrade minute totals once in the same transaction as the first
// write or read. A prior press alone cannot be converted to a tool action.
function actionHistory(db,minute){
  return [
    db.prepare('CREATE TABLE IF NOT EXISTS action_upgrade(id INTEGER PRIMARY KEY,first_minute INTEGER NOT NULL)'),
    db.prepare(`CREATE TABLE IF NOT EXISTS action_days(day TEXT NOT NULL,tool TEXT NOT NULL,
      opens INTEGER NOT NULL,measured INTEGER NOT NULL,PRIMARY KEY(day,tool)) WITHOUT ROWID`),
    db.prepare(`CREATE TABLE IF NOT EXISTS action_week_marks(day TEXT NOT NULL,tool TEXT NOT NULL,
      measured INTEGER NOT NULL,bits TEXT NOT NULL,PRIMARY KEY(day,tool)) WITHOUT ROWID`),
    db.prepare(`INSERT OR IGNORE INTO action_days
      SELECT date(minute*60,'unixepoch'),tool,sum(opens),sum(measured) FROM action_reach_minutes
      WHERE minute>=coalesce((SELECT 9007199254740991 FROM action_upgrade WHERE id=1),0) GROUP BY 1,tool`),
    db.prepare('INSERT OR IGNORE INTO action_upgrade VALUES(1,?)').bind(minute),
    db.prepare("DELETE FROM action_week_marks WHERE day<date(?*60,'unixepoch','-6 days')").bind(minute)
  ];
}

// Separate independent, tool-local maps for seven possible report end
// dates. One sparse row per tool/day with activity. No IP or event log.
async function weekUpdate(db,now,tool,secret,addr,batch){
  const day=Math.floor(now.getTime()/dayMs),key=await cohortKey('action-week-v1|'+secret);
  const bins=await Promise.all(Array.from({length:7},(_,i)=>cohortBin(key,(day+i)+'|'+tool+'|'+addr)));
  const initial={},args=[];
  const changes=bins.map((bin,i)=>{
    const bit=bin%reachSize,word='d'+((day+i)%7)+'w'+(bit>>>5),mask=2**(bit%32);
    initial[word]=mask;
    args.push('$.'+word,'$.'+word,mask);
    return '?,coalesce(json_extract(bits,?),0) | ?';
  });
  batch.push(db.prepare(reviewMarkSchema),reviewMark(db,Math.floor(now.getTime()/minuteMs),tool,'a',initial));
  return db.prepare(`INSERT INTO action_week_marks(day,tool,measured,bits) VALUES(?,?,1,?)
    ON CONFLICT(day,tool) DO UPDATE SET measured=measured+1,bits=json_set(bits,${changes.join(',')})`)
    .bind(dayOf(now),tool,JSON.stringify(initial),...args);
}

async function actionHistoryReport(db,start,end,minute,weekly){
  const data=await db.batch([...actionMaintenance(db,minute),...actionHistory(db,minute),
    db.prepare('SELECT first_minute FROM action_reach_start WHERE id=1'),
    db.prepare('SELECT first_minute FROM action_upgrade WHERE id=1'),
    db.prepare(`SELECT tool,sum(opens) opens,sum(measured) measured FROM action_days
      WHERE day BETWEEN ? AND ? GROUP BY tool`).bind(start,end),
    db.prepare(weekly?'SELECT tool,measured,bits FROM action_week_marks WHERE day BETWEEN ? AND ?':
      'SELECT 1 WHERE ? IS NULL AND ? IS NULL').bind(start,end)]);
  const stamp=r=>r.results[0]?new Date(r.results[0].first_minute*minuteMs).toISOString():null;
  const totals=data.at(-2).results,common={actionReachBegan:stamp(data.at(-4)),dailyActions:totals};
  if(!weekly)return common;
  const prefix='d'+(Math.floor(minute/minutesPerDay)%7)+'w',maps=new Map();
  for(const {tool,measured,bits} of data.at(-1).results){
    if(!maps.has(tool))maps.set(tool,{words:new Uint32Array(reachSize/32),measured:0});
    const m=maps.get(tool);
    m.measured+=measured;
    for(const [word,mask] of Object.entries(JSON.parse(bits)))
      if(word.startsWith(prefix))m.words[Number(word.slice(3))]|=mask;
  }
  return {...common,weeklyBegan:stamp(data.at(-3)),weeklyActionReach:totals.map(({tool,measured})=>{
    const m=maps.get(tool);
    return {tool,covered:m?.measured??0,estimate:m?reachEstimate(m.words,m.measured):measured?null:0};
  })};
}

async function saveActionReach(db,now,tool,secret=null,addr=null,marked=false){
  const minute=Math.floor(now.getTime()/minuteMs);
  const batch=[...actionMaintenance(db,minute),...actionHistory(db,minute)];
  batch.push(db.prepare(`INSERT INTO action_days VALUES(?,?,?,?)
    ON CONFLICT(day,tool) DO UPDATE SET opens=opens+excluded.opens,measured=measured+excluded.measured`)
    .bind(dayOf(now),tool,Number(!addr),Number(Boolean(addr))));
  batch.push(db.prepare(`INSERT INTO action_reach_start(id,first_minute) VALUES(1,?)
    ON CONFLICT(id) DO UPDATE SET first_minute=excluded.first_minute
    WHERE excluded.first_minute<first_minute`).bind(minute));
  if(!addr) {
    batch.push(db.prepare(`INSERT INTO action_reach_minutes(minute,tool,opens) VALUES(?,?,1)
      ON CONFLICT(minute,tool) DO UPDATE SET opens=opens+1`).bind(minute,tool));
  } else {
    if(marked)batch.push(...ownerCount(db,now,tool,true));
    batch.push(await weekUpdate(db,now,tool,secret,addr,batch));
    const bits=await reachBits('tool-action-v1|'+secret,addr,tool,Math.floor(minute/minutesPerDay));
    // Add a daily sketch to the same atomic write. Never prevent a regular
    // tool action from being recorded if its optional coverage is unavailable.
    const growth=await growthMark(secret,addr,minute,tool).catch(()=>null);
    const updates=['a','b','c'].map(col=>col+'=json_set('+col+',?,coalesce(json_extract('+col+',?),0) | ?'+
      (col==='a'&&growth?",'$.growth.n',coalesce(json_extract(a,'$.growth.n'),0)+1,?,coalesce(json_extract(a,?),0) | ?":"")+')');
    const args=bits.flatMap(([word,value])=>['$.'+word,'$.'+word,value]);
    if(growth)args.splice(3,0,growth.path,growth.path,growth.mask);
    batch.push(db.prepare(`INSERT INTO action_reach_minutes(minute,tool,measured,a,b,c) VALUES(?,?,1,?,?,?)
      ON CONFLICT(minute,tool) DO UPDATE SET measured=measured+1,${updates.join(',')}`)
      .bind(minute,tool,...bits.map(([word,value],i)=>JSON.stringify({
        [word]:value,...(i===0&&growth?{growth:{n:1,[growth.word]:growth.mask}}:{})})),...args));
  }
  await db.batch(batch);
}

async function recordToolAction(db,request,input,now,secret,marked=false) {
  const {tool,nav,automated}=input;
  if(!onlyKeys(input,['type','tool','nav','automated','referral']) || !known.has(tool) ||
      knownActivity(tool) || reachExcluded.has(tool) || (automated!==undefined && typeof automated!=='boolean'))
    return errorResponse(400,'Unknown tool action.');
  const addr=request.headers.get('CF-Connecting-IP');
  if(!addr || !secret || !isOpen(automationDetection(request,automated).family===null,navigationKind(nav)))
    return {status:204};
  if(!await allowed(db,request,now,'tool-action'))return errorResponse(429,'Please try again later.');
  await saveActionReach(db,now,tool,secret,addr,marked);
  if(input.referral)await trackWrite(db,'Referrers',now,recordReferralAction(db,input,now,secret));
  return {status:204};
}

async function readActionReach(db,start,end,minute,review=new Map()) {
  // Use one generation for the entire interval, even across two midnights.
  const column=['a','b','c'][Math.floor(minute/minutesPerDay)%3];
  const result=await db.batch([...actionMaintenance(db,minute),...actionHistory(db,minute),
    db.prepare('SELECT first_minute FROM action_reach_start WHERE id=1'),
    db.prepare(`SELECT minute,tool,opens,measured,${column} AS bits FROM action_reach_minutes
      WHERE minute>=? AND minute<? ORDER BY minute,tool`).bind(start,end)]);
  const first=result.at(-2).results[0]?.first_minute;
  const maps=new Map();
  for(const {minute:at,tool,opens,measured,bits} of result.at(-1).results) {
    if(!maps.has(tool))maps.set(tool,{words:new Uint32Array(reachSize/32),opens:0,measured:0});
    const row=maps.get(tool);
    row.opens+=opens;
    row.measured+=measured;
    const compare=review.get(tool);
    const kept=compare && !compare.skip.has(at);
    if(kept){
      if(!compare.actions)compare.actions={words:new Uint32Array(reachSize/32),measured:0};
      compare.actions.measured+=measured;
    }
    if(measured)for(const [word,mask] of Object.entries(JSON.parse(bits))) {
      if(!word.startsWith('w'))continue;
      const index=Number(word.slice(1));
      row.words[index]|=mask;
      if(kept)compare.actions.words[index]|=mask;
    }
  }
  for(const [tool,r] of review){
    // All covered rows can fall inside the burst. Only a tool with no
    // action-counter rows at all lacks coverage for this window.
    if(maps.has(tool))r.actionEstimate=r.actions?.measured?reachEstimate(r.actions.words,r.actions.measured):0;
  }
  const actionReach=Array.from(maps,([tool,{opens,measured,words}])=>({
    tool,opens,measured,estimate:measured?reachEstimate(words,measured):0
  }));
  return {actionReach,actionReachBegan:Number.isSafeInteger(first)?new Date(first*minuteMs).toISOString():null};
}
