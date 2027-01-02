// This is an owner-only projection of the independent browser sample. The
// server never asks for a visitor, URL, click ID or arbitrary SQL from Admin.
function sharingProjection({day,until_ms,summary}) {
  const {from,total,other,rows}=JSON.parse(summary);
  const start=Date.parse(day);
  if(!validEdgeDay(day)||Date.parse(from)<start||!Number.isFinite(Date.parse(from))||
     Date.parse(from)>=until_ms||until_ms>start+dayMs||!Number.isSafeInteger(until_ms)||
     !Number.isSafeInteger(total)||!Number.isSafeInteger(other)||other<0||!Array.isArray(rows))throw Error('Invalid coverage');
  let sum=other;
  const sites=new Map();
  const clean=rows.map(({domain,url,status,path,views})=>{
    if(!domain||domain==='coolcode.ca'||referralDomain(domain)!==domain||
       !Number.isSafeInteger(views)||views<1||
       typeof path!=='string'||path.length>250||path&&(!/^\/[a-z0-9/._-]*$/i.test(path)||path.includes('//')||path.includes('..'))||
       !['domain','path','withheld'].includes(status))throw Error('Bad route');
    if(status==='path'){
      const u=new URL(url);
      if(!/^https?:$/.test(u.protocol)||u.username||u.password||u.port||u.search||u.hash||
         u.href!==url||url.length>510||u.pathname==='/'||!/^\/[a-z0-9/._-]+$/i.test(u.pathname)||
         referralDomain(u.hostname)!==domain)throw Error('Invalid link');
    }else if(url!=='')throw Error('Missing link');
    sum+=views;
    sites.set(domain,(sites.get(domain)||0)+views);
    return {domain,url,status,path,views};
  });
  if(sum!==total||clean.some(r=>sites.get(r.domain)<3&&
      !(r.domain==='github.com'&&/^https:\/\/github\.com\/jsdyer\/[a-z0-9-]+\/?$/.test(r.url))))throw Error('Invalid totals');
  return {day,from,until:new Date(until_ms).toISOString(),total,other,rows:clean,sites,signals:[],records:[]};
}

function sharingSignals(date,days) {
  const prior=[];
  for(let n=1;n<=7;n++){
    const start=Date.parse(date.day)-n*dayMs;
    const d=days.get(dayOf(new Date(start)));
    if(!d||d.missing||Date.parse(d.from)!==start||Date.parse(d.until)!==start+dayMs)break;
    prior.push(d);
  }
  if(prior.length<3)return [];
  const out=[];
  for(const [domain,views] of date.sites){
    if(views<3)continue;
    const total=prior.reduce((sum,d)=>sum+(d.sites.get(domain)||0),0);
    const info={domain,views,baseline:total/prior.length,days:prior.length};
    // A new site can also be a spike. Compare the current count as-is,
    // without projecting an unfinished day to midnight.
    if(!total)out.push({...info,kind:'new'});
    if(views>=6&&views*prior.length>=total*3)out.push({...info,kind:'spike'});
  }
  return out;
}

async function sharingHistory(db,url) {
  const p=url.searchParams,start=p.get('start'),end=p.get('end');
  if(p.size!==2||!validEdgeDay(start)||!validEdgeDay(end)||start>end||
     end>dayOf(new Date(Date.now()))||Date.parse(end)-Date.parse(start)>=93*dayMs)
    return errorResponse(400,'Choose up to 93 UTC days through today.');
  const before=dayOf(new Date(Date.parse(start)-7*dayMs));
  const [origin,series,officeQuery,assistants]=await Promise.all([
    db.prepare('SELECT MIN(day) AS first FROM edge_sharing_days').first(),
    db.prepare('SELECT day,until_ms,summary FROM edge_sharing_days WHERE day BETWEEN ? AND ? ORDER BY day').bind(before,end).all(),
    db.prepare('SELECT day,domain,office,views FROM sharing_records WHERE day BETWEEN ? AND ? AND views>=3 ORDER BY day,views DESC').bind(start,end).all(),
    aiSharingRange(db,start,end).catch(()=>null)
  ]);
  const all=new Map(series.results.map(r=>[r.day,sharingProjection(r)]));
  for(const {day,domain,office,views} of officeQuery.results){
    if(!validEdgeDay(day)||!domain||domain==='coolcode.ca'||referralDomain(domain)!==domain||
        !Number.isInteger(office)||office<1||office>29404||!Number.isSafeInteger(views)||views<3)continue;
    if(!all.has(day))all.set(day,{day,missing:true,from:new Date(day).toISOString(),
      until:new Date(Math.min(Date.now(),Date.parse(day)+dayMs)).toISOString(),
      total:0,other:0,rows:[],records:[],signals:[]});
    all.get(day).records.push({domain,path:'/postmarkplaces/archive/#office='+office,views});
  }
  if(assistants)for(const [day,values] of assistants.dates){
    if(!all.has(day))all.set(day,{day,missing:true,from:new Date(day).toISOString(),
      until:new Date(Math.min(Date.now(),Date.parse(day)+dayMs)).toISOString(),
      total:0,other:0,rows:[],records:[],signals:[]});
    Object.assign(all.get(day),values);
  }
  const days=[];
  for(const d of all.values()){
    if(d.day<start)continue;
    const {sites,...projection}=d;
    if(!d.missing)projection.signals=sharingSignals(d,all);
    days.push(projection);
  }
  const first=[origin?.first,assistants?.first,...(assistants?.dates.keys()||[])].filter(Boolean).sort()[0]??null;
  return {body:{start,end,first,aiFirst:assistants?.first??null,aiUnavailable:!assistants,days:days.sort((a,b)=>a.day.localeCompare(b.day))}};
}
