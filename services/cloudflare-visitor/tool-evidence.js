// Persist low-volume claims as well as bursts. Day-level reports never need
// to join visits, identify a tab or reconstruct people from address estimates.
const toolCrawlerSchema=`CREATE TABLE IF NOT EXISTS crawler_tool_days(
  day TEXT NOT NULL,tool TEXT NOT NULL,family TEXT NOT NULL,status TEXT NOT NULL,
  views INTEGER NOT NULL,PRIMARY KEY(day,tool,family,status)) WITHOUT ROWID`;
const toolCrawlerStart='CREATE TABLE IF NOT EXISTS crawler_tool_start(id INTEGER PRIMARY KEY,first_minute INTEGER NOT NULL)';
const crawlerNames=JSON.stringify(crawlerFamilies.map(([name])=>name));
const minuteClaims=`
  SELECT minute,tool,family,status,views FROM crawler_minutes
    WHERE minute>=?1 AND minute<?2 AND tool<>'site'
  UNION ALL
  SELECT minute,tool,replace(reason,'Verified bot · ','') AS family,'unchecked' AS status,views
    FROM detail_minutes WHERE minute>=?1 AND minute<?2 AND tool<>'site'
    AND minute<coalesce((SELECT min(first_minute) FROM crawler_start),?2)
    AND replace(reason,'Verified bot · ','') IN (SELECT value FROM json_each(?3))`;

// Run after deployment to preserve any remaining pre-upgrade minutes. This
// also repairs an overlap during rollout. Never add a minute to a daily row
// twice, or replace a full date with the tail still in the rolling buffer.
async function preserveToolClaims(db,minute) {
  // Later claims are written in the same transaction as the view. The
  // one-time import can be repeated safely if a deployment is interrupted.
  const [,state]=await db.batch([db.prepare('CREATE TABLE IF NOT EXISTS crawler_history_import(id INTEGER PRIMARY KEY,completed INTEGER NOT NULL)'),
    db.prepare('SELECT completed FROM crawler_history_import WHERE id=1')]);
  if(state.results.length)return;
  const from=minute-retentionMinutes;
  await db.batch([db.prepare(toolCrawlerSchema),db.prepare(toolCrawlerStart),
    db.prepare(crawlerSchema[0]),db.prepare(crawlerSchema[2]),
    db.prepare(`INSERT INTO crawler_tool_days(day,tool,family,status,views)
      SELECT date(minute*60,'unixepoch'),tool,family,status,sum(views) FROM (${minuteClaims})
      WHERE date(minute*60,'unixepoch') < ?4
      GROUP BY 1,2,3,4
      ON CONFLICT(day,tool,family,status) DO UPDATE SET views=excluded.views
      WHERE excluded.views>crawler_tool_days.views`).bind(from,minute+1,crawlerNames,compactCounterDay),
    db.prepare(`INSERT INTO crawler_tool_start(id,first_minute)
      SELECT 1,max(?,first_minute) FROM detail_start WHERE id=1
      ON CONFLICT(id) DO UPDATE SET first_minute=min(excluded.first_minute,first_minute)`).bind(from),
    db.prepare('INSERT OR IGNORE INTO crawler_history_import(id,completed) VALUES(1,?)').bind(minute)]);
}
function toolClaimsQuery(db,start,end,rolling) {
  const source=rolling?`SELECT date(minute*60,'unixepoch') AS day,tool,family,status,views FROM (${minuteClaims})`:
    `SELECT day,tool,family,status,views FROM crawler_tool_days WHERE day BETWEEN ?1 AND ?2
     UNION ALL SELECT day,tool,family,status,views FROM crawler_rollups
     WHERE day BETWEEN ?1 AND ?2 AND tool<>'site'`;
  return db.prepare(`SELECT tool,family,status,sum(views) AS views,count(DISTINCT day) AS days
    FROM (${source}) GROUP BY tool,family,status ORDER BY views DESC,tool,family,status`)
    .bind(start,end,...(rolling?[crawlerNames]:[]));
}

// Use the same inclusive date or half-open UTC minute window as /admin/stats.
// Aggregate each stream separately to prevent multiplication on joins.
function evidenceQuery(db,start,end,rolling) {
  const units=rolling?'minutes':'days';
  const bucket=rolling?"date(minute*60,'unixepoch')":'day';
  const scope=rolling?'minute>=?1 AND minute<?2': 'day BETWEEN ?1 AND ?2';
  const where=" WHERE tool<>'site' AND "+scope;
  return db.prepare(`WITH totals(tool,recorded,screened,flagged,known,opens,reloads,interactions,activeDays,busiestDay) AS (
    SELECT tool,sum(total),0,0,0,0,0,0,0,0 FROM ${rolling?'count_minutes':'counts'}${where} AND type='pageview' GROUP BY tool
    UNION ALL SELECT tool,0,sum(measured),sum(measured-total),0,0,0,0,0,0
      FROM traffic_screened_${units}${where} GROUP BY tool
    UNION ALL SELECT tool,0,0,0,sum(measured),sum(total),sum(reloads),0,
      sum(CASE WHEN total>0 THEN 1 ELSE 0 END),max(total)
      FROM (SELECT tool,sum(measured) measured,sum(total) total,sum(reloads) reloads
            FROM traffic_open_${units}${where} GROUP BY tool,${bucket}) GROUP BY tool
    UNION ALL SELECT tool,0,0,0,0,0,0,sum(views),0,0 FROM use_${units}${where} GROUP BY tool
  ) SELECT tool,sum(recorded) AS recorded,sum(screened) AS screened,sum(flagged) AS flagged,
      sum(known) AS known,sum(opens) AS opens,sum(reloads) AS reloads,
      sum(interactions) AS interactions,sum(activeDays) AS activeDays,max(busiestDay) AS busiestDay
    FROM totals GROUP BY tool ORDER BY opens DESC,recorded DESC,tool`).bind(start,end);
}

async function toolEvidence(db,start,end,rolling) {
  const rows=await db.batch([db.prepare(combinedCrawlerSchema),db.prepare(toolCrawlerSchema),db.prepare(toolCrawlerStart),
    db.prepare('SELECT first_minute FROM crawler_tool_start WHERE id=1'),
    toolClaimsQuery(db,start,end,rolling),evidenceQuery(db,start,end,rolling)]);
  const began=rows[3].results[0]?.first_minute;
  return {crawlerToolsBegan:Number.isSafeInteger(began)?new Date(began*minuteMs).toISOString():null,
    crawlerTools:rows[4].results,toolEvidence:rows[5].results};
}
