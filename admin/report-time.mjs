// Both panels read the same scheduled workflow, with separate publication times.
export function elapsed(at,now=Date.now()) {
  const minutes=Math.max(0,Math.floor((now-Date.parse(at))/60000));
  if(minutes<60)return minutes===1?'1 minute':minutes+' minutes';
  const hours=Math.floor(minutes/60);
  if(hours>=24)return Math.floor(hours/24)+'d '+hours%24+'h';
  return hours+'h '+minutes%60+'m';
}

export function sampleDetail(row) {
  const status=row.status==null?'No HTTP response':'HTTP '+row.status;
  return [status,row.detail===status?'':row.detail].filter(Boolean).join(' · ');
}
