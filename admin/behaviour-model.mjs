// Owner snapshots have unsuppressed counts. Never substitute the delayed public feed.
import {firstDay} from './edge-model.mjs';

const dayMs=86400000;
const iso=t=>new Date(t).toISOString().slice(0,10);
export function weekEnding(end) {
  const t=Date.parse(end);
  if (!Number.isFinite(t) || iso(t)!==end || end<firstDay) throw Error('Choose a UTC date from '+firstDay+' onwards.');
  const start=iso(Math.max(Date.parse(firstDay),t-6*dayMs));
  return {start,end};
}

// Frozen sitemap and directory populations from the 25 December 2026 study.
export const directories={
  flightweather:{title:'Flight Weather · airports',listed:489,unlisted:2880},
  gamblingregulatorwatch:{title:'Gambling Regulator Watch · operators',listed:186,unlisted:4217},
  lakeprofiles:{title:'Lake Profiles · stocking',listed:2527,unlisted:192}
};
export const feeds={latest:'Latest updates',news:'News',notes:'Field notes'};
export const formats={html:'HTML',json:'JSON',csv:'CSV',xml:'XML',download:'Downloads',other:'Other'};

const count=n=>Number.isSafeInteger(n) && n>=0;
const name=s=>typeof s==='string' && s.length>0 && s.length<=128;
const object=o=>o && typeof o==='object' && !Array.isArray(o);
function check(condition) {
  if (!condition) throw Error('Incomplete or inconsistent crawler data. Refresh to try again.');
}
function checkBot(b) {
  check(name(b?.family) && [b.requests,b.bytes,b.success,b.redirects].every(count) &&
    b.success+b.redirects<=b.requests && object(b.status) && object(b.formats) &&
    object(b.directories) && object(b.feeds));
  for (const value of [...Object.values(b.status),...Object.values(b.formats)]) check(count(value));
  for (const [key,c] of Object.entries(b.directories)) {
    check(Object.hasOwn(directories,key) && [c?.listed,c?.unlisted,c?.hits,c?.distinct,c?.repeats].every(count) &&
      c.listed<=directories[key].listed && c.unlisted<=directories[key].unlisted &&
      c.listed+c.unlisted===c.distinct && c.hits===c.distinct+c.repeats &&
      (c.returning==null || count(c.returning) && c.returning<=c.distinct) &&
      (c.medianReturn==null || Number.isFinite(c.medianReturn) && c.medianReturn>=0));
  }
  for (const [key,f] of Object.entries(b.feeds)) {
    check(Object.hasOwn(feeds,key) && count(f?.checks) && Array.isArray(f.bins) &&
      f.bins.length===24 && f.bins.every(count) && (f.median==null || Number.isFinite(f.median) && f.median>=0));
  }
}

export function calendar(data,{start,end}) {
  check(data?.version===1 && Array.isArray(data.days));
  const days=new Map();
  for (const day of data.days) {
    const time=Date.parse(day?.day);
    check(Number.isFinite(time) && day.day===iso(time) && day.day>=start && day.day<=end && !days.has(day.day) &&
      Date.parse(day.from)>=time && Date.parse(day.from)<Date.parse(day.through) && Date.parse(day.through)<=time+dayMs &&
      Number.isFinite(Date.parse(day.captured)) && [day.closed,day.partial,day.previous,day.sampled].every(x=>typeof x==='boolean') &&
      Array.isArray(day.bots) && Array.isArray(day.races));
    const names=new Set();
    for (const bot of day.bots) {
      checkBot(bot);
      check(!names.has(bot.family));
      names.add(bot.family);
    }
    for (const r of day.races) check(name(r?.family) && name(r.tool) && /^[a-z0-9]+(?:-[a-z0-9]+)*$/.test(r.tool) &&
      count(r.minutes) && Number.isFinite(Date.parse(r.since)));
    days.set(day.day,day);
  }
  const rows=[];
  for (let t=Date.parse(start); t<=Date.parse(end); t+=dayMs) {
    const day=iso(t);
    rows.push(days.get(day) || {day,missing:true});
  }
  return rows;
}

export function gapLabel(key,c) {
  if (c.unlisted<100) return '';
  if (!c.listed) return 'Complete gap';
  const ref=directories[key];
  // Use exact coverage before rounding the percentages on screen.
  return (c.unlisted*ref.listed-c.listed*ref.unlisted)*10>=3*ref.listed*ref.unlisted?'Wide gap':'';
}

export function firstVisits(days,family) {
  const races=new Map();
  for (const day of days) for (const hit of day.races || []) {
    const key=hit.tool+' '+hit.since;
    if (!races.has(key)) races.set(key,new Map());
    const names=races.get(key);
    if (!names.has(hit.family) || hit.minutes<names.get(hit.family).minutes) names.set(hit.family,hit);
  }
  const result=[];
  for (const names of races.values()) {
    const rows=[...names.values()].sort((a,b)=>a.minutes-b.minutes || a.family.localeCompare(b.family));
    let place=1;
    rows.forEach((r,i)=>{
      if (i && r.minutes!==rows[i-1].minutes) place=i+1;
      // Filtering a name does not promote it to first place.
      if (!family || r.family===family) result.push({...r,place});
    });
  }
  return result.sort((a,b)=>b.since.localeCompare(a.since) || a.tool.localeCompare(b.tool) || a.place-b.place);
}
