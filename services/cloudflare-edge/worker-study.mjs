import {DAY,dayOf,iso} from './history.mjs';

// One row per observed UTC minute. The colo describes where the Worker ran.
// Do not infer client location or combine these with browser pageview counts.
export const studyQuery=`SELECT toStartOfMinute(timestamp) AS bucket, count(*) AS calls,
  countIf(coloCode='SIN') AS singapore FROM events.workersInvocations
  WHERE timestamp >= $start AND timestamp < $end AND scriptName=$script
  GROUP BY toStartOfMinute(timestamp) LIMIT 1441`;
const open=n=>Number.isSafeInteger(n)&&n>=10;
const safe=n=>n===0||open(n);
const valid=ok=>{if(!ok)throw Error('Invalid Worker history');};
export function checkedWorkerStudy(input){
  valid(input?.version===1);
  const {hours,singapore,peak}=input;
  valid([hours,singapore].every(a=>Array.isArray(a)&&a.length===24));
  for(let h=0;h<24;h++){
    valid(hours[h]===null||open(hours[h]));
    valid(singapore[h]===null||(open(singapore[h])&&open(hours[h])&&safe(hours[h]-singapore[h])));
  }
  let high=null;
  if(peak!==null){
    const {minute,calls,singapore:n}=peak,h=Math.floor(minute/60);
    valid(Number.isInteger(minute)&&minute>=0&&minute<1440&&open(calls)&&open(hours[h])&&safe(hours[h]-calls));
    valid(n===null||(open(n)&&safe(calls-n)&&open(singapore[h])&&safe(singapore[h]-n)&&
      safe(hours[h]-singapore[h]-(calls-n))));
    high={minute,calls,singapore:n};
  }
  return {version:1,hours:[...hours],singapore:[...singapore],peak:high};
}
export function workerStudy(day,rows){
  valid(Array.isArray(rows)&&rows.length>0&&rows.length<=1440);
  const hours=Array(24).fill(0),singapore=Array(24).fill(0),seen=new Set();
  let top=null;
  for(const row of rows){
    const text=String(row.bucket).replace(' ','T');
    valid(/^\d{4}-\d\d-\d\dT\d\d:\d\d:00(?:\.000)?Z?$/.test(text)&&text.slice(0,10)===day);
    const minute=(Date.parse(text.endsWith('Z')?text:text+'Z')-Date.parse(day))/60000;
    const calls=Number(row.calls),n=Number(row.singapore);
    valid(Number.isInteger(minute)&&minute>=0&&minute<1440&&!seen.has(minute)&&
      /^[0-9]+$/.test(String(row.calls))&&/^[0-9]+$/.test(String(row.singapore))&&
      Number.isSafeInteger(calls)&&calls>0&&Number.isSafeInteger(n)&&n>=0&&n<=calls);
    seen.add(minute);
    const h=Math.floor(minute/60);
    hours[h]+=calls;singapore[h]+=n;
    if(!top||calls>top.calls||(calls===top.calls&&minute<top.minute))top={minute,calls,singapore:n};
  }
  // Withhold a small residual as well as the class that would reveal it.
  const low=hours.filter(n=>n<10).reduce((a,b)=>a+b,0);
  if(low>0&&low<10){
    const other=Math.min(...hours.filter(open));
    if(Number.isFinite(other))hours[hours.indexOf(other)]=0;
  }
  for(let h=0;h<24;h++){
    if(!open(hours[h]))hours[h]=null;
    if(!hours[h]||!open(singapore[h])||!safe(hours[h]-singapore[h]))singapore[h]=null;
  }
  const h=Math.floor(top.minute/60);
  let peak=null;
  if(open(top.calls)&&hours[h]&&safe(hours[h]-top.calls)){
    const n=top.singapore,rest=top.calls-n;
    const show=singapore[h]&&open(n)&&safe(rest)&&safe(singapore[h]-n)&&safe(hours[h]-singapore[h]-rest);
    peak={minute:top.minute,calls:top.calls,singapore:show?n:null};
  }
  valid(hours.some(open));
  return checkedWorkerStudy({version:1,hours,singapore,peak});
}

export const saveWorkerStudy=`UPDATE edge_trails SET runs=json_set(runs,'$.workerStudy',json(?))
  WHERE day=? AND json_extract(runs,'$.day')=day AND json_type(runs,'$.workerStudy') IS NULL`;
// Reuse the existing timer. Closed days only, one small conditional update
// per day. A missing source or a late HTTP close is eligible for retry.
export async function archiveWorkerStudy(env,storage,now){
  if(!env.ANALYTICS_SQL?.query)return;
  const hour=3600000,today=now-now%DAY,key='worker-study-v1';
  if(now<today+hour||(await storage.get(key))>now)return;
  await storage.put(key,now+hour);
  const {results}=await env.ARCHIVE.prepare(`SELECT day FROM edge_trails WHERE day>=? AND day<?
    AND json_extract(runs,'$.day')=day AND json_type(runs,'$.workerStudy') IS NULL ORDER BY day DESC`)
    .bind(dayOf(today-7*DAY),dayOf(today)).all();
  if(!results.length)return;
  const day=results[0].day,ms=Date.parse(day);
  const {data}=await env.ANALYTICS_SQL.query({query:studyQuery,params:{
    start:iso(ms),end:iso(ms+DAY),script:'coolcode-visitor-api'}});
  const study=workerStudy(day,data);
  await env.ARCHIVE.prepare(saveWorkerStudy).bind(JSON.stringify(study),day).run();
  if(results.length>1)await storage.put(key,now+600000);
}

// An optional reviewed comparison. Keep only counts meeting the publication
// threshold. The two geographic fields refer to different populations.
export function checkedWorkerWindow(value){
  const windows=[[788,60],[824,1],[1180,60]];
  valid(value?.version===1&&Array.isArray(value.rows)&&value.rows.length===3);
  const rows=value.rows.map((row,i)=>{
    valid(Array.isArray(row)&&row.length===8&&row[0]===windows[i][0]&&row[1]===windows[i][1]);
    valid(row.slice(2).every(n=>n===null||open(n)));
    valid(row[3]===null||(open(row[2])&&safe(row[2]-row[3])));
    return [...row];
  });
  const [a,b]=rows;
  for(let i=2;i<8;i++)if(a[i]!==null&&b[i]!==null)valid(safe(a[i]-b[i]));
  if(a[3]!==null&&b[3]!==null)valid(safe((a[2]-a[3])-(b[2]-b[3])));
  const packet={version:1,rows};
  if(Object.hasOwn(value,'mix')){
    // Chrome major 150–159 in order. Keep only the two reviewed platform
    // counts per version, tied to the later Care Compass HTTP total.
    valid(Array.isArray(value.mix)&&value.mix.length===10);
    let sum=0;
    packet.mix=value.mix.map(pair=>{
      valid(Array.isArray(pair)&&pair.length===2&&open(pair[0])&&open(pair[1]));
      sum+=pair[0]+pair[1];
      return [pair[0],pair[1]];
    });
    valid(sum===rows[2][7]);
  }
  if(Object.hasOwn(value,'pulse')){
    // Site-wide recorded pageviews. The ten-second peak is inside the
    // minute for these reviewed windows. Neither count is a caller location.
    const pulse={};
    for(const [key,index] of [['first',824],['later',1183]]){
      const point=value.pulse?.[key];
      valid(Array.isArray(point)&&point.length===4&&point[1]===index);
      const [hour,minute,views,ten]=point;
      valid(open(hour)&&open(views)&&open(ten)&&safe(hour-views)&&safe(views-ten));
      pulse[key]=[hour,minute,views,ten];
    }
    packet.pulse=pulse;
  }
  // Keep this hour separate from the overlapping header sample below.
  // The Worker records request types. The proxy measures file responses.
  if(Object.hasOwn(value,'followup')){
    const {start,end,samples,post,options,postSG,optionsSG,views,suggestions,html,scripts,chrome}=value.followup;
    valid(start===1329&&end===1389);
    valid([samples,post,options,postSG,optionsSG,views,suggestions,html,scripts,chrome].every(open));
    valid(post===views+suggestions&&safe(samples-post-options));
    valid(safe(post-postSG)&&safe(options-optionsSG)&&safe(html-chrome));
    packet.followup={start,end,samples,post,options,postSG,optionsSG,views,suggestions,html,scripts,chrome};
  }
  if(Object.hasOwn(value,'checks')){
    const {start,end,plain,otherHeader,viewsSG,suggestionsSG,otherHeaderSG}=value.checks;
    valid(start===1367&&end===1427);
    valid([plain,otherHeader,viewsSG,suggestionsSG,otherHeaderSG].every(open));
    valid(safe(plain-viewsSG-suggestionsSG)&&safe(otherHeader-otherHeaderSG));
    packet.checks={start,end,plain,otherHeader,viewsSG,suggestionsSG,otherHeaderSG};
  }
  if(!Object.hasOwn(value,'legacy'))return packet;
  const {start,end,post,options,postSin,optionsSin,postSG,optionsSG,views}=value.legacy;
  valid(start===1246&&end===1262);
  for(const [group,portion] of [[post,postSin],[post,postSG],[post,views],[options,optionsSin],[options,optionsSG]]){
    valid(open(group)&&open(portion)&&safe(group-portion));
  }
  return {...packet,legacy:{start,end,post,options,postSin,optionsSin,postSG,optionsSG,views}};
}
