import {checkedWorkerStudy,checkedWorkerWindow} from './worker-study.mjs';
import {checkedTimeGrid} from './time-grid.mjs';
import {DAY,dayOf,FIRST} from './history.mjs';
import {releaseSweeps} from './sweeps.mjs';
import {checkedProbes,FIRST_PROBE_DAY} from './probes.mjs';
import {attachPortWindows} from './ports.mjs';

// Only the reviewed numeric data for this one case can ever pass the gate.
// No archived HTTP path, exact timestamp, IP or visitor record is in that file.
const approved='0dfd7761126036eb538f3e764e59eae3f2f3724f1b1774781a19e83123248382';
async function airportReplay(day,text) {
  if(day.day!=='2026-12-25' || !text || typeof text!=='string' || text.length>10000)return;
  const tool=day.bots.find(b=>b.family==='MirendilBot')?.tools.find(t=>t.tool==='flightweather');
  if(!tool)return;
  const bytes=await crypto.subtle.digest('SHA-256',new TextEncoder().encode(text));
  if(Array.from(new Uint8Array(bytes),b=>b.toString(16).padStart(2,'0')).join('')!==approved)return;
  const trace=JSON.parse(text);
  const left=tool.requests-trace.bins.reduce((n,b)=>n+b[1],0);
  if(left===0 || left>=10)return trace;
}

// Tenths of a percent of the 2027-01-01 Free daily reference. The
// analytics estimates are per component. Do not publish identifiers,
// exact resource readings, query counts, timestamps or remaining headroom.
// Preserve values over 100% and missing metrics, including during outages.
export function allowance(row) {
  const pct=(value,limit)=>Number.isSafeInteger(value)&&value>=0?
    Math.round(value/(limit/1000)):null;
  const reads=pct(row.rows_read,5000000),writes=pct(row.rows_written,100000),
    calls=pct(row.invocations,100000);
  if(reads!==null||writes!==null||calls!==null)return {version:1,reads,writes,calls};
}

// Use only finished public projections. The original /public/crawlers
// response does not change. No client-supplied date or release override.
export async function publicTrails(db,now) {
  const {results}=await db.prepare(`SELECT d.day,d.published,t.runs,t.replay,
      u.rows_read,u.rows_written,u.invocations FROM edge_days d
    LEFT JOIN edge_trails t ON t.day=d.day
    LEFT JOIN edge_resource_days u ON u.day=d.day
    WHERE d.day BETWEEN ? AND ? AND d.published IS NOT NULL ORDER BY d.day`)
    .bind(dayOf(now-61*DAY),dayOf(now-2*DAY)).all();
  const days=[];
  for(const row of results) {
    const packet=JSON.parse(row.published);
    if(row.day!==packet.day)throw Error('Mismatched day');
    delete packet.portWindow;
    delete packet.probes;
    delete packet.allowance;
    delete packet.timeGrid;
    delete packet.workerStudy;
    delete packet.workerWindow;
    if(row.day==='2027-01-01'){
      try{
        const item=await db.prepare('SELECT packet FROM edge_worker_windows WHERE day=?').bind(row.day).first();
        if(item)packet.workerWindow=checkedWorkerWindow(JSON.parse(item.packet));
      }catch{console.warn('Withholding unavailable Worker comparison.');}
    }
    const usage=allowance(row);
    if(usage)packet.allowance=usage;
    const replay=await airportReplay(packet,row.replay);
    const saved=row.runs?JSON.parse(row.runs):null;
    if(saved?.day===row.day && saved.workerStudy){
      try {packet.workerStudy=checkedWorkerStudy(saved.workerStudy);}
      catch {console.warn('Withholding invalid Worker timing summary.');}
    }
    if(saved?.day===row.day && saved.timeGrid) {
      try { packet.timeGrid=checkedTimeGrid(saved.timeGrid,packet); }
      catch { console.warn('Withholding invalid hourly summary.'); }
    }
    if(row.day>=FIRST_PROBE_DAY && saved?.day===row.day && saved.probes) {
      try { packet.probes=checkedProbes(saved.probes); }
      catch { console.warn('Withholding invalid request pattern summary.'); }
    }
    if(saved || replay) {
      packet.trails={partial:!saved || !!saved.partial,sampled:!!saved?.sampled,
        runs:releaseSweeps(saved,packet)};
      if(replay)packet.trails.replay=replay;
    }
    days.push(packet);
  }
  try { await attachPortWindows(db,days); }
  catch { console.warn('Host suffix summaries unavailable.'); }
  return {start:FIRST.slice(0,10),through:days.at(-1)?.day??null,days};
}
