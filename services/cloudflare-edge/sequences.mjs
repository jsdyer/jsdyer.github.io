// Passive, second-resolution comparisons. Only aggregate state goes in the
// existing compressed daily checkpoint. Never retain paths or agent strings.
import {browserTools} from './inventory.mjs';

const idle=120, day=86400, redirects=new Set([301,302,303,307,308]);
const eligible=path=>browserTools.has(path.split('/',2)[1]);
const child=path=>path==='/sitemap-pages.xml'?'@':
  /^\/[a-z0-9-]+\/sitemap\.xml$/.test(path)&&eligible(path)?path.split('/')[1]:null;

// Non-identifying equality buckets used only while resolving a two-second
// window. This is a heuristic, including when the order ties in one second.
function bucket(p) {
  let a=0,b=0;
  for(let i=0;i<p.length;i++) {
    const c=p.charCodeAt(i);
    a=(Math.imul(31,a)+c)|0;
    b=(Math.imul(65599,b)+c)|0;
  }
  return (a>>>0).toString(36)+'.'+(b>>>0).toString(36);
}

function pair(q,at,key,add) {
  if(add)q.push([at,key,false]);
  else {
    const item=q.find(v=>!v[2]&&v[1]===key&&v[0]<=at&&v[0]>=at-2);
    if(item)item[2]=true;
    return !!item;
  }
}
function settle(state,through) {
  let i=0;
  while(i<state.q.length && state.q[i][0]+2<through) {
    const [at,,ok]=state.q[i++];
    const cell=state.groups[Math.floor((at+2)/60)]??=[0,0];
    cell[0]++;
    if(ok)cell[1]++;
  }
  if(i)state.q.splice(0,i);
}

function closeMap(data) {
  const run=data.map;
  if(!run)return;
  if(run.root && run.last && Object.keys(run.ids).length>=20)
    data.passes.push([run.start,run.end,run.last,Object.keys(run.ids).length]);
  else if(!run.root && run.start<idle)data.lead=run;
  delete data.map;
}

function addMap(data,t,id) {
  if(data.map && t-data.map.end>idle)closeMap(data);
  if(id==='/' && data.map?.start!==t) {
    // A second index before the required quiet period invalidates the
    // unfinished pass. Don't count a truncated prefix as a stopping point.
    if(data.map && !data.map.root && data.map.start<idle)data.lead={...data.map,interrupted:true};
    delete data.map;
  }
  if(!data.map && id!=='/' && t>=idle)return;
  const run=data.map??={start:t,end:t,root:id==='/',ids:{}};
  if(id!=='/') {
    // Preserve ties at the boundary. Never invent order within a second.
    if(t!==run.end||!run.last)run.last=[];
    run.last.push(id);
    run.ids[id]=1;
  }
  run.end=t;
}

function closeBurst(data) {
  const b=data.burst;
  if(b && (b[2]>=40||b[0]<idle))data.batches.push(b);
}

// The query can return rows in arbitrary order. First collapse ties, then
// update the small running totals in time order. Never order two equal seconds
// to manufacture an error immediately before a pause.
function observe(data,t,items) {
  const {q,tail}=data;
  let weight=0;
  settle(data,t);
  const responses=[];
  let index=false;
  const children=new Set();
  for(const {n,p,code,method} of items) {
    weight+=n;
    if(method!=='GET')continue;
    if(code===200&&p==='/sitemap.xml')index=true;
    else if(code===200&&p.endsWith('.xml')){
      const id=child(p);
      if(id)children.add(id);
    }
    if(p.length>1024||!p.startsWith('/')||!eligible(p))continue;
    if(redirects.has(code)&&!p.endsWith('/'))pair(q,t,bucket(p),true);
    if(code===200&&p.endsWith('/'))responses.push(bucket(p.slice(0,-1)));
  }
  if(index){data.rootAt??=t;addMap(data,t,'/');}
  for(const id of children)addMap(data,t,id);
  for(const key of responses) {
    if(!pair(q,t,key,false) && t<2)data.firstHits.push([t,key]);
  }
  data.first??=t;
  const b=data.burst;
  if(!b||t-b[1]>idle) {
    closeBurst(data);
    data.burst=[t,t,weight];
  } else {b[1]=t;b[2]+=weight;}
  if(data.error && t-data.error[0]>=900 && t-data.error[0]<=21600)
    data.gaps.push([...data.error,t]);
  let i=0;
  while(i<tail.length && tail[i][0]<=t-900)i++;
  if(i)tail.splice(0,i);
  tail.push([t,weight]);
  const code=items[0].code;
  data.error=code>=400 && items.every(x=>x.code===code)?
    [t,code,tail.reduce((n,x)=>n+x[1],0)]:null;
}

export function accumulate(record,events,from,end) {
  const track=record.sequence??={since:from,through:from,names:{}};
  if(from!==track.through || end<=from)throw Error('Discontinuous sequence');
  const zero=Date.parse(record.day),until=(end-zero)/1000;
  const grouped=new Map();
  for(const event of events) {
    const {family,t}=event;
    if(!Number.isInteger(t)||t*1000+zero<from||t*1000+zero>=end)throw Error('Invalid second');
    if(!grouped.has(family))grouped.set(family,new Map());
    const seconds=grouped.get(family);
    if(!seconds.has(t))seconds.set(t,[]);
    seconds.get(t).push(event);
  }
  for(const [family,seconds] of grouped) {
    const data=track.names[family]??={gaps:[],tail:[],batches:[],passes:[],groups:{},q:[],firstHits:[]};
    for(const t of [...seconds.keys()].sort((a,b)=>a-b))observe(data,t,seconds.get(t));
  }
  for(const x of Object.values(track.names)) {
    if(x.burst && until-x.burst[1]>idle){closeBurst(x);delete x.burst;}
    if(x.map && until-x.map.end>idle)closeMap(x);
    settle(x,until);
    x.tail=x.tail.filter(r=>r[0]>until-900);
    if(x.error && until-x.error[0]>21600)x.error=null;
  }
  track.through=end;
}

function pauses(x,y) {
  const gaps=x.gaps.slice();
  if(y?.error)gaps.push([y.error[0]-day,y.error[1],y.error[2],x.first]);
  let longest;
  for(const [at,,count,back] of gaps) {
    if(back-at<900||back-at>21600)continue;
    let n=count;
    if(at>=0&&at<900&&y)for(const [t,w] of y.tail)if(t-day>at-900)n+=w;
    if(n>=20 && (!longest||back-at>longest[1]))longest=[n,back-at];
  }
  return longest;
}

function batches(x,y,until,since) {
  const sizes=[];
  const prior=y?.burst;
  const first=x.batches[0]??x.burst;
  const merge=prior&&first&&first[0]+day-prior[1]<=idle;
  if(prior&&!merge&&until+day-prior[1]>idle&&prior[2]>=40)sizes.push(prior[2]);
  for(const b of x.batches) {
    // Omit a possible partial burst where observation just began.
    if(b[0]-since<idle && !y && since>0)continue;
    const n=b[2]+(merge&&b===first?prior[2]:0);
    if(n>=40)sizes.push(n);
  }
  sizes.sort((a,b)=>a-b);
  let i=0,sum=0,best;
  sizes.forEach((n,j)=>{
    sum+=n;
    while(n*10>sizes[i]*11)sum-=sizes[i++];
    const count=j-i+1;
    if(count>=3 && (!best||count>best[1]||count===best[1]&&sum>best[0]))best=[sum,count];
  });
  return best;
}

function cutoffs(x,y,until) {
  const runs=x.passes.slice(),old=y?.map;
  if(old?.root) {
    const head=x.lead??(x.map&&!x.map.root?x.map:null);
    const join=head && head.start+day-old.end<=idle;
    const firstRoot=x.rootAt;
    if(join) {
      if(x.lead && !head.interrupted && head.last)
        runs.push([old.start-day,head.end,head.last,Object.keys({...old.ids,...head.ids}).length]);
    } else if(until+day-old.end>idle && old.last &&
      (firstRoot===undefined||firstRoot+day-old.end>idle))
      runs.push([old.start-day,old.end-day,old.last,Object.keys(old.ids).length]);
  }
  const totals=new Map();
  let best;
  for(const [,,last,size] of runs) {
    if(size<20||!last)continue;
    for(const id of last) {
      const value=totals.get(id)??[0,0];
      value[0]+=size;value[1]++;
      totals.set(id,value);
      if(value[1]>=2&&(!best||value[1]>best[1]||value[1]===best[1]&&value[0]>best[0]))best=value;
    }
  }
  return best;
}

function matches(x,y,until) {
  let n=0,paired=0;
  for(const [total,ok] of Object.values(x.groups)){n+=total;paired+=ok;}
  if(y?.q.length) {
    const carry=y.q.map(([at,key,done])=>[at-day,key,done]);
    for(const [t,key] of x.firstHits)pair(carry,t,key,false);
    for(const [t,,ok] of carry)if(t+2<until){n++;if(ok)paired++;}
  }
  if(n>=50&&paired*5>=n*4)return [n,Math.floor(10*paired/n)*10];
}

export function sequences(record,prior,known,through) {
  const curr=record.sequence,start=Date.parse(record.day);
  if(!curr||curr.through!==through)return [];
  const since=(curr.since-start)/1000,until=(through-start)/1000;
  const yesterday=since===0 && prior?.sequence?.through===start && prior.through===start &&
    !prior.pending?.length && Date.parse(prior.day)===start-day*1000?prior.sequence.names:{};
  const hits=[];
  for(const [family,x] of Object.entries(curr.names)){
    if(!known.has(family))continue;
    const y=yesterday[family];
    for(const [kind,stats] of [['backoff',pauses(x,y)],['batches',batches(x,y,until,since)],
      ['cutoff',cutoffs(x,y,until)],['redirect',matches(x,y,until)]]) {
      if(stats)hits.push({kind,family,tool:null,other:null,volume:stats[0],metric:stats[1]});
    }
  }
  return hits;
}
