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

// Use only finished public projections. The original /public/crawlers
// response does not change. No client-supplied date or release override.
export async function publicTrails(db,now) {
  const {results}=await db.prepare(`SELECT d.day,d.published,t.runs,t.replay FROM edge_days d
    LEFT JOIN edge_trails t ON t.day=d.day
    WHERE d.day BETWEEN ? AND ? AND d.published IS NOT NULL ORDER BY d.day`)
    .bind(dayOf(now-61*DAY),dayOf(now-2*DAY)).all();
  const days=[];
  for(const row of results) {
    const packet=JSON.parse(row.published);
    if(row.day!==packet.day)throw Error('Mismatched day');
    delete packet.portWindow;
    delete packet.probes;
    const replay=await airportReplay(packet,row.replay);
    const saved=row.runs?JSON.parse(row.runs):null;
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
