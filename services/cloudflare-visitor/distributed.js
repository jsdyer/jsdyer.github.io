// A second pass over the *same* eligible minute buckets as the short-burst
// check. No per-request storage or outside lookup. A single popular link,
// missing network data or an ordinary group behind one NAT cannot qualify.
function distributedWindows(review,inputs,actions){
  const protectedMinutes=new Map(), groups=new Map();
  function protect(tool,minute){
    if(!protectedMinutes.has(tool))protectedMinutes.set(tool,new Set());
    for(let m=minute-3;m<=minute+3;m++)protectedMinutes.get(tool).add(m);
  }
  for(const {tool,timeline} of inputs)for(const [at,n] of Object.entries(JSON.parse(timeline)))
    if(n>0)protect(tool,Number(at));
  for(const {tool,minute} of actions)protect(tool,minute);
  for(const [tool,record] of review){
    if(record.kept<10)continue;
    for(const [minute,row] of record.times){
      if(record.skip.has(minute)||!row.browser||['Unknown','Other'].includes(row.browser)||
          !row.networks.size||protectedMinutes.get(tool)?.has(minute))continue;
      const id=minuteDate(minute)+'|'+row.browser;
      if(!groups.has(id))groups.set(id,[]);
      groups.get(id).push({minute,tool,row});
    }
  }
  function classify(rows){
    if(rows.length<24)return;
    const tools=new Map();
    for(const {tool,row} of rows){
      if(!tools.has(tool))tools.set(tool,{n:0,minutes:0,asns:new Set()});
      const item=tools.get(tool);
      item.n+=row.n;item.minutes++;
      for(const id of row.networks)item.asns.add(id);
    }
    for(const [key,r] of tools)if(r.n<10||r.minutes<8||r.asns.size<8)tools.delete(key);
    if(tools.size<3||[...tools.values()].filter(x=>x.n>=20).length<2)return;
    const candidates=rows.filter(r=>tools.has(r.tool));
    const networks=new Set();
    for(const item of tools.values())for(const id of item.asns)networks.add(id);
    if(networks.size<30||candidates.at(-1).minute-candidates[0].minute<20||
       candidates.reduce((n,r)=>n+r.row.n,0)<60)return;
    for(const {minute,tool,row} of candidates){
      const item=review.get(tool);
      item.skip.add(minute);
      item.distributed.add(minute);
      item.held+=row.n;
      item.kept-=row.n;
    }
  }
  for(const rows of groups.values()){
    rows.sort((a,b)=>a.minute-b.minute);
    let start=0;
    for(let i=1;i<=rows.length;i++)if(i===rows.length||rows[i].minute-rows[i-1].minute>8){
      classify(rows.slice(start,i));
      start=i;
    }
  }
}
async function reviewDistributed(db,review,press,start,end){
  // On quiet windows, avoid even the range scan of the action counter.
  const possible=[...review.values()].filter(x=>x.kept>=10);
  if(possible.length<3||possible.reduce((n,r)=>n+r.kept,0)<60)return;
  const {results}=await db.prepare(`SELECT minute,tool FROM action_reach_minutes
    WHERE minute>=? AND minute<? AND measured>0`).bind(start,end).all();
  distributedWindows(review,press,results);
}

// Only aggregate case facts survive. No IP estimates per tool, offsets,
// network IDs, user agents, paths, request IDs or individual timestamps.
function distributedCase(review,day){
  const tools=[],bins=new Map(),asns=new Set(),browsers=new Set();
  let opens=0,first=Infinity,last=0;
  for(const [tool,r] of review){
    let n=0;
    for(const at of r.distributed){
      if(minuteDate(at)!==day)continue;
      const row=r.times.get(at),slot=at-at%15;
      bins.set(slot,(bins.get(slot)||0)+row.n);
      n+=row.n;opens+=row.n;
      first=Math.min(first,at);last=Math.max(last,at);
      for(const id of row.networks)asns.add(id);
      browsers.add(row.browser);
    }
    if(n&&known.has(tool))tools.push({tool,opens:n});
    else if(n)throw Error('Unknown case tool');
  }
  if(!opens)return null;
  return {day,first,last,opens,networks:asns.size,browser:browsers.size===1?[...browsers][0]:'Multiple',
    tools:tools.sort((a,b)=>b.opens-a.opens||a.tool.localeCompare(b.tool)),
    timeline:[...bins].sort((a,b)=>a[0]-b[0])};
}

const distributedSchema=`CREATE TABLE IF NOT EXISTS distributed_reviews(
  day TEXT PRIMARY KEY, checked INTEGER NOT NULL, sealed INTEGER NOT NULL,
  report TEXT NOT NULL, evidence TEXT, overlay INTEGER NOT NULL
) WITHOUT ROWID`;
function saveDistributed(db,minute,summary,file,sealed,overlay=false){
  // One replaceable checkpoint per date. Old or concurrent runs cannot
  // change a sealed date. Only the aggregate projection can be published.
  return db.prepare(`INSERT INTO distributed_reviews(day,checked,sealed,report,evidence,overlay)
    VALUES(?,?,?,?,?,?) ON CONFLICT(day) DO UPDATE SET checked=excluded.checked,
    sealed=excluded.sealed,report=excluded.report,evidence=excluded.evidence,overlay=excluded.overlay
    WHERE sealed=0 AND (excluded.sealed=1 OR checked<excluded.checked)`)
    .bind(summary.day,minute,Number(sealed),JSON.stringify(summary),
      file?JSON.stringify(file):null,Number(overlay));
}

// Applying a second-pass deduction never modifies an old archive or the
// original totals. A qualifying window cannot contain an action or a short
// burst in any of its withheld tool minutes.
function overlayDistributed(row,file,byTool){
  if(row.rule!=='revised'||row.partial)return row;
  if(byTool){
    const withheld=new Map((file?.tools??[]).map(r=>[r.tool,r.opens]));
    const tools=row.tools.map(r=>{
      const n=Number(withheld.get(r.tool)??0);
      return {...r,distributed:n,kept:r.kept-n,held:r.held+n};
    });
    if(tools.some(r=>r.kept<0)||tools.reduce((n,r)=>n+r.distributed,0)!==(file?.opens??0))return row;
    return {...row,rule:'distributed',tools};
  }
  const n=file?.opens??0;
  if(row.kept==null||row.kept<n)return row;
  return {...row,rule:'distributed',distributed:n,kept:row.kept-n,held:row.held+n};
}

async function checkpointDistributed(db,minute,secret){
  const today=minuteDate(minute),yesterday=minuteDate(minute-minutesPerDay);
  const [,status,previous,live,,,snapshot]=await db.batch([
    db.prepare(budgetSchema),
    db.prepare('SELECT mode FROM d1_budget_days WHERE day=?').bind(today),
    db.prepare(`SELECT g.summary,t.summary AS tools FROM growth_history g
      JOIN growth_tool_history t USING(day) LEFT JOIN distributed_reviews d USING(day)
      WHERE g.day=? AND coalesce(d.sealed,0)=0`).bind(yesterday),
    db.prepare('SELECT checked FROM distributed_reviews WHERE day=?').bind(today),
    db.prepare(counterDaysSchema),db.prepare(counterSnapshotSchema),
    db.prepare('SELECT checked FROM counter_snapshot WHERE id=1')]);
  const prior=previous.results[0];
  if(prior&&minute%minutesPerDay>=3){
    // Only a complete date with its midnight context still available can
    // be replayed. Reconcile each tool before accepting the saved overlay.
    const old=JSON.parse(prior.summary),tools=JSON.parse(prior.tools);
    const start=dateMinute(yesterday);
    if(!old.partial&&old.rule==='revised'&&tools.rule==='revised'&&start-4>=minute-retentionMinutes){
      const {review,rows}=await reviewInterval(db,start-4,start+minutesPerDay+2);
      const counts=new Map();
      for(const r of rows){
        if(r.minute<start||r.minute>=start+minutesPerDay||!review.has(r.tool))continue;
        const pair=counts.get(r.tool)??{n:0,short:0};
        pair.n+=r.views;
        const rec=review.get(r.tool);
        if(rec.skip.has(r.minute)&&!rec.distributed.has(r.minute))pair.short+=r.views;
        counts.set(r.tool,pair);
      }
      const matches=tools.tools.every(r=>r.opens===(counts.get(r.tool)?.n??0)&&
        r.held===(counts.get(r.tool)?.short??0));
      if(matches&&[...counts.values()].reduce((n,r)=>n+r.n,0)===old.opens){
        const file=distributedCase(review,yesterday);
        await saveDistributed(db,minute,overlayDistributed(old,file,false),file,true,true).run();
      }
    }
  }
  // Review local SQLite each quarter hour. Keep D1's hourly budget and
  // normal midnight closure even when provisional scans are suspended.
  const interval=db.vps?15:60;
  if((!db.vps && ['low','reserve'].includes(status.results[0]?.mode))||minute%minutesPerDay<3||
     [live,snapshot].every(r=>Math.floor((r.results[0]?.checked??-1)/interval)===Math.floor(minute/interval)))return;
  const start=await db.prepare(`SELECT (SELECT min(first_minute) FROM open_start) AS open,
    (SELECT min(first_minute) FROM action_reach_start) AS action`).first();
  if(start?.open==null)return;
  const {summary,file,counterInput}=await growthDay(db,today,minute,secret,start,null,null,true);
  if(!summary.partial){
    await saveDistributed(db,minute,summary,file,false).run();
    await publishCounter(db,minute,summary,counterInput);
  }
}

function releasedDistributedCase(row){
  const {opens,networks,day}=row;
  if(!Number.isSafeInteger(opens)||!Number.isSafeInteger(networks)||opens<60||networks<30||
     networks>opens||!validEdgeDay(day))throw Error('Invalid distributed counts');
  const tools=[];
  const seen=new Set(),bins=new Array(24).fill(0);
  let total=0;
  for(const item of row.tools){
    const {tool,opens:n}=item;
    if(seen.has(tool)||!Number.isSafeInteger(n)||n<1)throw Error('Invalid distributed tools');
    seen.add(tool);total+=n;
    if(n>=10&&!reachExcluded.has(tool)&&tool!=='robotwatch'&&
       tool.length<=80&&/^[a-z0-9]+(?:-[a-z0-9]+)*$/.test(tool))tools.push({tool,opens:n});
  }
  if(total!==opens)throw Error('Incomplete distributed tools');
  const remainder=opens-tools.reduce((n,r)=>n+r.opens,0);
  if(remainder>0&&remainder<10)tools.pop();
  for(const [at,n] of row.timeline){
    if(!Number.isSafeInteger(at)||minuteDate(at)!==day||at%15||!Number.isSafeInteger(n)||n<1)
      throw Error('Invalid distributed times');
    bins[Math.floor((at%minutesPerDay)/60)]+=n;
  }
  if(bins.reduce((n,x)=>n+x,0)!==opens)throw Error('Incomplete distributed times');
  // Prevent differencing a single small bin against the daily total.
  let hidden=0;
  for(let i=0;i<24;i++)if(bins[i]>0&&bins[i]<10){hidden+=bins[i];bins[i]=null;}
  if(hidden&&hidden<10){
    const smallest=Math.min(...bins.filter(n=>n>0));
    bins[bins.indexOf(smallest)]=null;
  }
  return {day,opens,networks,tools,bins};
}
async function distributedFeed(db){
  const cutoff=dayOf(new Date(Date.now()-2*dayMs));
  const {results}=await db.prepare(`SELECT day,evidence FROM distributed_reviews
    WHERE day<=? AND sealed=1 AND evidence IS NOT NULL ORDER BY day DESC LIMIT 366`).bind(cutoff).all();
  const cases=results.map(r=>{
    const data=JSON.parse(r.evidence);
    if(data.day!==r.day||data.day>cutoff)throw Error('Invalid release date');
    return releasedDistributedCase(data);
  });
  return {body:{version:1,cases},headers:{'Cache-Control':'public, max-age=1800'}};
}
