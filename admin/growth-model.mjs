// Daily owner reports. Keep calendar labels intact when Pacific dates change
// offset. An unreported date or a missing measure must never become a zero.
const ms=86400000;
const iso=t=>new Date(t).toISOString().slice(0,10);
const valid=s=>typeof s==='string' && /^\d{4}-\d\d-\d\d$/.test(s) && Number.isFinite(Date.parse(s)) && iso(Date.parse(s))===s;
const flag=b=>typeof b==='boolean';
const count=n=>Number.isSafeInteger(n) && n>=0;
function check(ok) {
  if(!ok)throw Error('Unexpected daily figures. Check the selected dates and try refreshing.');
}
function value(x) {
  check(x==null || count(x));
  return x??null;
}
function indexed(rows,from,through){
  check(Array.isArray(rows));
  const map=new Map();
  for(const row of rows){
    check(valid(row?.day) && row.day>=from && row.day<=through && !map.has(row.day));
    map.set(row.day,row);
  }
  return map;
}
function dates(data,query){
  check(valid(data?.from) && valid(data.through) && data.days===query.days &&
    count(query.days) && query.days>0 && query.days<=365 &&
    (!query.through || data.through===query.through));
  const start=Date.parse(data.from), diff=(Date.parse(data.through)-start)/ms;
  check(diff>=0 && diff<query.days);
  const byDay=indexed(data.rows,data.from,data.through);
  return Array.from({length:diff+1},(_,i)=>{
    const day=iso(start+i*ms);
    const row=byDay.get(day);
    if(row)check(!row.gap && flag(row.current) && (!row.current || day===data.through) && flag(row.partial));
    return row??{day,partial:true,current:false,gap:true};
  });
}

// Only the two additive counts outside bursts have a matching owner count.
// Keep the recorded source fields intact. Reject missing marks instead of
// passing a stale, unadjusted response off as a personal comparison.
export function withoutMine(row,mine,daily=true){
  check(count(mine?.opens) && mine.opens<=(row.kept??0) &&
    count(mine.actions) && mine.actions<=(row.keptActions??0));
  if(daily)check(flag(mine.estimated) && count(mine.uncovered) && mine.uncovered<=(row.kept??0));
  return {...row,mine,kept:row.kept==null?null:row.kept-mine.opens,
    keptActions:row.keptActions==null?null:row.keptActions-mine.actions};
}

export function ownerCounts(rows){
  const total=k=>rows.reduce((n,r)=>n+(r.mine?.[k]??0),0);
  return {opens:total('opens'),actions:total('actions'),uncovered:total('uncovered'),
    estimated:rows.some(r=>r.mine?.estimated)};
}

export const growthRules=['original','revised','distributed'];

// Distributed opens are already included in held. A day saved with an
// earlier rule has no distributed measure, even when its total held is zero.
export function distributedCount(rule,held,n){
  check(n==null || (rule==='distributed' && count(n) && count(held) && n<=held));
  return n??null;
}

export function shortBursts(row){
  if(row.held==null || (row.rule==='distributed' && row.distributed==null))return null;
  return row.held-(row.distributed??0);
}

export function growthDays(data,query){
  const hide=query.mine==='hide';
  if(hide)check(flag(data?.mine?.current));
  return dates(data,query).map(r=>{
    const {day,partial,current}=r;
    const row={day,partial,current,rule:growthRules.includes(r.rule)?r.rule:null};
    for(const key of ['opens','held','kept','actionIps','actionTools','actionSignals','keptActions','actionOpens'])row[key]=value(r[key]);
    row.distributed=distributedCount(row.rule,row.held,r.distributed);
    check(row.opens===null || row.kept===null || row.held===null || row.opens===row.kept+row.held);
    check(r.actionPartial==null || flag(r.actionPartial));
    row.actionPartial=r.actionPartial??true;
    return hide && !r.gap?withoutMine(row,r.mine):row;
  });
}

export const engines={google:'Google',duckduckgo:'DuckDuckGo',bing:'Bing',googleOther:'Other Google'};
function source(data) {
  if(data==null)return null;
  const {total,opens,actions}=data;
  check(count(total) && count(opens) && opens<=total && (actions==null || (count(actions) && actions<=opens)));
  return {total,opens,actions:actions??null};
}

// loadSearchHistory has already checked the full private export. Discard
// query and page rows. Google property totals are independent of either.
export function searchDays(data,query,history){
  const google=new Map(history?.days.map(d=>[d.date,d.site])??[]);
  const last=history?.days.at(-1)?.date;
  const rows=dates(data,query).map(r=>{
    const {day,partial,current}=r;
    const site=google.get(day);
    const row={day,partial,current,clicks:site?.[0]??null,impressions:site?.[1]??null,
      pending:Boolean(last && day>last)};
    for(const key of Object.keys(engines))row[key]=source(r[key]);
    return row;
  });
  // Existing domain buckets use UTC and may hide small counts. They belong
  // in a separate table, even if a date happens to have the same label.
  const legacy=[...indexed(data.legacy??[],data.from,data.through).values()]
    .map(r=>({day:r.day,google:value(r.google),duckduckgo:value(r.duckduckgo),bing:value(r.bing)}))
    .sort((a,b)=>b.day.localeCompare(a.day));
  return {rows,legacy,last};
}

export function incomplete(row,key){
  return row.current || row.partial || (key!=='kept' && row.actionPartial);
}

// Compare adjacent, equally sized periods ending on the last closed day.
// Dates with a different classifier, a gap or partial coverage break a run.
// Only opens are additive. Report daily averages for IPs and tool counts.
export function recentGrowth(rows,key){
  const closed=rows.filter(r=>!r.current), last=closed.at(-1);
  const run=[];
  for(let i=closed.length-1;i>=0 && run.length<14;i--){
    const r=closed[i];
    if(r.rule!==last.rule || incomplete(r,key) || !count(r[key]))break;
    run.unshift(r);
  }
  const size=run.length>=14?7:run.length>=4?2:run.length>=2?1:0;
  if(!size)return null;
  function period(days){
    const sum=days.reduce((n,r)=>n+r[key],0);
    return {start:days[0].day,end:days.at(-1).day,value:key==='kept'?sum:sum/size};
  }
  return {size,earlier:period(run.slice(-size*2,-size)),later:period(run.slice(-size))};
}

export function matchingGoogle(rows){
  const common=rows.filter(r=>!r.partial && !r.current && r.google && r.clicks!==null);
  const sum=fn=>common.reduce((a,r)=>a+fn(r),0);
  return common.length?{days:common.length,first:common[0].day,last:common.at(-1).day,
    total:sum(r=>r.google.total),opens:sum(r=>r.google.opens),clicks:sum(r=>r.clicks),
    actions:common.every(r=>r.google.actions!==null)?sum(r=>r.google.actions):null}:null;
}

// Referral actions use the arrival's Pacific date. The UTC growth series
// counts by action time and cannot supply missing referral actions.
export function searchEngagement(rows){
  const keys=['google','duckduckgo','bing'];
  const shared=rows.filter(r=>keys.every(k=>r[k]));
  if(!shared.length)return null;
  const complete=shared.filter(r=>!r.current && !r.partial);
  const provisional=!complete.length;
  const days=provisional?shared:complete;
  const sources=keys.map(key=>{
    const sum=field=>days.reduce((n,r)=>n+r[key][field],0);
    const opens=sum('opens');
    const actions=days.every(r=>r[key].actions!=null)?sum('actions'):null;
    return {key,total:sum('total'),opens,actions,
      rate:!provisional && opens && actions!=null?actions/opens:null};
  });
  return {days:days.length,start:days[0].day,end:days.at(-1).day,provisional,sources};
}
