// A distinct automated-check label can predate per-job classification.
// Never infer a job from a path or move old headless browsers into our total.
export const ownLabel='CoolCode checks';
export const cacheFiles=[
  ['/carecompass/data/latest.json','Care Compass'],
  ['/govtrackercensus/data/current.json','Gov Tracker Census']
];
export function programMix(data) {
  const own=data.bots.find(row=>row.family===ownLabel);
  const other=data.bots.filter(row=>row.family!==ownLabel);
  const otherBytes=other.reduce((n,row)=>n+row.bytes,0);
  const ownBytes=own?.bytes??0,ownRequests=own?.requests??0;
  return {own,ownBytes,ownRequests,otherBytes,otherRequests:data.crawlers-ownRequests,
    unlabelledBytes:data.bytes-ownBytes-otherBytes,unlabelledRequests:data.requests-data.crawlers};
}
export function checkHistory(rows) {
  const seen=rows.filter(row=>!row.gap&&Array.isArray(row.checks)&&
    Date.parse(row.checksFrom)>=Date.parse(row.from)&&Date.parse(row.checksFrom)<Date.parse(row.until));
  const jobs=new Map();
  let partial=0;
  for(const day of seen) {
    if(Date.parse(day.checksFrom)-Date.parse(day.from)>0)partial++;
    for(const item of day.checks) {
      if(typeof item?.job!=='string'||!item.job.length||item.job.length>100||
        ![item.requests,item.bytes].every(n=>Number.isSafeInteger(n)&&n>=0)||
        !(item.hits==null||Number.isSafeInteger(item.hits)&&item.hits>=0&&item.hits<=item.requests))return null;
      const job=jobs.get(item.job)||{job:item.job,requests:0,bytes:0,hits:0};
      job.bytes+=item.bytes;
      job.requests+=item.requests;
      job.hits=job.hits==null||item.hits==null?null:job.hits+item.hits;
      jobs.set(item.job,job);
    }
  }
  if(!seen.length)return null;
  const stamp=x=>new Date(x).toISOString().slice(0,16).replace('T',' ');
  const incomplete=partial+rows.length-seen.length;
  const note='Job labels cover '+stamp(seen[0].checksFrom)+' to '+stamp(seen.at(-1).until)+' UTC.'+
    (incomplete?' '+incomplete+(incomplete===1?' day has':' days have')+' missing or partial job labels.':'');
  return {jobs:Array.from(jobs.values()).sort((a,b)=>b.bytes-a.bytes),note};
}
export function fileTotals(rows,path) {
  let requests=0,hits=0,bytes=0,limited=false;
  for(const day of rows) {
    if(day.gap)continue;
    const f=day.files.find(row=>row.path===path);
    if(!f)continue;
    requests+=f.requests;
    bytes+=f.bytes;
    if(day.limited||f.hits==null)limited=true;
    else hits+=f.hits;
  }
  return {requests,bytes,hits:limited?null:hits};
}
export function checkCharts(rows,summary,daily,top) {
  const info=programMix(summary);
  const jobs=checkHistory(rows);
  const note='Reported user agents can be imitated. Some earlier checks have no name or a generic headless browser label.';
  const share={...daily('ownBytes','Our checks','How much data went to CoolCode’s own checks?',note),label:'Data sent to checks',unit:'bytes',
    choices:[daily('ownRequests','Requests to run checks','How busy were our labelled checks?',note),
      {...daily('otherBytes','Other automation','How much did other automation names receive?',note),unit:'bytes'},
      {...daily('unlabelledBytes','No automation label','How much went to requests with no automation label?',
        'Unnamed traffic can include people, scripts and automated browsers.'),unit:'bytes'}]};
  if(jobs)for(const key of ['bytes','requests'])share.choices.push(
    top('jobs-'+key,'Jobs by '+key,'Which of our jobs '+(key==='bytes'?'received the most data?':'made the most requests?'),
      key,jobs.jobs,row=>row.job,key,jobs.note));
  const trial=cacheFiles.flatMap(([path,title],i)=>['hits','requests'].map(key=>({
    id:'cache-trial-'+i+'-'+key,tab:title+(key==='hits'?' hits':' requests'),
    title:key==='hits'?'How often did '+title+' serve the dataset from cache?':'How often was the '+title+' dataset requested?',
    type:'time',unit:key==='hits'?'cache hits':'requests',
    insight:path+' · Trial began on December 25, 2026 at 21:18 UTC. That day combines both settings. '+(key==='hits'?'Only HIT counts. Other responses can also use cached data. Grey indicates missing cache data.':
      'Requests include headers and partial downloads.'),
    rows:rows.map(day=>({label:day.day,partial:day.partial,value:day.gap||day.limited&&key==='hits'?null:fileTotals([day],path)[key]}))
  })));
  return [{...share,insight:info.ownRequests.toLocaleString('en-CA')+' requests carried a CoolCode check label. '+note},
    {...trial[0],label:trial[0].tab,tab:'Cache trial',choices:trial.slice(1)}];
}

function node(tag,text,cls) {
  const el=document.createElement(tag);
  if(text!==undefined)el.textContent=text;
  if(cls)el.className=cls;
  return el;
}
const num=n=>n.toLocaleString('en-CA');
const rate=(part,total)=>total?(part/total).toLocaleString('en-CA',{style:'percent',maximumFractionDigits:1}):'—';
const hits=row=>row.hits==null?'Cache data unavailable':num(row.hits)+' hits'+(row.requests?' ('+rate(row.hits,row.requests)+')':'');
function action(label,fn) {
  const button=node('button',label);
  button.type='button';
  button.onclick=fn;
  return button;
}
export function showChecks(target,rows,summary,bytes,inspect) {
  const mix=programMix(summary),checks=checkHistory(rows);
  const compare=node('div',undefined,'check-mix');
  const heading=node('h4','What did our own checks download?');
  const intro=node('p');
  intro.append(node('strong',bytes(mix.ownBytes)), ' of '+bytes(summary.bytes)+' went to requests labelled CoolCode checks'+
    (summary.bytes?' ('+rate(mix.ownBytes,summary.bytes)+').':'.'));
  compare.append(heading,intro);
  const stack=node('div',undefined,'check-stack');
  stack.setAttribute('aria-hidden','true');
  const key=node('div',undefined,'check-key');
  for(const [name,label] of [['own','CoolCode checks'],['other','Other automation labels'],['unlabelled','No automation label']]) {
    const item=node('div'),fill=node('span');
    fill.style.flexGrow=String(mix[name+'Bytes']);
    stack.append(fill);
    item.append(node('strong',label),node('span',bytes(mix[name+'Bytes'])+' · '+num(mix[name+'Requests'])+' requests'));
    key.append(item);
  }
  if(summary.bytes)compare.append(stack);
  compare.append(key);
  if(checks?.jobs.length) {
    const list=node('ol',undefined,'check-jobs');
    for(const item of checks.jobs) {
      const line=node('li'),meter=node('span');
      meter.style.setProperty('--share',(100*item.bytes/Math.max(1,checks.jobs[0].bytes))+'%');
      line.append(node('strong',item.job),meter,node('strong',bytes(item.bytes)),node('small',num(item.requests)+' requests · '+hits(item)));
      list.append(line);
    }
    compare.append(list);
  }
  compare.append(node('small',checks?.note||'No per-job history yet for this selection. Earlier checks may have generic browser names.'));
  compare.append(node('p','Opening a tool in a browser test can fetch scripts and data too. Names can be imitated. Unlabelled traffic can also include bots.'));
  const outcomes=node('a','Compare actual metadata downloads in Tool outcomes');
  outcomes.href='#outcomes';
  compare.append(outcomes,node('p'));
  if(mix.own)compare.append(action('See which tools we checked',()=>inspect('bots',ownLabel)));
  const trial=node('div',undefined,'check-cache');
  trial.append(node('h4','Are the large datasets being cached?'));
  for(const [path,title] of cacheFiles) {
    const total=fileTotals(rows,path);
    const tile=node('div');
    tile.append(action(title,()=>inspect('files',path)),node('small',path),
      node('strong',num(total.requests)+' requests · '+bytes(total.bytes)),node('span',total.requests?hits(total):'No file requests recorded'));
    trial.append(tile);
  }
  trial.append(node('small','The cache trial began December 25, 2026 at 21:18 UTC. The first day includes traffic before the switch.'));
  trial.append(node('p','A hit means Cloudflare had a copy ready. Other results can reuse cached data too. These bytes measure delivery to clients. GitHub transfer can differ.'));
  target.replaceChildren(compare,trial);
}
