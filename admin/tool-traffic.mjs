import {renderTrafficTrend} from './traffic-trend.mjs';

// Derived from the owner's counts. Use the aggregate overlap report, never sum per-tool reach.
const valid = n => Number.isSafeInteger(n) && n >= 0;
const byTool = rows => new Map((Array.isArray(rows) ? rows : []).map(r => [r.tool,r]));
const n = value => value.toLocaleString("en-CA");
const signed = value => (value > 0 ? "+" : value < 0 ? "−" : "") + n(Math.abs(value));
const pct = value => value.toLocaleString("en-CA",{style:"percent",maximumFractionDigits:1});
const ratio = value => value.toLocaleString("en-CA",{minimumFractionDigits:1,maximumFractionDigits:1});
const orderViews = (a,b) => b.views-a.views || a.title.localeCompare(b.title,"en-CA");

export function toolTraffic(metrics, tools) {
  const views = byTool(metrics.tools);
  views.delete("site");
  const recent = Boolean(metrics.hours || metrics.days === 1);
  const reach = byTool(recent ? metrics.reach : []);
  const breakdown = byTool(metrics.breakdown);
  const compare = metrics.compare === true;
  const rows = [...new Set([...tools.keys(), ...views.keys()])].map(id => {
    const count = views.get(id)?.views || 0;
    const row = breakdown.get(id), sample = reach.get(id);
    const measured = valid(sample?.measured) && sample.measured <= count ? sample.measured : 0;
    const estimate = valid(sample?.estimate) && sample.estimate && sample.estimate <= measured ? sample.estimate : null;
    const paired = compare && valid(row?.earlier) && valid(row?.later) && row.earlier+row.later <= count;
    return {id, title:tools.get(id)?.title || id, subject:tools.get(id)?.genre || "Other or unlisted",
      views:count, measured, estimate, minutes:row?.minutes, perIp:estimate ? measured/estimate : null,
      peak:valid(row?.peak) && row.peak <= count ? row.peak : null,
      earlier:paired ? row.earlier : null, later:paired ? row.later : null,
      delta:paired ? row.later-row.earlier : null};
  }).sort(orderViews);
  const total = key => rows.reduce((sum,r)=>sum+(r[key]||0),0);
  const active = rows.filter(r=>r.views);
  const breadth=recent ? audience(metrics.breadth,active) : null;
  if(breadth) for(const row of active) row.overlap=breadth.entries.get(row.id);
  return {rows, active, breadth, recent, compare:compare && active.length>0 && active.every(r=>r.delta!==null),
    total:total("views"), measured:total("measured"), earlier:total("earlier"), later:total("later"),
    leaders:active.slice(0,5).reduce((sum,r)=>sum+r.views,0),
    peak:breakdown.size>0 && metrics.days!==1, available:Array.isArray(metrics.reach)};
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

function audienceView(report,metrics) {
  const b=report.breadth;
  const block=make("section",undefined,"audience-split");
  block.append(make("h4","How many IPs opened more than one tool?"));
  if(!b) {
    block.append(make("p",metrics.breadth?.crowded ? "Too many addresses for a reliable overlap estimate." :
      "No overlap measurements yet for this period. Earlier per-tool totals cannot be combined."));
    return block;
  }
  const shared=b.total-b.bands[0];
  const head=make("div",undefined,"audience-head");
  head.append(make("strong","≈"+n(b.total)+" distinct IPs across "+n(b.rows.length)+(b.rows.length===1?" tool":" tools")),
    make("span",n(shared)+" opened multiple tools · "+pct(shared/b.total)));
  block.append(head);
  const chart=make("div",undefined,"audience-bars");
  b.bands.forEach((count,i)=>{
    const row=make("div");
    const track=make("div",undefined,"audience-track"),fill=make("i");
    fill.style.width=(100*count/b.total)+"%";
    track.append(fill);
    row.append(make("span",["1 tool only","2 tools","3–5 tools","6–10 tools","11+ tools"][i]),track,make("b",n(count)));
    chart.append(row);
  });
  block.append(chart);
  if(b.singleTools>1) {
    const same=b.singleAudience===1 ? "One estimated IP accounts for all of them." :
      b.singleTools===b.singleAudience ? "Each appears to have a different IP." :
      "Some IPs appear on several of those rows.";
    block.append(make("p","Of the "+n(b.singleTools)+" fully covered tools with one estimated IP each, we counted about "+
      n(b.singleAudience)+" distinct "+(b.singleAudience===1?"IP":"IPs")+" in total. "+same,"audience-example"));
  }
  const note=make("small","Overlap covers "+n(b.measured)+" of "+n(report.total)+" tool views. "+
    (b.measured<report.total ? "Partial period. Missing views could change the split. " : "")+
    "“Only here” and “also elsewhere” refer to the measured tools in this window. Several people may share Wi-Fi. A network change can count twice. Bots and counter collisions can affect the estimates.");
  block.append(note);
  return block;
}

export function trafficSummary(target, report, metrics, jump) {
  const {active,total,leaders,recent,compare,earlier,later}=report;
  const box=make("div",undefined,"traffic-summary");
  const cards=make("div",undefined,"traffic-cards");
  cards.append(metric("Tool pageviews",n(total),n(active.length)+" active "+(active.length===1?"tool":"tools")));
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
  box.append(cards);
  if (compare) box.append(make("small",half(metrics.hours)+". Change is measured in pageviews."));
  const scope=make("div",undefined,"reach-scope");
  if (recent) {
    let label="No tool views recorded.";
    if (total) label=report.available ? "IP estimates cover "+n(report.measured)+" of "+n(total)+" tool views." :
      "IP estimates are unavailable. Pageviews are still shown.";
    scope.append(make("strong",label));
    if (total && report.available && report.measured<total) {
      scope.classList.add("partial");
      scope.append(make("span","Counting began Dec 23, 2026 at 06:55 UTC. Only covered views contribute to IP counts and averages. Some views lack a signal."));
    }
  } else {
    const button=make("button","Show 48-hour IP estimates");
    button.type="button";
    button.addEventListener("click",jump);
    scope.append(button,make("span","Estimates are available for today or the last 1–48 hours. Longer reports keep pageviews only."));
  }
  box.append(scope);
  if(recent && total)box.append(audienceView(report,metrics));
  target.append(box);
}

export function trafficFields(report,metrics) {
  const columns=["Tool","Pageviews"];
  const sorts=[["views","Most pageviews"]];
  if (report.recent) {
    columns.push("Est. unique IPs","Views / IP");
    sorts.push(["estimate","Most unique IPs"],["perIp","Most views per IP"]);
  }
  if (report.compare) {
    columns.push("Change");
    sorts.push(["delta","Biggest gains"],["loss","Biggest drops"]);
  }
  if (report.peak) {
    columns.push(metrics.hours ? "Peak minute" : "Peak day");
    sorts.push(["peak",metrics.hours ? "Busiest minute" : "Busiest day"]);
  }
  columns.push("Share of tool views");
  sorts.push(["title","Tool name"]);
  return {columns,sorts};
}

export function trafficCells(r,link,report) {
  const cells=[link,n(r.views)];
  if (report.recent) {
    const unique=make("span",r.estimate ? "≈"+n(r.estimate) : "—","ip-estimate");
    if (r.measured && !r.estimate) unique.append(make("small","Limit reached"));
    else if (r.measured && r.measured<r.views) unique.append(make("small",n(r.measured)+(r.measured===1?" view covered":" views covered")));
    if(r.overlap) {
      unique.append(make("small","≈"+n(r.overlap.only)+" only here","unique-alone"),
        make("small","≈"+n(r.overlap.other)+" also elsewhere","unique-shared"));
      if(r.overlap.measured<r.views) unique.append(make("small","Split covers "+n(r.overlap.measured)+" views"));
    }
    cells.push(unique,r.perIp ? ratio(r.perIp) : "—");
  }
  if (report.compare) {
    const change=make("span",r.delta===null ? "—" : signed(r.delta),r.delta>0 ? "gain" : r.delta<0 ? "drop" : "");
    if (r.delta!==null) change.append(make("small",n(r.earlier)+" → "+n(r.later)));
    cells.push(change);
  }
  if (report.peak) cells.push(r.peak===null ? "—" : n(r.peak));
  const share=make("span",report.total ? pct(r.views/report.total) : "—","tool-share");
  if (r.views) share.style.setProperty("--share",100*r.views/report.total+"%");
  cells.push(share);
  return cells;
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
    const rows=Array.from({length:width},(_,i)=>({label:stamp(at+i),views:row.minutes[at+i]||0}));
    if (width>1) renderTrafficTrend(cell,rows,{rolling:true,minutes:1,through:stamp(at+width),tool:row.title});
  });
}
