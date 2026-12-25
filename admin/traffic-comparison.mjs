const fmt=n=>n.toLocaleString('en-CA');
const minute=s=>s.slice(0,16).replace('T',' ');
export function compareTraffic(parent,row) {
  if(!row)return;
  const add=(target,tag,text,cls)=>{
    const node=document.createElement(tag);
    if(cls)node.className=cls;
    if(text)node.textContent=text;
    target.append(node);
    return node;
  };
  const box=add(parent,'section',null,'traffic-comparison');
  const head=add(box,'div',null,'tc-head');
  add(head,'h4','Traffic at a glance');
  add(head,'span',minute(row.from)+' – '+minute(row.through)+' UTC');
  const values=add(box,'dl',null,'tc-values');
  const fields=[
    ['HTTP requests',row.requests,'Pages, files and errors'],
    ['All recorded views',row.recorded,'Browser reports, bots included'],
    ['Filtered pageviews',row.clear,'No detected automation'],
    ['Filtered opens',row.opens,'Also excludes reloads and unknown navigation'],
    ['First interactions',row.interactions,'First press or tap on an eligible tool open']
  ];
  fields.forEach(([label,value,note],i)=>{
    const cell=add(values,'div');
    add(cell,'dt',label);
    add(cell,'dd',value===null?'—':(i===0&&row.sampled?'≈':'')+fmt(value));
    add(cell,'dd',note,'tc-note');
  });
  const chips=add(box,'div',null,'tc-foot');
  add(chips,'strong',fmt(row.automation)+' flagged as automation');
  add(chips,'strong',fmt(row.reloads)+(row.reloads===1?' unflagged refresh':' unflagged refreshes'));
  add(chips,'a','Inspect HTTP requests →').href='#edge-requests';
  const notes=[];
  if(row.requests===null)notes.push('No matching HTTP reading yet. The browser figures cover the dates above.');
  else if(row.trimStart||row.trimEnd)notes.push('All five use the shared time shown above. Cloudflare reports arrive later and some periods have only hourly totals. The filtered report below uses the full selection.');
  else notes.push('All five cover the same period. The traffic filter changes the report below.');
  if(row.screened<row.recorded)notes.push(fmt(row.recorded-row.screened)+' with no screening result.');
  if(row.limited)notes.push('Some HTTP readings came from the backup source.');
  add(box,'p',notes.join(' '),'tc-help');
  const details=add(box,'details');
  add(details,'summary','Why do these numbers differ?');
  add(details,'p','One page can request many files. A crawler may download them without sending a browser report. Requests and pageviews overlap, so subtracting them cannot measure bots. An approximate sign means Cloudflare sampled requests.');
  add(details,'p','The three browser counts overlap. Automation includes flagged reloads and flagged reports with unknown navigation. Refreshes include only unflagged reloads. A first interaction counts at the time of the action, within 30 minutes of a tool opening. A swipe or Tab press can count. None of these counts identifies people.');
  add(details,'p','The end time is exclusive. A dash means no comparable HTTP interval is available. Older dates may predate some browser measurements.');
}
