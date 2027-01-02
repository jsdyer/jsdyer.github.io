// Counter views and Cloudflare load estimates are independent. Align the
// display by domain and UTC date, never by visitor or by an inferred click.
const dayMs = 86400000;
const dayString = t => new Date(t).toISOString().slice(0,10);
const validDate = d => typeof d==='string' && /^\d{4}-\d\d-\d\d$/.test(d) &&
  Number.isFinite(Date.parse(d)) && dayString(Date.parse(d))===d;
const count = n => Number.isSafeInteger(n) && n>=0;
const validDomain = host => typeof host==='string' && host.length<=253 &&
  /^(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z0-9-]{2,63}$/.test(host);
function check(value) {
  if(!value) throw Error('Incomplete sharing report.');
}

export function publicLink(value,domain='') {
  if(typeof value!=='string' || !value || /[\s\\?]/.test(value))return '';
  try {
    const u=new URL(value,'https://coolcode.ca');
    if(u.username||u.password||u.port||u.pathname.includes('//')||!/^\/[a-z0-9/._-]*$/i.test(u.pathname)||!['http:','https:'].includes(u.protocol))return '';
    if(domain) {
      if(!validDomain(domain)||u.hash||u.pathname==='/'||u.href!==value||
          (u.hostname!==domain&&!u.hostname.endsWith('.'+domain)))return '';
    } else if(!value.startsWith('/')||u.origin!=='https://coolcode.ca'||u.pathname+u.hash!==value||
              (u.hash&&(!/^\/postmarkplaces\/archive\/#office=[1-9]\d*$/.test(value)||Number(u.hash.slice(8))>29404)))return '';
    return u.href;
  } catch { return ''; }
}

export function readSharingDays(report,start,end) {
  check(report?.start===start && report.end===end && Array.isArray(report.days) &&
    (report.first===null||validDate(report.first)));
  const seen=new Set();
  return report.days.map(d=>{
    check(validDate(d?.day) && d.day>=start && d.day<=end && !seen.has(d.day));
    seen.add(d.day);
    const since=Date.parse(d.day), until=Date.parse(d.until);
    check(until>since && count(d.total) && count(d.other) && Array.isArray(d.rows) &&
      Array.isArray(d.signals) && Array.isArray(d.records??[]));
    const loads=new Map();
    let sum=d.other;
    for(const r of d.rows) {
      check(validDomain(r?.domain) && count(r.views) && r.views>0 &&
        ['path','domain','withheld'].includes(r.status) &&
        (r.status==='path'?publicLink(r.url,r.domain):!r.url) &&
        (r.path===''||(publicLink(r.path)&&!r.path.includes('#'))));
      sum+=r.views;
      loads.set(r.domain,(loads.get(r.domain)??0)+r.views);
    }
    check(sum===d.total && (!d.missing||(!sum&&!d.signals.length)));
    for(const [domain,n] of loads){
      if(n<3)check(domain==='github.com' && d.rows.filter(r=>r.domain===domain)
        .every(r=>/^https:\/\/github\.com\/jsdyer\/[a-z0-9-]+\/?$/.test(r.url)));
    }
    for(const signal of d.signals) {
      check(loads.has(signal?.domain) && signal.views===loads.get(signal.domain) &&
        ['spike','new'].includes(signal.kind) && Number.isFinite(signal.baseline) &&
        signal.baseline>=0 && Number.isInteger(signal.days) && signal.days>=3 && signal.days<=7);
    }
    for(const r of d.records??[]) {
      check(validDomain(r?.domain) && publicLink(r.path) && r.path.includes('#office=') && count(r.views) && r.views>=3);
    }
    return {...d,partial:until<since+dayMs || Date.parse(d.from)>since};
  });
}

// A long Referrers window may span several archive reads. Stop at the
// first stored day. The server already includes the prior-week comparisons.
export async function readSharing(start,end,read) {
  check(validDate(start)&&validDate(end)&&start<=end&&Date.parse(end)-Date.parse(start)<366*dayMs);
  const days=[];
  let first=null;
  while(end>=start){
    const from=dayString(Math.max(Date.parse(start),Date.parse(end)-92*dayMs));
    const report=await read('/admin/sharing?'+new URLSearchParams({start:from,end}));
    days.push(...readSharingDays(report,from,end));
    first=report.first;
    if(!first||first>=from)break;
    end=dayString(Date.parse(from)-dayMs);
  }
  return {first,days:days.sort((a,b)=>b.day.localeCompare(a.day))};
}

export function groupSharing(sites,days) {
  const domains=new Map();
  function item(domain) {
    if(!domains.has(domain))domains.set(domain,{
      domain,views:null,loads:0,routes:new Map(),records:new Map(),signals:[]
    });
    return domains.get(domain);
  }
  for(const [domain,views] of sites)item(domain).views=views;
  for(const d of days){
    for(const [field,rows] of [['routes',d.rows],['records',d.records??[]]]) {
      for(const r of rows) {
        const group=item(r.domain), routes=group[field];
        if(field==='routes')group.loads+=r.views;
        const key=JSON.stringify([r.path,r.status,r.url]);
        if(!routes.has(key))routes.set(key,{path:r.path,status:r.status,url:r.url,views:0,days:[]});
        const route=routes.get(key);
        route.views+=r.views;
        route.days.push({day:d.day,views:r.views,partial:d.partial});
      }
    }
    for(const signal of d.signals)item(signal.domain).signals.push({...signal,day:d.day,partial:d.partial});
  }
  const ranked=map=>Array.from(map.values()).sort((a,b)=>b.views-a.views||a.path.localeCompare(b.path));
  return Array.from(domains.values(),group=>({...group,
    routes:ranked(group.routes),records:ranked(group.records)
  })).sort((a,b)=>b.views-a.views||b.loads-a.loads||a.domain.localeCompare(b.domain));
}
