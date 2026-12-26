import {firstDay} from './edge-model.mjs';
const DAY=86400000;
const iso=ms=>new Date(ms).toISOString().slice(0,10);
const n=v=>v.toLocaleString('en-CA');
export const patterns={
  sitemap:{label:'Sitemap preference',caseId:'2026-12-25-shapbot',name:'ShapBot',
    rule:'A name reaches at least 90% of listed records and at most 5% of unlisted records in Flight Weather, Gambling Regulator Watch or Lake Profiles.'},
  boundary:{label:'Provincial border',caseId:'2026-12-26-perplexitybot',name:'PerplexityBot',
    rule:'A name reaches at least 80% of Manitoba’s 594 stocking histories and at most 5% of Ontario’s 2,125.'},
  rhythm:{label:'Regular rules checks',caseId:'2026-12-26-riverbot',name:'RiverBot',
    rule:'A name checks robots.txt in at least ten different minutes. The median gap is at least five minutes. Two thirds or more of the gaps fall within 10% of the median or two minutes, whichever is larger.'},
  split:{label:'Different routes',caseId:'2026-12-26-planet-papers',name:'GPTBot & OAI-SearchBot',
    rule:'In one UTC quarter hour, two names each make at least 50 successful page requests. One sends at least 90% to the front page. The other sends at most 60% there and reaches at least ten records. We keep the busiest qualifying block for each pair and tool. This checks the three sitemap directories plus Import Trail, Lightkeeper and Planet Papers.'}
};
export const tools={lakeprofiles:'Lake Profiles',gamblingregulatorwatch:'Gambling Regulator Watch',flightweather:'Flight Weather',
  importtrail:'Import Trail',lightkeeper:'Lightkeeper',planetpapers:'Planet Papers'};
export function fortnight(end) {
  const t=Date.parse(end);
  if (!Number.isFinite(t) || iso(t)!==end || end<firstDay) throw Error('Invalid end date');
  return {start:iso(Math.max(Date.parse(firstDay),t-13*DAY)),end};
}
export function captures(packet,range) {
  if (packet?.version!==1 || packet.start!==range.start || packet.end!==range.end ||
      !Array.isArray(packet.days) || !Array.isArray(packet.cases)) throw Error('Unexpected pattern report');
  const seen=new Map();
  for (const row of packet.days) {
    if (!row || seen.has(row.day) || typeof row.day!=='string' || row.day<range.start || row.day>range.end ||
        iso(Date.parse(row.day))!==row.day || !Number.isSafeInteger(row.through) || row.through<=Date.parse(row.day) ||
        row.through>Date.parse(row.day)+DAY || !Array.isArray(row.signals)) throw Error('Invalid day');
    for (const s of row.signals) {
      if (!Object.hasOwn(patterns,s.kind) || typeof s.family!=='string' ||
          (s.tool!==null && !Object.hasOwn(tools,s.tool)) || typeof s.active!=='boolean' ||
          ![s.firstSeen,s.lastSeen,s.volume,s.metric].every(Number.isSafeInteger) ||
          s.lastSeen>row.through || s.firstSeen>s.lastSeen || (s.lastSeen===row.through)!==s.active)
        throw Error('Invalid match');
    }
    seen.set(row.day,row);
  }
  const result=[];
  for(let t=Date.parse(range.start);t<=Date.parse(range.end);t+=DAY)
    result.push(seen.get(iso(t))??{day:iso(t),missing:true,signals:[]});
  return result;
}
export function filtered(days,kind,name) {
  return days.map(d=>({...d,signals:d.signals.filter(s=>(!kind || kind===s.kind) && (!name || name===s.family || name===s.other))
    .sort((a,b)=>Number(b.active)-Number(a.active)||b.firstSeen-a.firstSeen||b.volume-a.volume)}));
}
export function identity(day,s) {
  return [day,s.kind,s.family,s.other,s.tool].join('|');
}
export function describe(s) {
  const gap=s.metric===100?'100 percentage points':s.metric+' to under '+(s.metric+10)+' percentage points';
  switch(s.kind) {
    case 'sitemap': return n(s.volume)+' distinct records. Coverage of listed pages exceeded unlisted coverage by '+gap+'.';
    case 'boundary': return n(s.volume)+' distinct stocking histories. Manitoba coverage exceeded Ontario coverage by '+gap+'.';
    case 'rhythm': return 'Checks in '+n(s.volume)+' distinct minutes. The median gap was '+n(s.metric)+' minutes.';
    case 'split': return n(s.volume)+' successful page requests in a quarter hour. '+s.family+' sent a greater share to the tool’s front page than '+s.other+' did. The gap was '+gap+'.';
  }
}
