// The public grid covers only closed UTC dates. It carries no per-hour
// address, family, tool, country or URL split. The parent feed owns the delay.
const gridCount=n=>Number.isSafeInteger(n)&&n>=0;
const gridSafe=n=>gridCount(n)&&(n===0||n>=10);
const gridCheck=ok=>{if(!ok)throw Error('Invalid hourly activity');};
const gridSum=values=>values.reduce((a,b)=>{gridCheck(gridCount(b)&&gridCount(a+b));return a+b;},0);
const gridOwn='CoolCode checks';
const gridEpoch='2027-01-02';

function publicFamilies(bots){
  const known=gridSum(bots.map(b=>b.requests));
  const knownBytes=gridSum(bots.map(b=>b.bytes));
  const own=bots.find(b=>b.family===gridOwn);
  return {known,knownBytes,checkTotal:own?.requests??null,checkBytes:own?.bytes??null};
}

// Values suppressed in the public family table still contribute to the
// classified aggregate. A total or complementary hours must not reveal a
// residual of one to nine requests. Handle unclassified requests too.
function gridMargin(t,n,p,shown,part){
  return gridSafe(t-shown)&&gridSafe(part)&&gridSafe(shown-part)&&
    gridSafe(Math.abs(p-part))&&gridSafe(t-p-(shown-part))&&
    (n===null?shown<t:gridSafe(n-part)&&gridSafe(t-n-(shown-part)));
}

function cells(values){
  gridCheck(Array.isArray(values)&&values.length===24);
  return Array.from(values,v=>{gridCheck(v===null||gridSafe(v));return v;});
}

// Rebuild from an allowlist at the delayed public boundary. Compare each
// margin with the totals already available through the daily report.
export function checkedTimeGrid(grid,packet){
  const {version,sampled,total,bytes,namedTotal,namedBytes,checkTotal,checkBytes}=grid;
  const f=publicFamilies(packet.bots);
  gridCheck(version===1&&typeof sampled==='boolean'&&sampled===packet.sampled&&packet.partial===false&&
    gridSafe(total)&&gridCount(bytes)&&bytes>=f.knownBytes&&gridSafe(total-f.known)&&
    checkTotal===f.checkTotal&&checkBytes===f.checkBytes&&
    (checkTotal===null||gridSafe(checkTotal)&&gridCount(checkBytes)));
  if(namedTotal===null)gridCheck(namedBytes===null);
  else gridCheck(gridSafe(namedTotal)&&gridSafe(total-namedTotal)&&gridSafe(namedTotal-f.known)&&
    gridCount(namedBytes)&&namedBytes>=f.knownBytes&&namedBytes<=bytes&&
    (namedTotal!==f.known||namedBytes===f.knownBytes)&&(namedTotal!==total||namedBytes===bytes));
  const requests=cells(grid.requests),named=cells(grid.named);
  const checks=grid.checks===null?null:cells(grid.checks);
  gridCheck(!checks||(packet.day>=gridEpoch&&checkTotal!==null));
  let shown=0,paired=0,part=0,pairedNamed=0,own=0;
  for(let i=0;i<24;i++){
    const t=requests[i],n=named[i],c=checks?.[i]??null;
    if(t!==null)shown+=t;
    if(n!==null){
      gridCheck(t!==null&&gridSafe(t-n));
      paired+=t;part+=n;
    }
    if(c!==null){
      gridCheck(n!==null&&gridSafe(n-c));
      pairedNamed+=n;own+=c;
    }
  }
  gridCheck(gridSafe(total-shown)&&(requests.includes(null)||shown===total)&&
    gridMargin(total,namedTotal,f.known,paired,part)&&
    (named.includes(null)||namedTotal===part));
  if(checks)gridCheck(gridSafe(checkTotal-own)&&(checks.includes(null)||own===checkTotal)&&
    gridSafe(Math.abs((f.known-checkTotal)-(pairedNamed-own)))&&
    (namedTotal===null||gridSafe((namedTotal-checkTotal)-(pairedNamed-own))));
  return {version,sampled,total,bytes,namedTotal,namedBytes,checkTotal,checkBytes,requests,named,checks};
}

function buildTimeGrid(r){
  const start=Date.parse(r.day+'T00:00Z');
  gridCheck(Number.isFinite(start)&&r.from===new Date(start).toISOString()&&
    r.until===new Date(start+86400000).toISOString()&&r.partial===false&&!r.limited&&
    typeof r.sampled==='boolean'&&Array.isArray(r.hours)&&r.hours.length===24);
  const rows=[...r.hours].sort((a,b)=>Number(a.hour)-Number(b.hour));
  // Empty source windows create an explicit hour with requests=0 and
  // no other fields. An absent hour never becomes a recorded zero.
  const hours=rows.map((h,i)=>{
    const t=h.requests,n=h.crawlers??(t===0?0:null),b=h.bytes??(t===0?0:null);
    gridCheck(h.hour===String(i).padStart(2,'0')&&gridCount(t)&&gridCount(n)&&
      n<=t&&gridCount(b)&&(t>0||b===0));
    return {i,t,n,b,c:h.checks??0};
  });
  const {requests:total,bytes,crawlers:n,sampled}=r;
  const nb=gridSum(r.bots.map(b=>b.bytes));
  gridCheck(total===gridSum(hours.map(h=>h.t))&&n===gridSum(hours.map(h=>h.n))&&
    bytes===gridSum(hours.map(h=>h.b))&&n===gridSum(r.bots.map(b=>b.requests))&&nb<=bytes);
  const bots=r.bots.filter(b=>b.requests>=10);
  const {known,checkTotal,checkBytes}=publicFamilies(bots);
  gridCheck(gridSafe(total)&&gridSafe(total-known));
  const disclose=gridSafe(n)&&gridSafe(total-n)&&gridSafe(n-known);
  const namedTotal=disclose?n:null,namedBytes=disclose?nb:null;
  const requests=Array(24).fill(null),named=Array(24).fill(null);
  const checks=r.day>=gridEpoch&&checkTotal!==null&&hours.every(h=>gridCount(h.c)&&h.c<=h.n)&&
    gridSum(hours.map(h=>h.c))===checkTotal ? Array(24).fill(null):null;
  // Keep the largest safe cells first. Never fill a missing check series
  // retrospectively from a day total. The two partitions have to agree.
  let shown=0,paired=0,part=0,pairedNamed=0,own=0;
  for(const {i,t,n:labelled,c} of hours.sort((a,b)=>b.t-a.t)){
    if(!gridSafe(t)||!gridSafe(total-shown-t))continue;
    requests[i]=t;shown+=t;
    if(!gridSafe(labelled)||!gridSafe(t-labelled)||
      !gridMargin(total,n,known,paired+t,part+labelled)||
      !gridMargin(total,namedTotal,known,paired+t,part+labelled))continue;
    named[i]=labelled;paired+=t;part+=labelled;
    if(!checks||!gridSafe(c)||!gridSafe(labelled-c)||!gridSafe(checkTotal-own-c))continue;
    const other=pairedNamed-own+labelled-c;
    if(!gridSafe(Math.abs(known-checkTotal-other))||!gridSafe(n-checkTotal-other))continue;
    checks[i]=c;pairedNamed+=labelled;own+=c;
  }
  return checkedTimeGrid({version:1,sampled,total,bytes,namedTotal,namedBytes,checkTotal,
    checkBytes,requests,named,checks},{day:r.day,partial:false,sampled,bots});
}

export function releaseTimeGrid(report){
  // A damaged optional measurement cannot interrupt the daily archive.
  try{return buildTimeGrid(report);}catch{return undefined;}
}

// Operator-only, one date at a time. Do not invoke from a public handler.
// Existing projections are immutable. A race leaves the newer record intact.
export async function backfillTimeGrid(db,day){
  const row=await db.prepare(`SELECT d.packed,d.published,t.runs FROM edge_days d
    JOIN edge_trails t ON t.day=d.day WHERE d.day=? AND d.published IS NOT NULL
    AND d.limited=0 AND t.runs IS NOT NULL`).bind(day).first();
  if(!row)return 'unavailable';
  const saved=JSON.parse(row.runs),packet=JSON.parse(row.published);
  gridCheck(saved.day===day&&packet.day===day);
  if(saved.timeGrid){checkedTimeGrid(saved.timeGrid,packet);return 'existing';}
  const compressed=Uint8Array.from(atob(row.packed),c=>c.charCodeAt(0));
  const stream=new Response(compressed).body.pipeThrough(new DecompressionStream('gzip'));
  const report=await new Response(stream).json();
  gridCheck(report.day===day);
  const panel=releaseTimeGrid(report);
  if(!panel)return 'unavailable';
  const text=JSON.stringify(checkedTimeGrid(panel,packet));
  const result=await db.prepare(`UPDATE edge_trails SET runs=json_set(runs,'$.timeGrid',json(?))
    WHERE day=? AND runs=? AND json_type(runs,'$.timeGrid') IS NULL
    AND EXISTS(SELECT 1 FROM edge_days WHERE day=? AND published=? AND packed=?)`)
    .bind(text,day,row.runs,day,row.published,row.packed).run();
  return (result.meta?.changes??result.changes)===1?'saved':'retry';
}
