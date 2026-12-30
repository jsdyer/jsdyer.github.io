// Cumulative, deterministic projections of the existing HTTP checkpoints.
// The only per-record state is two bits per recognised sitemap ordinal.
import {DAY,dayOf,omit} from './history.mjs';
import {browserTools} from './inventory.mjs';
import {salmonIds} from './salmon-reference.mjs';
import {validateHttpCase} from '../../admin/http-case-model.mjs';

const referenceDay='2026-12-30';
const index=new Map(salmonIds.map((id,i)=>[id,i]));
export function observeSalmon(record,family,path,code,method) {
  if(record.day<referenceDay || !path.startsWith('/salmonlines/'))return;
  const match=/^\/salmonlines\/(series\/)?([0-9]+-[0-9]+)(\/)?$/.exec(path.split(/[?#]/,1)[0]);
  if(!match || !index.has(match[2]))return;
  const flag=!match[1] && code===404 ? 1 :
    match[1] && match[3] && method==='GET' && (code===200||code===304) ? 2 : 0;
  if(!flag)return;
  const values=(record.salmon??={})[family]??={};
  values[index.get(match[2])]|=flag;
}

// Merge the launch morning's separately observed pairs once. No request
// targets, labels from untrusted input or individual timestamps are imported.
export function mergeEvidence(record,seed,allowed) {
  if(seed.day!==referenceDay || record.day!==seed.day)throw Error('Invalid reference day');
  for(const [family,values] of Object.entries(seed.salmon)) {
    if(!allowed.has(family))throw Error('Invalid reference family');
    const dest=(record.salmon??={})[family]??={};
    for(const [key,value] of Object.entries(values)) {
      if(!/^(0|[1-9]\d*)$/.test(key) || Number(key)>=index.size || ![1,2,3].includes(value))
        throw Error('Invalid reference entry');
      dest[key]|=value;
    }
  }
  record.salmonSeeded=true;
}

const safe=n=>Number.isSafeInteger(n)&&(n===0||n>=10);
const part=(n,total)=>safe(n)&&safe(total-n)?n:null;
function timeline(pulse,family,start,through,requests) {
  const unavailable={bins:null,peak:null};
  const values=pulse?.minutes?.[family];
  if(pulse?.since!==start || values?.length!==1440)return unavailable;
  const length=Math.ceil((through-start)/60000);
  const bins=Array(96).fill(null);
  let rolling=0,peak=0,total=0;
  for(let i=0;i<length;i++) {
    const n=values[i];
    if(!Number.isSafeInteger(n)||n<0)return unavailable;
    total+=n;
    rolling+=n-(i>=5?values[i-5]:0);
    peak=Math.max(peak,rolling);
    const slot=Math.floor(i/15);
    bins[slot]=(bins[slot]??0)+n;
  }
  if(total!==requests)return unavailable;
  let visible=0,smallest=-1;
  for(let i=0;i<bins.length;i++) {
    if(!safe(bins[i]))bins[i]=null;
    if(!bins[i])continue;
    visible+=bins[i];
    if(smallest===-1||bins[smallest]>bins[i])smallest=i;
  }
  // Suppress a second bin when subtraction would reveal a tiny count.
  if(!safe(total-visible) && smallest!==-1)bins[smallest]=null;
  return {bins,peak:part(peak,total)};
}

export function makeHttpCases(record,through,allowed) {
  const {day,pulse,watch,salmon}=record,start=Date.parse(day),cases=[];
  const partial=!!record.partial || through<start+DAY;
  for(const [family,bot] of Object.entries(record.bots)) {
    const {requests}=bot;
    if(!allowed.has(family)||!safe(requests)||requests<100)continue;
    const missing=part(bot.status?.[404]??0,requests);
    let redirects=part(bot.redirects,requests);
    if(!safe(requests-(missing??0)-(redirects??0)))redirects=null;
    const {bins,peak}=timeline(pulse,family,start,through,requests);
    const account=watch?.names?.[family];
    let top=null,gap=null;
    if(watch?.since===start && account?.requests===requests) {
      const entries=Object.entries(account.tools).filter(([id])=>browserTools.has(id)&&!omit.has(id))
        .sort(([a,x],[b,y])=>y-x || (a<b?-1:1));
      const [tool,n]=entries[0]??[];
      if(n>=5000 && part(n,requests)!==null)top={tool,requests:n};
    }
    if(day>=referenceDay && salmon?.[family]) {
      const values=Object.values(salmon[family]);
      const unique=values.filter(v=>v===1||v===3).length;
      if(unique>=100 && unique<=missing)
        gap={unique,paired:part(values.filter(v=>v===3).length,unique)};
    }
    const reasons=[gap&&'gap',peak>=2000&&'burst',requests>=50000&&'volume',
      missing>=1000&&'missing',redirects>=5000&&'redirects',top&&'tool'].filter(Boolean);
    if(!reasons.length)continue;
    const id=day+'-http-'+family.toLowerCase().replace(' ','-');
    cases.push(validateHttpCase({id,day,family,sampled:!!record.sampled,partial,
      requests,missing,redirects,peak,bins,top,gap,reasons},day,day));
  }
  return cases.sort((a,b)=>b.requests-a.requests || a.id.localeCompare(b.id));
}

// Validate the projection again at the public boundary. Never spread a
// private row into the response or publish an in-progress observation.
export async function publicHttpCases(db,now) {
  const last=dayOf(now-2*DAY),first=dayOf(now-61*DAY);
  const {results}=await db.prepare('SELECT day,summary FROM edge_pattern_private WHERE day BETWEEN ? AND ? ORDER BY day')
    .bind(first,last).all();
  const cases=[],ids=new Set();
  for(const {day,summary} of results) {
    const row=JSON.parse(summary);
    if(day<first||day>last||day<'2026-12-25'||day!==row.day||row.closed!==true||
       row.through!==Date.parse(day)+DAY)continue;
    if(!Object.hasOwn(row,'httpCases'))continue;
    if(!Array.isArray(row.httpCases))throw Error('Invalid HTTP archive');
    for(const item of row.httpCases) {
      validateHttpCase(item,day,day);
      if(ids.has(item.id)||item.top&&!browserTools.has(item.top.tool))throw Error('Invalid HTTP case');
      ids.add(item.id);
      cases.push(item);
    }
  }
  return {version:1,cases};
}
