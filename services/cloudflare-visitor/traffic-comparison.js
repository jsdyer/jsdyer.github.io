// An optional, owner-only comparison. Split off partial UTC days and query
// only their still-retained minutes. The full dates use permanent totals.
// Never combine the daily and minute copies of the same load.
async function trafficComparison(db,requested,nowMinute) {
  const http=await edgePeriod(db,requested,nowMinute);
  const start=http?.start??requested,end=http?.end??nowMinute;
  const day=1440,midnight=m=>Math.floor(m/day)*day;
  if(end<=start || end>nowMinute || start<requested)return null;
  const queries=[];
  function part(a,b,daily=false) {
    if(b<=a)return;
    if(!daily && a<nowMinute-2*day)throw Error('Minute coverage has expired');
    const unit=daily?'day':'minute',table=daily?'counts':'count_minutes';
    const bounds=unit+'>=?1 AND '+unit+'<?2';
    const value=m=>daily?new Date(m*60000).toISOString().slice(0,10):m;
    queries.push(db.prepare(`SELECT
      (SELECT coalesce(sum(total),0) FROM ${table} WHERE ${bounds} AND type='pageview') AS recorded,
      (SELECT coalesce(sum(views),0) FROM use_${unit}s WHERE ${bounds}) AS interactions,
      s.*,o.* FROM
      (SELECT coalesce(sum(measured),0) AS screened,coalesce(sum(total),0) AS clear
       FROM traffic_screened_${unit}s WHERE ${bounds}) s CROSS JOIN
      (SELECT coalesce(sum(measured),0) AS known,coalesce(sum(total),0) AS opens,
       coalesce(sum(reloads),0) AS reloads FROM traffic_open_${unit}s WHERE ${bounds}) o`)
      .bind(value(a),value(b)));
  }
  const left=Math.min(end,Math.ceil(start/day)*day),right=Math.max(left,midnight(end));
  part(start,left);
  part(left,right,true);
  part(right,end);
  const rows=await db.batch(queries);
  const sum=key=>rows.reduce((total,r)=>total+r.results[0][key],0);
  const recorded=sum('recorded'),screened=sum('screened'),clear=sum('clear');
  const known=sum('known'),opens=sum('opens'),reloads=sum('reloads'),interactions=sum('interactions');
  if(![recorded,screened,clear,known,opens,reloads,interactions].every(n=>Number.isSafeInteger(n)&&n>=0) ||
     screened>recorded||known>screened||clear>screened||opens+reloads>Math.min(known,clear))return null;
  const iso=m=>new Date(m*60000).toISOString();
  return {from:iso(start),through:iso(end),trimStart:start>requested,trimEnd:end<nowMinute,
    requests:http?.requests??null,sampled:http?.sampled??false,limited:http?.limited??false,
    recorded,screened,clear,automation:screened-clear,opens,reloads,interactions};
}
