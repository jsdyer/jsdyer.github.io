// Daily counts by fixed category, separate from visits. No request value
// other than an approved label is written to either table.
const requestDaySchema=`CREATE TABLE IF NOT EXISTS unusual_days (
  day TEXT NOT NULL,kind TEXT NOT NULL,views INTEGER NOT NULL,
  PRIMARY KEY(day,kind)) WITHOUT ROWID`;
const requestStartSchema='CREATE TABLE IF NOT EXISTS unusual_start (id INTEGER PRIMARY KEY, first_minute INTEGER NOT NULL)';
const requestKinds=new Set([...missingKinds.values(),...serviceKinds]);
async function recordUnusual(db,now,kind) {
  if(!requestKinds.has(kind))return;
  const minute=Math.floor(now.getTime()/minuteMs);
  await db.batch([db.prepare(unusualSchema),db.prepare(requestDaySchema),
    db.prepare('DELETE FROM unusual_minutes WHERE minute<?').bind(minute-retentionMinutes),
    db.prepare(`INSERT INTO unusual_minutes(minute,kind,views) VALUES(?,?,1)
      ON CONFLICT(minute,kind) DO UPDATE SET views=views+1`).bind(minute,kind),
    db.prepare(`INSERT INTO unusual_days(day,kind,views) VALUES(?,?,1)
      ON CONFLICT(day,kind) DO UPDATE SET views=views+1`).bind(dayOf(now),kind)]);
}

// Catch up once, while the oldest observations are still in the minute
// buffer. Reconcile overlapping live writes by taking the larger total.
// The start marker and import commit together. No historical reclassification.
async function requestHistory(db,minute,start=null,end=null) {
  const read=db.prepare('SELECT first_minute FROM unusual_start WHERE id=1');
  const daily=start===null?[]:[db.prepare(`SELECT day,kind,views FROM unusual_days
    WHERE day BETWEEN ? AND ? ORDER BY day DESC,views DESC,kind`).bind(start,end)];
  let results=await db.batch([db.prepare(requestDaySchema),db.prepare(requestStartSchema),read,...daily]);
  if(!results[2].results.length){
    const oldest=minute-retentionMinutes;
    results=await db.batch([db.prepare(unusualSchema),
      db.prepare(`INSERT INTO unusual_days(day,kind,views)
        SELECT date(minute*60,'unixepoch'),kind,sum(views) FROM unusual_minutes
        WHERE minute>=? AND kind IN (SELECT value FROM json_each(?))
        GROUP BY 1,2
        ON CONFLICT(day,kind) DO UPDATE SET views=MAX(unusual_days.views,excluded.views)`)
        .bind(oldest,JSON.stringify([...requestKinds])),
      db.prepare(`INSERT OR IGNORE INTO unusual_start(id,first_minute)
        SELECT 1,coalesce(min(minute),?) FROM unusual_minutes WHERE minute>=?`).bind(minute,oldest),
      read,...daily]);
  }
  if(!daily.length)return;
  const began=results.at(-2).results[0].first_minute;
  return {requestsBegan:new Date(began*minuteMs).toISOString(),
    requestDays:results.at(-1).results.filter(row=>requestKinds.has(row.kind))};
}
