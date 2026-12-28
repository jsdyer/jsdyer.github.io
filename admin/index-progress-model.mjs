// UTC inspection history is separate from sampled HTTP traffic. A URL may
// enter the backlog again after a completed or interrupted sequence.
const dayMs=86400000;
const dateOf=ms=>new Date(ms).toISOString().slice(0,10);
const count=n=>Number.isSafeInteger(n)&&n>=0;
function check(ok){
  if(!ok)throw Error('Incomplete or inconsistent indexing history.');
}
function midnight(day){
  check(typeof day==='string'&&/^\d{4}-\d\d-\d\d$/.test(day));
  const ms=Date.parse(day);
  check(Number.isFinite(ms)&&dateOf(ms)===day);
  return ms;
}
function instant(t){
  if(t===null)return null;
  check(typeof t==='string'&&/^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d{1,9})?Z$/.test(t));
  const ms=Date.parse(t);
  check(Number.isFinite(ms)&&new Date(ms).toISOString().slice(0,19)===t.slice(0,19));
  return ms;
}
function median(samples){
  if(!samples.length)return null;
  samples.sort((a,b)=>a-b);
  const mid=Math.floor(samples.length/2);
  return samples.length%2?samples[mid]:(samples[mid-1]+samples[mid])/2;
}
function bucket(fields){
  return {...fields,checked:0,rechecked:0,waitingD:0,waitingC:0,full:0,direct:0,dc:[],ci:[],di:[]};
}
function summarize({dc,ci,di,...values}){
  return {...values,dc:dc.length,ci:ci.length,di:di.length,
    dcMs:median(dc),ciMs:median(ci),diMs:median(di)};
}
function rootOf(path){
  const slash=path.indexOf('/',1);
  return slash<0?'/':path.slice(0,slash+1);
}

export function progressModel(snapshot,catalog,{start,end,tool=''}){
  const {progress}=snapshot;
  if(progress==null)return null;
  check(progress.schema===1&&Array.isArray(progress.checks)&&Array.isArray(progress.journeys));
  const first=midnight(start),last=midnight(end),asOf=instant(snapshot.generated_at);
  check(first<=last&&asOf!==null);
  const roots=new Map(),tools=new Map(),days=new Map(),totals=bucket(),journeys=[];
  for(const item of catalog){
    if(item.access==='browser')roots.set(item.url??'/'+item.id+'/',item.id);
  }
  for(let t=last;t>=first;t-=dayMs){
    const day=dateOf(t);
    days.set(day,bucket({day}));
  }
  const inRange=t=>t!==null&&t>=first&&t<last+dayMs;
  const selected=id=>!tool||id===tool;
  function group(id){
    if(!tools.has(id))tools.set(id,bucket({tool:id}));
    return tools.get(id);
  }
  // The tool table always covers all tools. The selector narrows only
  // the summary, daily rows and individual URL histories.
  function targets(id,day){
    return selected(id)?[group(id),totals,days.get(day)]:[group(id)];
  }
  const seen=new Set();
  for(const row of progress.checks){
    check(Array.isArray(row)&&row.length===4);
    const [day,root,checked,rechecked]=row;
    check(midnight(day)<=asOf&&typeof root==='string'&&/^\/(?:[^\/\\?#\s]+\/)?$/.test(root));
    check(count(checked)&&count(rechecked)&&rechecked<=checked&&!seen.has(day+root));
    seen.add(day+root);
    if(!days.has(day))continue;
    for(const target of targets(roots.get(root)??'site',day)){
      target.checked+=checked;
      target.rechecked+=rechecked;
      check(count(target.checked));
    }
  }

  const inventory=new Map(snapshot.pages.map(([path,active])=>[path,active]));
  const histories=new Map();
  for(const row of progress.journeys){
    check(Array.isArray(row)&&row.length===6);
    const [path,discovered,crawled,indexed,source,closed]=row;
    check(inventory.has(path));
    const d=instant(discovered),c=instant(crawled),i=instant(indexed),stop=instant(closed);
    check(d!==null||c!==null);
    check(c===null?source===null:source==='google'||source==='check');
    check((d===null||c===null||d<=c)&&(i===null||i===stop));
    check((c??d)<=(stop??asOf)&&(stop===null||stop<=asOf));
    if(!histories.has(path))histories.set(path,[]);
    histories.get(path).push({row,d,c,i,stop});
  }
  for(const [path,history] of histories){
    const id=roots.get(rootOf(path))??'site',active=inventory.get(path);
    const counted={};
    let previousEnd=-Infinity;
    if(history.length>1)history.sort((a,b)=>(a.d??a.c)-(b.d??b.c));
    for(const {row,d,c,i,stop} of history){
      check(previousEnd<=(d??c));
      previousEnd=stop??Infinity;
      const waiting=active&&stop===null;
      if(!waiting&&![d,c,stop].some(inRange))continue;
      const [,discovered,crawled,indexed,source,closed]=row;
      const summary=group(id);
      if(selected(id))journeys.push({path,tool:id,discovered,crawled,indexed,source,closed,active});
      if(waiting){
        const key=c===null?'waitingD':'waitingC';
        summary[key]++;
        if(selected(id))totals[key]++;
      }
      // Use the first completion of each step per URL and UTC date.
      // Durations retain their true start even outside the selected dates.
      function complete(step,from,to,day){
        if(from===null||!inRange(to)||counted[step]===day)return;
        counted[step]=day;
        for(const target of targets(id,day)){
          target[step].push(to-from);
          if(step==='di')target[c===null?'direct':'full']++;
        }
      }
      complete('dc',d,c,crawled?.slice(0,10));
      complete('ci',c,i,indexed?.slice(0,10));
      complete('di',d,i,indexed?.slice(0,10));
    }
  }
  return {totals:summarize(totals),days:[...days.values()].map(summarize),
    tools:[...tools.values()].map(summarize),journeys};
}
