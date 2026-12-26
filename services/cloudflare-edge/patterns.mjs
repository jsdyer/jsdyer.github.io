// Same classified observations as the six daily behaviour studies. No new
// analytics requests, page events, client identifiers or arbitrary URLs.
import {automatic,DAY,dayOf} from './history.mjs';
import {unpack} from './collector.mjs';
import {directories} from './directory-reference.mjs';

const known=new Set([...automatic,'KeenableBot','SemrushBot']);
const roots=new Set(['flightweather','gamblingregulatorwatch','lakeprofiles','importtrail','lightkeeper','planetpapers']);
const firstDay='2026-12-25';
const reviewed=new Map(Object.entries({
  "2026-12-25-shapbot": "911d7dc59959849c641254ccfad7aa5283271185596e572dd712b274ddd1793a",
  "2026-12-26-perplexitybot": "b8203fffc40072a0eb4ad36685ee027edcd8bfc389b011aceb628211b227bb96",
  "2026-12-26-riverbot": "febfe543ef84b89c2423384e9936ce36fb63774ecfa91fba6258a7ef3c5b16f7",
  "2026-12-26-planet-papers": "4d08e32182989c4aae5edd775b2d1f692e2bb161f656c87fcb999ceed5b0718a"
}));

// Stop accumulating as soon as ten different records are established. Collisions
// in these small numeric buckets can only make a match harder. Never store slugs.
function slot(path) {
  let value=0;
  for(let i=0;i<path.length;i++)value=(value*31+path.charCodeAt(i))&65535;
  return value;
}

export function watchPath(data,family,minute,tool,path,index,count) {
  if(!roots.has(tool))return;
  const home=path==='/'+tool+'/';
  if(!home && index===undefined &&
    !/^\/(?:planetpapers|lightkeeper)\/records\/[a-z0-9_-]{1,160}\/$/i.test(path) &&
    !/^\/importtrail\/records\/hs-\d{6}\/$/.test(path))return;
  const group=data.blocks[tool]??={};
  const block=group[Math.floor(minute/15)]??={};
  const cell=block[family]??={root:0,records:0,slots:[]};
  if(home)cell.root+=count;
  else {
    cell.records+=count;
    if(cell.slots.length<10) {
      const code=index??slot(path);
      if(!cell.slots.includes(code))cell.slots.push(code);
    }
  }
}

function entry(kind,family,tool,volume,metric,other=null) {
  return {kind,family,other,tool,volume,metric};
}

function coverage(signals,family,tool,rows) {
  const ref=directories().get(tool);
  if(!ref)return;
  const n=Object.keys(rows).length;
  if(n<10)return;
  let listed=0,mb=0;
  for(const id of Object.keys(rows)) {
    if(ref.listed.has(Number(id)))listed++;
    if(Number(id)<594)mb++;
  }
  // Use integer arithmetic for thresholds and 10 percentage point bands.
  function check(kind,a,total,min) {
    const other=ref.paths.size-total,b=n-a;
    if(a*100>=total*min && b*100<=other*5) {
      const band=Math.floor(10*(a*other-b*total)/(total*other))*10;
      signals.push(entry(kind,family,tool,n,band));
    }
  }
  check('sitemap',listed,ref.listed.size,90);
  if(tool==='lakeprofiles')check('boundary',mb,594,80);
}

function cadence(signals,family,minutes) {
  const times=Object.keys(minutes).map(Number).sort((a,b)=>a-b);
  if(times.length<10)return;
  const gaps=times.slice(1).map((t,i)=>t-times[i]).sort((a,b)=>a-b);
  const mid=(gaps[Math.floor((gaps.length-1)/2)]+gaps[Math.floor(gaps.length/2)])/2;
  if(mid<5)return;
  const close=gaps.filter(n=>Math.abs(n-mid)<=Math.max(2,mid/10)).length;
  if(3*close>=2*gaps.length)signals.push(entry('rhythm',family,null,times.length,Math.round(mid)));
}

function contrasts(best,blocks) {
  for(const [tool,quarters] of Object.entries(blocks)) {
    if(!roots.has(tool))continue;
    for(const block of Object.values(quarters)) {
      const names=Object.keys(block).filter(f=>known.has(f));
      for(const family of names) {
        const a=block[family], x=a.root+a.records;
        if(x<50||a.root*10<x*9)continue;
        for(const other of names) {
          const b=block[other], y=b.root+b.records;
          if(other===family||y<50||b.root*10>y*6||(b.distinct??b.slots.length)<10)continue;
          const key=[tool,family,other].join('/');
          if((best.get(key)?.volume??0)>=x+y)continue;
          best.set(key,entry('split',family,tool,x+y,Math.floor(10*(a.root*y-b.root*x)/(x*y))*10,other));
        }
      }
    }
  }
}

export function detect(record,supplement=null) {
  const {day,bots,patterns}=record;
  const signals=[], best=new Map();
  const rules={};
  // A supplement can only fill older disjoint windows on the launch dates.
  // It never changes the closed behaviour data or reweights counts.
  const extra=supplement && supplement.day===day && supplement.until<=(patterns?.since??Date.parse(day)+DAY);
  for(const data of [extra?supplement:null,patterns]) {
    if(!data)continue;
    for(const [family,times] of Object.entries(data.rules))
      if(known.has(family))Object.assign(rules[family]??={},times);
    contrasts(best,data.blocks);
  }
  for(const [family,bot] of Object.entries(bots)) {
    if(!known.has(family))continue;
    for(const [tool,rows] of Object.entries(bot.directories))coverage(signals,family,tool,rows);
  }
  for(const [family,minutes] of Object.entries(rules))cadence(signals,family,minutes);
  signals.push(...best.values());
  signals.sort((a,b)=>a.kind.localeCompare(b.kind)||a.family.localeCompare(b.family)||
    (a.tool??'').localeCompare(b.tool??'')||(a.other??'').localeCompare(b.other??''));
  return {day,sampled:!!record.sampled,
    partial:!!record.partial||patterns?.since!==Date.parse(day),signals};
}

// Read sealed records only. One indexed check per hour. Resume the oldest
// missing days even after an extended outage, with no expiry on the DB rows.
export async function archivePatterns(db,storage,now) {
  const key='pattern-scan-v1';
  if(await storage.get(key)>now)return;
  const {results}=await db.prepare(`SELECT b.day,b.packed,p.supplement FROM edge_behaviour_days b
    LEFT JOIN edge_pattern_days p ON p.day=b.day
    WHERE b.published IS NOT NULL AND p.published IS NULL AND b.day<?
    ORDER BY b.day LIMIT 2`).bind(dayOf(now)).all();
  for(const {day,packed,supplement} of results) {
    const record=await unpack(packed);
    if(record.day!==day||record.pending?.length)throw Error('Invalid day');
    const row=detect(record,supplement?JSON.parse(supplement):null);
    await db.prepare(`INSERT INTO edge_pattern_days(day,published) VALUES(?,?)
      ON CONFLICT(day) DO UPDATE SET published=excluded.published
      WHERE edge_pattern_days.published IS NULL`).bind(day,JSON.stringify(row)).run();
  }
  await storage.put(key,now+(results.length===2?60000:3600000));
}

export async function publicPatterns(db,now) {
  const latest=dayOf(now-2*DAY);
  const {results}=await db.prepare(`SELECT day,published FROM edge_pattern_days
    WHERE published IS NOT NULL AND day BETWEEN ? AND ? ORDER BY day`)
    .bind(dayOf(now-61*DAY),latest).all();
  const days=results.map(({day,published})=>{
    const row=JSON.parse(published);
    if(row.day!==day||day>latest||day<firstDay)throw Error('Invalid release date');
    return row;
  });
  const cases=[];
  for(const [id,digest] of reviewed) {
    const day=id.slice(0,10);
    if(day>latest)continue;
    const row=await db.prepare('SELECT reviewed FROM edge_pattern_cases WHERE id=? AND day=?')
      .bind(id,day).first();
    if(!row?.reviewed||row.reviewed.length>100000)continue;
    const bytes=await crypto.subtle.digest('SHA-256',new TextEncoder().encode(row.reviewed));
    if(Array.from(new Uint8Array(bytes),b=>b.toString(16).padStart(2,'0')).join('')!==digest)continue;
    const data=JSON.parse(row.reviewed);
    if(data.day===day && data.id===id)cases.push(data);
  }
  return {version:1,days,cases};
}
