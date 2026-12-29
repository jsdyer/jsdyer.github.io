import {productRows,combineTraffic,families} from './traffic-sections.mjs';
import {actionEstimates,weeklyAvailable,actionRank,signalRank,burstRows,burstSorts} from './action-reach.mjs';
import {renderTrafficTrend} from './traffic-trend.mjs';
import {burstLabels} from './ranking-help.mjs';
import {dailyMinutes,minuteLabels,minuteSorts} from './minute-rankings.mjs';
import {isBreakdown,modeOf} from './traffic-filter.mjs';

// Derived from the owner's counts. Use the aggregate overlap report, never sum per-tool reach.
const valid = n => Number.isSafeInteger(n) && n >= 0;
const byTool = rows => new Map((Array.isArray(rows) ? rows : []).map(r => [r.tool,r]));
const n = value => value.toLocaleString("en-CA");
const signed = value => (value > 0 ? "+" : value < 0 ? "−" : "") + n(Math.abs(value));
const pct = value => value.toLocaleString("en-CA",{style:"percent",maximumFractionDigits:1});
const ratio = value => value.toLocaleString("en-CA",{minimumFractionDigits:1,maximumFractionDigits:1});
const orderViews = (a,b) => b.views-a.views || a.title.localeCompare(b.title,"en-CA");

// Reach is optional. Keep a valid covered count when the estimate is capped,
// but never pick one of two conflicting samples for the same counter.
export function viewEstimates(samples) {
  const rows=new Map(), seen=new Set();
  if(!Array.isArray(samples))return rows;
  for(const item of samples){
    const {tool,measured,estimate}=item||{};
    if(typeof tool!=='string'||!tool)continue;
    if(seen.has(tool)){rows.delete(tool);continue;}
    seen.add(tool);
    if(valid(measured)&&measured>0&&(estimate===null||valid(estimate)&&estimate>0&&estimate<=measured))
      rows.set(tool,{measured,estimate});
  }
  return rows;
}

// First-input reports are counted when the interaction happens. A page can
// have opened before this window, so never divide these by openings or use
// them to infer which pageviews belonged to people.
const omitted = new Set(["noticeguide","pwncheck-kanon","site"]);
function inputs(metrics) {
  const {interactions, interactionsBegan} = metrics;
  if (!Array.isArray(interactions) || !Number.isFinite(Date.parse(interactionsBegan))) return null;
  const result = new Map();
  for (const row of interactions) {
    if (!row?.tool || typeof row.tool!=="string" || omitted.has(row.tool) || result.has(row.tool) || !valid(row.views)) return null;
    result.set(row.tool,row.views);
  }
  return result;
}

export function toolTraffic(metrics, tools, sections=false) {
  // Interactions belong to filtered opens. Including them in a narrow
  // ranking adds unrelated tools with no automation or refreshes at all.
  const interactions=isBreakdown(modeOf(metrics)) ? null : inputs(metrics);
  const actions=actionEstimates(metrics), review=burstRows(metrics);
  const views = byTool(metrics.tools);
  views.delete("site");
  const recent = Boolean(metrics.hours || metrics.days === 1);
  const weekly=!recent && metrics.days>1&&metrics.days<=7&&Array.isArray(metrics.weekViews);
  const reach = viewEstimates(recent ? metrics.reach : weekly?metrics.weekViews:[]);
  const breakdown = byTool(metrics.breakdown);
  const minuteSummary=dailyMinutes(metrics);
  const compare = metrics.compare === true;
  // Use each tool's own busiest interval in the selected series. One UTC
  // day, or a buffer with only five minutes, has nothing to compare with.
  const daily = !metrics.hours && valid(metrics.days) && metrics.days>1 &&
    metrics.available_from!==null && (!metrics.available_from || metrics.available_from<metrics.through) &&
    (!metrics.screening?.began || metrics.screening.began.slice(0,10)<metrics.through);
  const individual = [...new Set([...tools.keys(), ...views.keys(), ...(interactions?.keys()||[]), ...(actions?.keys()||[])])].map(id => {
    const count = views.get(id)?.views || 0;
    const row = breakdown.get(id), sample = reach.get(id);
    const measured = sample?.measured <= count ? sample.measured : 0;
    const estimate = measured ? sample.estimate : null;
    const paired = compare && valid(row?.earlier) && valid(row?.later) && row.earlier+row.later <= count;
    const pulse = count ? minutePulse(row?.minutes,count,metrics) : null;
    const peak=valid(row?.peak) && row.peak <= count ? row.peak : null;
    const outsidePeak = pulse?.covered>5 && pulse.five!==null ? count-pulse.five :
      daily && peak>0 && peak>=Math.ceil(count/metrics.days) ? count-peak : null;
    const inputCount=interactions && !omitted.has(id) ? interactions.get(id) || 0 : null;
    const burst=review?.get(id);
    return {actionIps:null,actionSignals:null,...actions?.get(id),kept:null,keptIps:null,keptActionIps:null,
      ...(burst&&burst.held+burst.kept===count?burst:{}),inputs:inputCount,pulse,activeMinutes:pulse?.active??null,fiveViews:pulse?.five??null,
      minutePeak:null,outsideFive:null,...minuteSummary.get(id),
      id, title:tools.get(id)?.title || id, subject:tools.get(id)?.genre || "Other or unlisted",
      views:count, measured, estimate, minutes:row?.minutes, perIp:estimate ? measured/estimate : null,
      peak,outsidePeak,
      earlier:paired ? row.earlier : null, later:paired ? row.later : null,
      delta:paired ? row.later-row.earlier : null};
  }).sort(orderViews);
  const parents=families(tools);
  const rows=sections ? individual.map(r=>parents.has(r.id)?{...r,title:r.title+" · Main section"}:r) :
    productRows(individual,tools,'id',parts=>combineTraffic(parts,metrics,minutePulse)).sort(orderViews);
  const total = key => rows.reduce((sum,r)=>sum+(r[key]||0),0);
  const active = rows.filter(r=>r.views);
  // The Worker measures overlap by counter ID, before products are grouped.
  // Several active sections may share addresses. Keep that measurement at
  // the original level without attaching section estimates to product rows.
  const overlap=recent ? audience(metrics.breadth,individual.filter(r=>r.views)) : null;
  const separate=overlap && [...parents.values()].some(ids=>ids.slice(1).some(id=>views.get(id)?.views));
  const breadth=separate && !sections ? null : overlap;
  if(breadth) for(const row of active) row.overlap=breadth.entries.get(row.id);
  return {rows, active, breadth,sectionBreadth:separate?overlap:null,bySection:sections,
    recent,weekly,hasMinuteSummary:minuteSummary.size>0,
    hasActions:Boolean(actions),hasActionIps:Boolean(actions&&(recent||weeklyAvailable(metrics,actions))),
    hasReview:active.some(r=>r.kept!==null)||Boolean(weekly&&modeOf(metrics)==='opens'&&Array.isArray(metrics.burstReview)),
    hasInputs:Boolean(interactions),interactionTotal:total("inputs"), hasPulse:active.some(r=>r.pulse), compare:compare && active.length>0 && active.every(r=>r.delta!==null),
    total:total("views"), measured:total("measured"), earlier:total("earlier"), later:total("later"),
    leaders:active.slice(0,5).reduce((sum,r)=>sum+r.views,0),
    outsideLabel:active.some(r=>r.outsidePeak!==null) ? (metrics.hours?"Outside busiest 5 min":"Outside busiest day") : null,
    peak:breakdown.size>0 && metrics.days!==1, available:weekly||Array.isArray(metrics.reach)};
}

// Counts only. Decline incomplete or contradictory summaries.
export function audience(b,rows) {
  if(!b || !valid(b.measured) || !b.measured || !valid(b.total) || !b.total ||
     b.total>b.measured || !Array.isArray(b.bands) || b.bands.length!==5 ||
     !b.bands.every(valid) || b.bands.reduce((n,x)=>n+x,0)!==b.total ||
     !valid(b.singleTools) || !valid(b.singleAudience) || b.singleAudience>b.singleTools ||
     b.singleAudience>b.total || !Array.isArray(b.rows)) return null;
  const entries=byTool(b.rows), counts=new Map(rows.map(r=>[r.id,r.views]));
  let covered=0,only=0,one=0;
  if(entries.size!==b.rows.length)return null;
  for(const [tool,item] of entries) {
    if(!counts.has(tool) || !valid(item.measured) || item.measured>counts.get(tool) ||
       !valid(item.only) || !valid(item.other) || !item.measured || !item.only&&!item.other ||
       item.only+item.other>item.measured || item.other>b.total-b.bands[0]) return null;
    covered+=item.measured; only+=item.only;
    if(item.measured===counts.get(tool)&&item.only+item.other===1)one++;
  }
  return covered===b.measured && only===b.bands[0] && one===b.singleTools ? {...b,entries} : null;
}

// One slot is counted once per tool, however many times that IP loaded it.
// Use only the common overlap estimate, never add separate reach estimates.
export function viewMix(b) {
  if(!b?.total || !b.measured || !Array.isArray(b.rows))return null;
  const pairs=b.rows.reduce((sum,r)=>sum+r.only+r.other,0);
  // The number of IP/tool combinations must fit the occupied bands.
  const [one,two,few,several,many]=b.bands;
  const lower=one+2*two+3*few+6*several+11*many;
  const upper=one+2*two+5*few+10*several+b.rows.length*many;
  if(!valid(pairs)||pairs<lower||pairs>upper||pairs>b.measured||pairs<b.total||
      pairs>b.rows.length*b.total)return null;
  return {first:b.total,additional:pairs-b.total,repeats:b.measured-pairs,
    toolsPerIp:pairs/b.total,viewsPerToolIp:b.measured/pairs};
}

// Count activity in the existing sparse minute totals. A five-minute window
// need not start at a multiple of five. No inference about session length.
export function minutePulse(minutes,views,metrics) {
  if (!Number.isInteger(metrics.hours) || metrics.hours<1 || metrics.hours>48 ||
      !minutes || typeof minutes!=='object' || Array.isArray(minutes) || !valid(views) || !views) return null;
  const from=Date.parse(metrics.from)/60000, end=Date.parse(metrics.through)/60000;
  const start=Math.max(from,Date.parse(metrics.available_from)/60000);
  if (!valid(start)||!valid(end)||!valid(from)||end-from!==metrics.hours*60||end<=start) return null;
  const width=metrics.hours*5, bins=Array.from({length:12},(_,i)=>from+(i+1)*width<=start?null:0);
  // Valid UTC minute keys are canonical integer indices, enumerated in order.
  let sum=0,left=0,peak=0,at=null,total=0;
  const active=[];
  for (const [key,v] of Object.entries(minutes)) {
    const m=Number(key);
    if (!valid(v)||!valid(m)||String(m)!==key||m<start||m>=end||m<=active.at(-1)) return null;
    if (!v) continue;
    active.push(m);
    total+=v;
    bins[Math.floor((m-from)/width)]+=v;
    sum+=v;
    while (active[left]<=m-5) sum-=minutes[active[left++]];
    if(sum>peak && end-start>=5) {
      peak=sum;
      at=Math.max(start,m-4);
    }
  }
  return total===views ? {active:active.length,covered:end-start,five:at===null?null:peak,at,bins,width} : null;
}

export function orderTraffic(rows, key) {
  if (key === "title") return rows.sort((a,b)=>a.title.localeCompare(b.title,"en-CA"));
  const field=key==="loss" ? "delta" : key;
  return rows.sort((a,b) => (a[field]===null)-(b[field]===null) ||
    (key==="loss" ? a[field]-b[field] : b[field]-a[field]) || orderViews(a,b));
}

function make(tag, text, cls) {
  const node=document.createElement(tag);
  if (text!==undefined) node.textContent=text;
  if (cls) node.className=cls;
  return node;
}
function metric(label,value,detail) {
  const card=make("div");
  card.append(make("span",label),make("strong",value),make("small",detail));
  return card;
}
function half(hours) {
  if (!hours) return "Yesterday vs. the day before (UTC)";
  const length = hours === 1 ? "30 min" : hours/2 + " h";
  return "Last " + length + " vs. previous " + length;
}

function renderViewMix(block,b,unit) {
  const mix=viewMix(b);
  if(!mix)return;
  const box=make("div",undefined,"view-mix");
  const title=make("h4","What made up the "+n(b.measured)+" covered "+(b.measured===1?"view?":"views?"));
  const stack=make("div",undefined,"mix-stack");
  stack.setAttribute("aria-hidden","true");
  const legend=make("div",undefined,"mix-legend");
  for(const [name,key] of [["First "+unit+" per IP","first"],["Additional "+unit+"s","additional"],["Same-"+unit+" repeats","repeats"]]) {
    const value=mix[key];
    const part=make("i",undefined,"mix-"+key);
    part.style.flexGrow=String(value);
    stack.append(part);
    const entry=make("div",undefined,"mix-"+key);
    entry.append(make("span",name),make("strong","≈"+n(value)),make("small",pct(value/b.measured)));
    legend.append(entry);
  }
  box.append(title,stack,legend,
    make("p",ratio(mix.toolsPerIp)+" distinct "+unit+"s per estimated IP · "+ratio(mix.viewsPerToolIp)+" views per "+unit+" opened by an IP"),
    make("small","Each estimated IP contributes one first view in this window. A different "+unit+" adds one more. A repeat means another counted view of that "+unit+" from the same estimated IP. It could come from a return visit or someone else on shared Wi-Fi. This estimate cannot identify reloads."));
  block.append(box);
}

function audienceView(report,metrics) {
  const b=report.sectionBreadth??report.breadth;
  const unit=report.sectionBreadth?"section":"tool";
  const block=make("section",undefined,"audience-split");
  block.append(make("h4","How many IPs opened more than one "+unit+"?"));
  if(report.sectionBreadth)block.append(make("p","This counts standalone tools and sections separately. An IP that opens two sections of the same tool appears in the two-section group."));
  if(!b) {
    block.append(make("p",metrics.breadth?.crowded ? "Too many addresses for a reliable overlap estimate." :
      "No overlap measurements yet for this period. Earlier per-tool totals cannot be combined."));
    return block;
  }
  const shared=b.total-b.bands[0];
  const head=make("div",undefined,"audience-head");
  head.append(make("strong","≈"+n(b.total)+" distinct IPs across "+n(b.rows.length)+" "+unit+(b.rows.length===1?"":"s")),
    make("span",n(shared)+" opened multiple "+unit+"s · "+pct(shared/b.total)));
  block.append(head);
  const chart=make("div",undefined,"audience-bars");
  b.bands.forEach((count,i)=>{
    const row=make("div");
    const track=make("div",undefined,"audience-track"),fill=make("i");
    fill.style.width=(100*count/b.total)+"%";
    track.append(fill);
    row.append(make("span",["1 "+unit+" only","2 "+unit+"s","3–5 "+unit+"s","6–10 "+unit+"s","11+ "+unit+"s"][i]),track,make("b",n(count)));
    chart.append(row);
  });
  block.append(chart);
  if(b.singleTools>1) {
    const same=b.singleAudience===1 ? "One estimated IP accounts for all of them." :
      b.singleTools===b.singleAudience ? "Each appears to have a different IP." :
      "Some IPs appear on several of those rows.";
    block.append(make("p","Of the "+n(b.singleTools)+" fully covered "+unit+"s with one estimated IP each, we counted about "+
      n(b.singleAudience)+" distinct "+(b.singleAudience===1?"IP":"IPs")+" in total. "+same,"audience-example"));
  }
  renderViewMix(block,b,unit);
  const note=make("small","Overlap covers "+n(b.measured)+" of "+n(report.total)+" tool views. "+
    (b.measured<report.total ? "Partial period. Missing views could change the split. " : "")+
    "“Only here” and “also elsewhere” refer to the measured "+unit+"s in this window. Several people may share Wi-Fi. A network change can count twice. Bots and counter collisions can affect the estimates.");
  block.append(note);
  return block;
}

export function trafficSummary(target, report, metrics, jump) {
  const {active,total,leaders,recent,compare,earlier,later}=report;
  const box=make("div",undefined,"traffic-summary");
  const cards=make("div",undefined,"traffic-cards");
  const title=({opens:"Tool opens",automation:"Flagged tool views",reloads:"Tool refreshes"})[modeOf(metrics)];
  cards.append(metric(title || "Tool pageviews",n(total),n(active.length)+" active "+(active.length===1?"tool":"tools")));
  if (total) {
    const lead=active[0];
    cards.append(metric("Top "+Math.min(5,active.length)+" share",pct(leaders/total),
      lead.title+" leads at "+pct(lead.views/total)));
  }
  if (compare) {
    const up=orderTraffic([...active],"delta")[0];
    cards.append(metric("Change in tool views",signed(later-earlier),n(earlier)+" → "+n(later)),
      metric("Biggest gain",up.delta>0 ? signed(up.delta) : "—",up.delta>0 ? up.title : "No increases"));
  }
  if (report.hasInputs) cards.append(metric("First interactions",n(report.interactionTotal),
    "Across "+n(report.rows.filter(r=>r.inputs).length)+" tools · Separate from views"));
  box.append(cards);
  if (compare) box.append(make("small",half(metrics.hours)+". Change is measured in pageviews."));
  const scope=make("div",undefined,"reach-scope");
  if (recent||report.weekly) {
    let label="No tool views recorded.";
    if (total) label=report.available ? "IP estimates cover "+n(report.measured)+" of "+n(total)+" tool views." :
      "IP estimates are unavailable. Pageviews are still shown.";
    scope.append(make("strong",label));
    if (total && report.available && report.measured<total) {
      scope.classList.add("partial");
      scope.append(make("span",(metrics.screening||report.weekly ? "" : "Counting began Dec 23, 2026 at 06:55 UTC. ")+"Only covered views contribute to IP counts and averages. Some views lack a signal."));
    }
  } else {
    const button=make("button","Show 48-hour IP estimates");
    button.type="button";
    button.addEventListener("click",jump);
    scope.append(button,make("span","Choose up to 7 UTC days for approximate addresses per tool. Daily counts continue after the temporary marks expire."));
  }
  box.append(scope);
  if(recent && total)box.append(audienceView(report,metrics));
  target.append(box);
}

export function trafficFields(report,metrics) {
  const label=({opens:"Opens",automation:"Flagged views",reloads:"Refreshes"})[modeOf(metrics)] || "Pageviews";
  const columns=["Tool",label];
  const sorts=[["views","Most "+label.toLowerCase()]];
  if(report.outsideLabel)sorts.push(["outsidePeak",report.outsideLabel]);
  if (report.hasInputs) {
    columns.push("First interactions");
    sorts.push(["inputs","Most first interactions"]);
  }
  if (report.recent||report.weekly) {
    columns.push("Est. unique IPs","Views / IP");
    sorts.push(["estimate","Most unique IPs"],["perIp","Most views per IP"]);
  }
  if(report.hasReview){
    columns.push("Outside suspicious bursts");
    sorts.push(...burstSorts);
  }
  if(report.hasActions)sorts.push(["actionSignals",signalRank]);
  if(report.hasActions&&!report.hasActionIps)columns.push("First meaningful actions");
  if (report.hasActionIps) {
    columns.push("IPs with a meaningful action");
    sorts.push(["actionIps",actionRank]);
  }
  if (report.compare) {
    columns.push("Change");
    sorts.push(["delta","Biggest gains"],["loss","Biggest drops"]);
  }
  if (report.peak) {
    columns.push(metrics.hours ? "Peak minute" : "Peak day");
    sorts.push(["peak",metrics.hours ? "Busiest minute" : "Busiest day"]);
  }
  if(report.hasMinuteSummary) {
    columns.push("Active minutes");
    sorts.push(...minuteSorts);
  } else if(report.hasPulse) {
    columns.push("Active minutes");
    sorts.push(["activeMinutes","Most active minutes"]);
    if(report.active.some(r=>r.fiveViews!==null))sorts.push(["fiveViews","Busiest five minutes"]);
  }
  if(report.outsideLabel)columns.push(report.outsideLabel);
  columns.push("Share of tool views");
  sorts.push(["title","Tool name"]);
  return {columns,sorts};
}

export function trafficCells(r,link,report,order) {
  const cells=[link,n(r.views)];
  if (report.hasInputs) cells.push(r.inputs===null ? "—" : n(r.inputs));
  if (report.recent||report.weekly) {
    const unique=make("span",r.estimate ? "≈"+n(r.estimate) : "—","ip-estimate");
    if (r.measured && !r.estimate) unique.append(make("small",r.sections ? "See sections":"Limit reached"));
    else if (r.measured && r.measured<r.views) unique.append(make("small",n(r.measured)+(r.measured===1?" view covered":" views covered")));
    if(r.overlap) {
      unique.append(make("small","≈"+n(r.overlap.only)+" only here","unique-alone"),
        make("small","≈"+n(r.overlap.other)+" also elsewhere","unique-shared"));
      if(r.overlap.measured<r.views) unique.append(make("small","Split covers "+n(r.overlap.measured)+" views"));
    }
    cells.push(unique,r.perIp ? ratio(r.perIp) : "—");
  }
  if(report.hasReview){
    const kept=make("span",r.kept===null?"—":"","ip-estimate burst-check");
    if(r.kept!==null) {
      const [primary,...secondary]=burstLabels(r,order);
      kept.append(make("strong",primary),make("small",secondary.join(" · ")),make("small",n(r.held)+" set aside"));
    }
    cells.push(kept);
  }
  if (report.hasActions) {
    const byCount=order==="actionSignals"&&report.hasActionIps;
    const ips=r.actionIps===null?"—":r.actionIps?"≈"+n(r.actionIps):"0";
    const total=r.actionSignals===null?"—":n(r.actionSignals);
    const first=total+(r.actionSignals===1?" first action":" first actions");
    const addresses=ips+(r.actionIps===1?" action IP":" action IPs");
    const action=make("span",!report.hasActionIps?total:byCount&&r.actionSignals!==null?first:
      r.actionIps===null?"—":addresses,"ip-estimate action-ips");
    if (r.actionOpens!==undefined) {
      if(report.hasActionIps){
        action.append(make("small",byCount?addresses:first));
        if(r.weekCovered!==undefined&&r.weekCovered<r.actionSignals)action.append(make("small",n(r.weekCovered)+" with IP coverage"));
        else if(r.actionSignals && r.actionIps===null)action.append(make("small","Estimate unavailable"));
      }
      action.append(make("small",n(r.actionOpens)+(r.actionOpens===1?" open covered":" opens covered")));
    }
    cells.push(action);
  }
  if (report.compare) {
    const change=make("span",r.delta===null ? "—" : signed(r.delta),r.delta>0 ? "gain" : r.delta<0 ? "drop" : "");
    if (r.delta!==null) change.append(make("small",n(r.earlier)+" → "+n(r.later)));
    cells.push(change);
  }
  if (report.peak) cells.push(r.peak===null ? "—" : n(r.peak));
  if(report.hasMinuteSummary) {
    const selected=minuteSorts.some(([key])=>key===order);
    const cell=make("span","—",selected?"minute-summary selected":"minute-summary");
    if(r.activeMinutes!==null) {
      const [first,...rest]=minuteLabels(r,order);
      cell.textContent=first;
      for(const label of rest)cell.append(make("small",label));
    }
    cells.push(cell);
  } else if(report.hasPulse) cells.push(r.pulse ? pulseCell(r) : "—");
  if(report.outsideLabel) {
    const cell=make("span",r.outsidePeak===null ? "—" : n(r.outsidePeak)+" ","outside-peak");
    if(r.outsidePeak!==null)cell.append(make("small",pct(r.outsidePeak/r.views)+" of "+n(r.views)));
    cells.push(cell);
  }
  const share=make("span",report.total ? pct(r.views/report.total) : "—","tool-share");
  if (r.views) share.style.setProperty("--share",100*r.views/report.total+"%");
  cells.push(share);
  return cells;
}

function pulseCell(row) {
  const {active,covered,five,bins,width}=row.pulse;
  const box=make("span",n(active)+" / "+n(covered),"minute-pulse");
  const chart=make("span",undefined,"pulse-strip");
  const high=Math.max(...bins);
  chart.setAttribute("role","img");
  chart.setAttribute("aria-label","Pageviews in "+width+"-minute intervals, oldest first. "+bins.map(k=>k===null?"No coverage":n(k)).join(", "));
  for(const value of bins){
    const bar=make("i",undefined,value===null?"gap":value?"loaded":"empty");
    if(value)bar.style.height=(12+88*value/high)+"%";
    bar.title=value===null?"No coverage":n(value)+(value===1?" view":" views");
    chart.append(bar);
  }
  box.append(chart);
  if(five!==null)box.append(make("small",n(five)+" in 5 min"));
  return box;
}

// A rolling hour can straddle two clock hours. Scan all complete 60-minute
// windows once, on demand, and keep the earliest maximum on a tie.
export function busyHour(row, metrics) {
  const start=Math.max(Date.parse(metrics.from),Date.parse(metrics.available_from))/60000;
  const end=Date.parse(metrics.through)/60000;
  if (!Number.isInteger(start) || !Number.isInteger(end) || end<=start || end-start>2880 || !row.minutes) return null;
  const width=Math.min(60,end-start);
  let sum=0, best=0, at=start, total=0, active=0;
  for(let i=start; i<end; i++) {
    const views=row.minutes[i] ?? 0;
    if (!valid(views)) return null;
    total+=views;
    if (views) active++;
    sum+=views;
    if (i>=start+width) sum-=row.minutes[i-width] || 0;
    if (i>=start+width-1 && sum>best) { best=sum; at=i-width+1; }
  }
  return total===row.views && best ? {at,width,best,active} : null;
}

const stamp = minute => new Date(minute*60000).toISOString().slice(0,16).replace("T"," ");
export function addBusyHour(tr,row,metrics) {
  if (!metrics.hours || !row.minutes || !row.views) return;
  const action=make("button","Busiest hour","hour-button");
  action.type="button";
  action.setAttribute("aria-label","Busiest hour for "+row.title);
  action.setAttribute("aria-expanded","false");
  tr.cells[0].append(action);
  let details;
  action.addEventListener("click",()=>{
    if (details) {
      details.remove();
      details=null;
      action.setAttribute("aria-expanded","false");
      return;
    }
    action.setAttribute("aria-expanded","true");
    details=make("tr",undefined,"hour-row");
    const cell=make("td");
    cell.colSpan=tr.cells.length;
    details.append(cell);
    tr.after(details);
    const span=busyHour(row,metrics);
    if (!span) {
      cell.append(make("span","The minute totals are incomplete. Refresh reports to try again."));
      return;
    }
    const {at,width,best,active}=span;
    const period=width===60 ? "Busiest 60 minutes" : width+" covered minutes";
    cell.append(make("strong",period+" · "+n(best)+" of "+n(row.views)+" views ("+pct(best/row.views)+")"),
      make("p",stamp(at)+" to "+stamp(at+width)+" UTC. Across the selected period, "+row.title+" recorded views in "+n(active)+(active===1?" minute.":" minutes.")));
    if(row.pulse?.five) {
      const {five,at:start}=row.pulse;
      cell.append(make("p","Busiest five minutes in the full report · "+stamp(start)+" to "+stamp(start+5)+
        " UTC · "+n(five)+" of "+n(row.views)+" views ("+pct(five/row.views)+")."));
    }
    const rows=Array.from({length:width},(_,i)=>({label:stamp(at+i),views:row.minutes[at+i]||0}));
    if (width>1) renderTrafficTrend(cell,rows,{rolling:true,minutes:1,through:stamp(at+width),tool:row.title});
  });
}
