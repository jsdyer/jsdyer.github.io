// Browser-day and tab markers are independent. Only a UTC day and fixed
// numeric counters survive. The router checks eligibility before calling.
const visitGroups=['google','googleOther','duckduckgo','bing','other'];
const visitColumns=['first_seen','return_seen',...visitGroups.flatMap(g=>[g+'_starts',g+'_seconds'])];
const visitDaySchema=`CREATE TABLE IF NOT EXISTS visit_days(
  day TEXT PRIMARY KEY,${visitColumns.map(c=>c+' INTEGER NOT NULL').join(',')}) WITHOUT ROWID`;
const visitDayUpsert=`INSERT INTO visit_days(day,${visitColumns.join(',')})
  VALUES(?,${visitColumns.map(()=>'?').join(',')})
  ON CONFLICT(day) DO UPDATE SET ${visitColumns.map(c=>c+'='+c+'+excluded.'+c).join(',')}`;

async function recordVisitDay(db,input,now){
  const first=input.visitDay==='first',returning=input.visitDay==='return';
  const start=input.journey==='start';
  const second=input.journey==='second' && visitGroups.includes(input.journeySource);
  if(!first&&!returning&&!start&&!second)return;
  const source=second?input.journeySource:
    visitGroups.includes(input.searchSource)&&searchSources.get(input.searchSource)?.includes(input.via)
      ?input.searchSource:'other';
  const counts=visitGroups.flatMap(g=>[Number(start&&g===source),Number(second&&g===source)]);
  await db.batch([db.prepare(visitDaySchema),
    db.prepare(visitDayUpsert).bind(dayOf(now),Number(first),Number(returning),...counts)]);
}

async function visitDaysReport(db,now){
  const today=dayOf(now),from=dayOf(new Date(now.getTime()-29*dayMs));
  const result=await db.batch([db.prepare(visitDaySchema),db.prepare(budgetSchema),
    db.prepare(`SELECT v.*, (b.lowAt IS NOT NULL OR b.reserveAt IS NOT NULL) AS limited
      FROM visit_days v LEFT JOIN d1_budget_days b ON b.day=v.day
      WHERE v.day BETWEEN ? AND ? ORDER BY v.day DESC LIMIT 30`).bind(from,today)]);
  // A second tool may open after midnight. Keep its actual UTC date and
  // never cap seconds to starts or infer a conversion rate from these counts.
  const days=result[2].results.map(row=>{
    let starts=0,seconds=0;
    const sources=Object.fromEntries(visitGroups.map(g=>{
      const totals={starts:row[g+'_starts'],seconds:row[g+'_seconds']};
      starts+=totals.starts;
      seconds+=totals.seconds;
      return [g,totals];
    }));
    return {day:row.day,first:row.first_seen,returning:row.return_seen,starts,seconds,
      sources,limited:Boolean(row.limited)};
  });
  return {body:{today,days}};
}
