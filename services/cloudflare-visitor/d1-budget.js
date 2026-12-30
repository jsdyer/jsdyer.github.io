// Private account-level limits. One row per UTC date, never keyed by visitor,
// tool or network. Keep a high-water mark for the day, including corrections
// arriving out of order, and never let an analytics outage clear protection.
const budgetSchema=`CREATE TABLE IF NOT EXISTS d1_budget_days(
  day TEXT PRIMARY KEY, checked INTEGER, rowsRead INTEGER, rowsWritten INTEGER,
  mode TEXT NOT NULL DEFAULT 'normal', lowAt INTEGER, reserveAt INTEGER,
  burstAt INTEGER, lastProbe INTEGER) WITHOUT ROWID`;
const budgetFields='day,checked,rowsRead,rowsWritten,mode,lowAt,reserveAt,burstAt';
const budgetModes={reads:5000000,writes:100000,low:90,reserve:97,lead:60,detail:12};
function d1Mode(sample,now){
  const start=Date.parse(dayOf(now)), at=Date.parse(sample?.end);
  if(sample?.start!==new Date(start).toISOString() || !Number.isFinite(at) ||
     at<start || at>=start+dayMs || Math.abs(now.getTime()-at)>2*minuteMs ||
     ![sample.rowsRead,sample.rowsWritten].every(n=>Number.isSafeInteger(n)&&n>=0))
    throw Error('D1 reading unavailable');
  const {reads,writes,reserve,low,lead}=budgetModes;
  const used=p=>sample.rowsRead>=reads*p/100||sample.rowsWritten>=writes*p/100;
  return used(reserve)?'reserve':used(low)&&start+dayMs-at>=lead*minuteMs?'low':'normal';
}
async function checkD1Budget(env,now,trigger='timer'){
  const db=env.DB,day=dayOf(now),ms=now.getTime();
  if(!env.ADMIN_METRICS?.d1Usage)return;
  if(trigger!=='timer'){
    const burst=trigger==='burst';
    // The global claim bounds extra checks across tools, workers and locations.
    // A failed probe leaves the previous valid reading and the retry delay intact.
    const claimed=await db.prepare(`INSERT INTO d1_budget_days(day,burstAt,lastProbe)
      VALUES(?,?,?) ON CONFLICT(day) DO UPDATE SET
      burstAt=coalesce(burstAt,excluded.burstAt),lastProbe=excluded.lastProbe
      WHERE lastProbe IS NULL OR lastProbe<=? OR (burstAt IS NULL AND excluded.burstAt IS NOT NULL) RETURNING day`)
      .bind(day,burst?ms:null,ms,ms-2*minuteMs).first();
    if(!claimed)return;
  }else await db.prepare(budgetSchema).run();
  const sample=await env.ADMIN_METRICS.d1Usage();
  const mode=d1Mode(sample,now), checked=Date.parse(sample.end);
  await db.prepare(`INSERT INTO d1_budget_days(day,checked,rowsRead,rowsWritten,mode,lowAt,reserveAt)
    VALUES(?,?,?,?,?,?,?) ON CONFLICT(day) DO UPDATE SET
      checked=max(coalesce(checked,0),excluded.checked),
      rowsRead=max(coalesce(rowsRead,0),excluded.rowsRead),
      rowsWritten=max(coalesce(rowsWritten,0),excluded.rowsWritten),
      mode=CASE WHEN mode='reserve' OR excluded.mode='reserve' THEN 'reserve'
                WHEN mode='low' OR excluded.mode='low' THEN 'low' ELSE 'normal' END,
      lowAt=coalesce(lowAt,excluded.lowAt), reserveAt=coalesce(reserveAt,excluded.reserveAt)`)
    .bind(day,checked,sample.rowsRead,sample.rowsWritten,mode,
      mode==='low'?checked:null,mode==='reserve'?checked:null).run();
}
async function d1BudgetReport(db,now){
  const today=dayOf(now);
  const {results:days}=await db.prepare('SELECT '+budgetFields+
    ' FROM d1_budget_days WHERE day<=? ORDER BY day DESC LIMIT 7').bind(today).all();
  return {body:{now:now.toISOString(),today,days}};
}
async function d1Status(db,now){
  return db.prepare('SELECT '+budgetFields+' FROM d1_budget_days WHERE day=?').bind(dayOf(now)).first();
}
// Fold two small primary-key lookups into the salt query required by the
// existing limiter. No extra D1 round trip, request counter or address map.
// Count only reports rejected by the open filter for the fast burst brake.
async function pageBudget(db,now,row,open){
  const minute=Math.floor(now.getTime()/minuteMs),day=dayOf(now);
  const count=open?'0':`coalesce((SELECT total-opened FROM count_minutes
    WHERE minute=? AND tool=? AND experiment=? AND variant='' AND type='pageview'),0)`;
  const query=`SELECT s.secret,b.mode,b.lastProbe,b.checked,b.rowsRead,b.rowsWritten,b.burstAt,${count} AS previous
    FROM (SELECT ? AS day) d LEFT JOIN salts s ON s.day=d.day
    LEFT JOIN d1_budget_days b ON b.day=d.day`;
  const found=await db.prepare(query).bind(...(open?[]:[minute,row.tool,row.experiment]),day).first();
  const burst=!open && found.previous>=budgetModes.detail;
  // Once either allowance reaches 75%, check on the next eligible report
  // after two minutes. There is no extra timer or query per visitor.
  const near=found.rowsRead>=budgetModes.reads*.75 || found.rowsWritten>=budgetModes.writes*.75;
  const due=now.getTime()-2*minuteMs;
  const check=burst && !found.burstAt || (found.lastProbe??0)<=due &&
    (burst || near && (found.checked??0)<=due);
  return {salt:found.secret, reduced:burst || found.mode==='low' || found.mode==='reserve',
    omit:!open && found.mode==='reserve',
    probe:check&&found.mode!=='reserve'?(burst?'burst':'pressure'):null};
}
