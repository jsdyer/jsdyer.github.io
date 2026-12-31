// Private, reversible growth overlay. The ordinary archives are never updated.
// No rule identifier, address, input value or sequence of events is copied to
// these daily aggregates. A seven-date guard prevents duplicate imports.
const ownerPastSchema=`CREATE TABLE IF NOT EXISTS owner_past_totals(
  day TEXT NOT NULL,tool TEXT NOT NULL,opens INTEGER NOT NULL,actions INTEGER NOT NULL,
  covered INTEGER NOT NULL,separate INTEGER NOT NULL,PRIMARY KEY(day,tool)) WITHOUT ROWID`;
const ownerGuardSchema=`CREATE TABLE IF NOT EXISTS owner_past_checks(
  code TEXT PRIMARY KEY,expires INTEGER NOT NULL) WITHOUT ROWID`;
function ownerHistoryInit(db,minute){
  return [...ownerInit(db,minute),db.prepare(exclusionSchema),db.prepare(ownerPastSchema),
    db.prepare(ownerGuardSchema),db.prepare(reviewDaySchema),db.prepare(reviewMarkSchema)];
}

// Fold the temporary owner subset with exactly the same minute boundaries
// and burst windows as the growth archive. Preserve days with no owner events.
async function ownerDay(db,day,minute,began,interval=null){
  const start=dateMinute(day),end=Math.min(start+minutesPerDay,minute+1);
  const {review,rows}=interval??await reviewInterval(db,start-4,Math.min(end+2,minute+1));
  const events=await db.prepare(`SELECT minute,tool,opens,actions FROM owner_counter_minutes
    WHERE minute>=? AND minute<?`).bind(start,end).all();
  const tools=Object.create(null);
  const held=r=>review.get(r.tool)?.skip.has(r.minute);
  for(const r of events.results){
    if(held(r))continue;
    const count=tools[r.tool]??={opens:0,actions:0};
    count.opens+=r.opens;
    count.actions+=r.actions;
  }
  let prior=0;
  for(const r of rows)if(r.minute>=start&&r.minute<Math.min(began,end)&&!held(r))prior+=r.views;
  return {tools,prior};
}
async function saveOwnerDays(db,minute){
  const [start,ready]=(await db.batch([...ownerHistoryInit(db,minute),
    db.prepare('SELECT minute FROM owner_tracking_start WHERE id=1'),
    db.prepare(`SELECT g.day FROM growth_tool_history g LEFT JOIN owner_counter_days o ON o.day=g.day
      WHERE o.day IS NULL AND g.day>=? AND g.day<?`).bind(minuteDate(minute-retentionMinutes),minuteDate(minute))])).slice(-2);
  const began=start.results[0].minute;
  for(const {day} of ready.results){
    if(day<minuteDate(began)||dateMinute(day)<minute-retentionMinutes)continue;
    const summary=await ownerDay(db,day,minute,began);
    await db.prepare('INSERT OR IGNORE INTO owner_counter_days VALUES(?,?)').bind(day,JSON.stringify(summary)).run();
  }
  await db.batch([db.prepare('DELETE FROM owner_counter_minutes WHERE minute<?').bind(minute-retentionMinutes),
    db.prepare('DELETE FROM owner_past_checks WHERE expires<=?').bind(minute)]);
}

// Reuse the seven pre-existing weekly positions for this authenticated
// connection only. Require a match in every generation. There is no
// history search by supplied address. IP sharing and collisions remain possible.
function weeklyMultiplicity(marks){
  const slots=new Uint32Array(7);
  for(const [name,bits] of Object.entries(marks)){
    if(!/^d[0-6]w\d+$/.test(name))continue;
    let word=Number(bits)>>>0;
    while(word){slots[Number(name[1])]++;word=(word&(word-1))>>>0;}
  }
  return slots.every(n=>n>0)?Math.max(...slots):0;
}
async function pastEstimate(marks,limit,parts,key,addr,day,tool,offset){
  const n=marks?.n??0;
  if(!n||n>limit||!Number.isSafeInteger(n))return [0,0];
  const distinct=weeklyMultiplicity(marks);
  if(!distinct||distinct>n)return [0,0];
  const tests=[];
  for(let i=0;i<7;i++){
    const bytes=await crypto.subtle.sign('HMAC',key,encoder.encode((day+i)+'|'+tool+'|'+addr));
    const bit=new DataView(bytes).getUint16(offset)%reachSize;
    const word='d'+((day+i)%7)+'w'+(bit>>>5),mask=2**(bit%32);
    if(!(marks[word]&mask))return [0,n];
    tests.push([word,mask]);
  }
  if(distinct===1)return [n,n];
  // Minute aggregates can separate repeats on a mixed day. Only use
  // them if they reconcile with the original, outside-burst population.
  if(parts.length&&parts.reduce((s,m)=>s+(m.n||0),0)===n){
    const merged={};
    for(const m of parts)combineWeek(merged,m);
    if(Object.keys(merged).length===Object.keys(marks).length&&
       Object.keys(merged).every(k=>merged[k]===marks[k])){
      let matched=0,unknown=0;
      for(const m of parts)if(tests.every(([k,b])=>m[k]&b)){
        const count=weeklyMultiplicity(m);
        if(count===1)matched+=m.n;
        else if(count>1){matched++;unknown+=Math.max(0,m.n-count);}
      }
      if(matched)return [Math.min(matched,n-distinct+1),n-unknown];
    }
  }
  // A mixed group establishes one likely visit. Leave ambiguous repeats in.
  return [1,distinct];
}

async function estimatePast(db,minute,cutoff,addr,secret,code,began){
  const first=minuteDate(minute-6*minutesPerDay),last=minuteDate(cutoff);
  const [saved,recent]=await db.batch([
    db.prepare('SELECT day,counts FROM review_days WHERE day>=? AND day<=?').bind(first,last),
    db.prepare(`SELECT minute,tool,v,a FROM review_marks WHERE minute>=? AND minute<? ORDER BY minute`)
      .bind(minute-retentionMinutes,cutoff)]);
  const days=new Map(saved.results.map(r=>[r.day,JSON.parse(r.counts).full]));
  const groups=new Map();
  for(const row of recent.results){
    const day=minuteDate(row.minute),id=day+'|'+row.tool;
    if(!groups.has(id))groups.set(id,{v:[],a:[]});
    for(const key of ['v','a']){
      const marks=JSON.parse(row[key]);
      if(marks.n)groups.get(id)[key].push(marks);
    }
  }
  // The start date can still be open. Never borrow later views or
  // classify an older, sealed day again with a different rule.
  const split=dateMinute(last);
  // If the cutoff falls inside a sealed date, do not read the full day as
  // pre-rule traffic. Only a matching classifier and complete minute range
  // can separate its earlier portion. A gap is safer than a double count.
  if(days.has(last))days.delete(last);
  const sealed=saved.results.find(r=>r.day===last);
  if(cutoff>split&&split>=minute-retentionMinutes&&
      (!sealed||['revised','distributed'].includes(JSON.parse(sealed.counts).rule))){
    days.set(last,await reduceReview(db,split,cutoff,split-4,Math.min(minute+1,cutoff+2)));
  }
  const viewKey=await cohortKey('view-week-v1|'+secret),actionKey=await cohortKey('action-week-v1|'+secret);
  const writes=[];
  for(const [day,records] of days){
    const index=Math.floor(dateMinute(day)/minutesPerDay);
    if(!Array.isArray(records)||dateMinute(day)>=cutoff)continue;
    const totals=await Promise.all(records.map(async r=>{
      const parts=groups.get(day+'|'+r.tool);
      const [opens,covered]=await pastEstimate(r.v,r.kept,parts?.v??[],viewKey,addr,index,r.tool,4);
      const [actions]=await pastEstimate(r.a,r.a?.n??0,parts?.a??[],actionKey,addr,index,r.tool,0);
      return [r.tool,opens,actions,covered];
    }));
    const rows=totals.filter(r=>r[2]||r[3]);
    if(rows.length)writes.push(db.prepare(`INSERT INTO owner_past_totals(day,tool,opens,actions,covered,separate)
      SELECT ?,json_extract(value,'$[0]'),json_extract(value,'$[1]'),json_extract(value,'$[2]'),json_extract(value,'$[3]'),?
      FROM json_each(?) WHERE NOT EXISTS(SELECT 1 FROM owner_past_checks WHERE code=?)
      ON CONFLICT(day,tool) DO UPDATE SET opens=opens+excluded.opens,actions=actions+excluded.actions,
        covered=max(covered,excluded.covered),separate=min(separate,excluded.separate)`).bind(day,
        Number(cutoff<=began||day<minuteDate(began)),JSON.stringify(rows),code));
  }
  // D1 batches are transactional. Concurrent tabs cannot import twice.
  writes.push(db.prepare('INSERT OR IGNORE INTO owner_past_checks VALUES(?,?)')
    .bind(code,minute+7*minutesPerDay));
  await db.batch(writes);
}

async function checkOwnerHistory(db,request,secret,minute){
  const addr=exactAddress(request.headers.get('CF-Connecting-IP'));
  if(!secret||!addr)return false;
  const [rules,seen,start]=(await db.batch([...ownerHistoryInit(db,minute),
    db.prepare('SELECT digest,created FROM owner_traffic_exclusions WHERE expires=0 OR expires>?').bind(Date.now()),
    db.prepare('SELECT code FROM owner_past_checks WHERE expires>?').bind(minute),
    db.prepare('SELECT minute FROM owner_tracking_start WHERE id=1')])).slice(-3);
  if(!rules.results.length)return false;
  const tag=await exclusionTag(secret,addr);
  const rule=rules.results.find(r=>r.digest===tag);
  if(!rule)return false;
  const code=await exclusionTag(secret,'past|'+addr);
  if(!seen.results.some(r=>r.code===code)){
    await db.prepare('DELETE FROM owner_past_checks WHERE expires<=?').bind(minute).run();
    const until=Math.min(minute,Math.max(start.results[0].minute,Math.floor(rule.created/minuteMs)));
    await estimatePast(db,minute,until,addr,secret,code,start.results[0].minute);
  }
  return true;
}

// Return additive deltas beside the original fields. Unique IP estimates,
// reach, initial coverage and the burst classification never get subtracted.
async function privateGrowth(db,request,url,now,secret,byTool){
  const options=url.searchParams.getAll('mine');
  if(!options.length)return growthReport(db,url,now,secret,byTool);
  if(options.length!==1||options[0]!=='hide')return errorResponse(400,'Unknown owner filter.');
  const query=new URL(url.href);
  query.searchParams.delete('mine');
  const intervals=new Map();
  const result=await growthReport(db,query,now,secret,byTool,intervals);
  if(!('rows' in result.body))return result;
  const {rows,from,through}=result.body,minute=Math.floor(now.getTime()/minuteMs);
  const current=await checkOwnerHistory(db,request,secret,minute);
  const [start,archived,past,anyPast,toolCounts]=(await db.batch([...ownerHistoryInit(db,minute),
    db.prepare('SELECT minute FROM owner_tracking_start WHERE id=1'),
    db.prepare('SELECT day,summary FROM owner_counter_days WHERE day BETWEEN ? AND ?').bind(from,through),
    db.prepare('SELECT day,tool,opens,actions,covered,separate FROM owner_past_totals WHERE day BETWEEN ? AND ?').bind(from,through),
    db.prepare('SELECT 1 AS present FROM owner_past_totals LIMIT 1'),
    db.prepare(`SELECT day,summary FROM growth_tool_history WHERE day BETWEEN ? AND ?
      AND day IN (SELECT day FROM owner_past_totals) AND ?=0`).bind(from,through,Number(byTool))])).slice(-5);
  const began=start.results[0].minute;
  const stored=new Map(archived.results.map(r=>[r.day,JSON.parse(r.summary)]));
  const recorded=new Map(toolCounts.results.map(r=>[r.day,JSON.parse(r.summary).tools]));
  const retro=new Map();
  for(const r of past.results){
    if(!retro.has(r.day))retro.set(r.day,new Map());
    retro.get(r.day).set(r.tool,r);
  }
  for(const row of rows){
    const {day}=row,counts=retro.get(day),items=row.tools??recorded.get(day);
    const kept=byTool?row.tools.reduce((s,t)=>s+t.kept,0):row.kept??0;
    const signals=byTool?row.tools.reduce((s,t)=>s+(t.keptActions??0),0):row.keptActions??0;
    let marked=stored.get(day);
    if(!marked&&day>=minuteDate(began)&&dateMinute(day)>=minute-retentionMinutes)
      marked=await ownerDay(db,day,minute,began,intervals.get(day));
    const subset=marked?.tools??{};
    const prior=marked?Math.min(kept,marked.prior):kept;
    let opens=0,actions=0,covered=0;
    const tally=items??Array.from(new Set([...Object.keys(subset),...(counts?.keys()??[])]),
      tool=>({tool,kept,keptActions:signals}));
    for(const item of tally){
      const live=subset[item.tool],old=counts?.get(item.tool);
      const exact=live?.opens??0,used=live?.actions??0;
      // Historic and marked periods are disjoint before launch. For later
      // registrations the browser may already have marked a matching visit.
      const add=(tagged,estimate)=>day<minuteDate(began)||old?.separate?
        tagged+(estimate??0):Math.max(tagged,estimate??0);
      const mine={opens:Math.min(item.kept,add(exact,old?.opens)),
        actions:Math.min(item.keptActions??0,add(used,old?.actions))};
      opens+=mine.opens;
      actions+=mine.actions;
      covered+=old?.covered??0;
      if(byTool)item.mine=mine;
    }
    row.mine={opens:Math.min(kept,opens),actions:Math.min(signals,actions),
      estimated:!!counts,uncovered:Math.max(0,prior-covered)};
  }
  return {body:{...result.body,mine:{current,retro:!!anyPast.results.length}}};
}
