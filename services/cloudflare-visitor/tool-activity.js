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
async function recordActivity(db,request,input,now){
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
