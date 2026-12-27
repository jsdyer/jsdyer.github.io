import {burstScope} from "./action-reach.mjs";
import {filterHelp,modeOf} from "./traffic-filter.mjs";
import {minuteNote} from "./minute-rankings.mjs";

// Put the actual sorting value first in the compound burst column and the
// Data Drawer card. Unknown coverage must remain distinguishable from zero.
export function burstLabels(row,order) {
  const labels={kept:"open",keptIps:"IP",keptActionIps:"action IP"};
  // The overall and outside-burst columns should lead with comparable units.
  if(order==="actionIps")order="keptActionIps";
  if(order==="estimate"||order==="viewIps")order="keptIps";
  const names=Object.keys(labels);
  const keys=names.includes(order)?[order,...names.filter(key=>key!==order)]:names;
  return keys.map(key=>{
    const count=row[key];
    const value=count==null?"—":(key!=="kept"&&count?"≈":"")+count.toLocaleString("en-CA");
    return value+" "+labels[key]+(count===1?"":"s");
  });
}

// The sort explanation, column hints and touch-friendly glossary use the
// same definitions. Several sort keys can refer to one compound column.
export const burstComparison="Opens count page loads. Action IPs estimate distinct addresses with a meaningful action. Only the outside-bursts figures exclude suspicious minutes.";
export const hintPrompt="Hover, tap or focus a field name to see how it’s measured.";

export function rankingHelp(metrics,report) {
  const rolling=Boolean(metrics.hours);
  const unit=rolling ? "minute" : "day";
  const peak=rolling ? "five consecutive minutes" : "UTC day";
  const change=rolling ? "Views in the second half minus views in the first half of the selected hours."
    : "Yesterday’s views minus the day before’s, in UTC. Today is still in progress.";
  const views="One count per page load that passes the filter. "+filterHelp.get(modeOf(metrics));
  const action="The first supported use on a filtered open, such as changing a filter or requesting a download. Counts at action time within 30 minutes of loading. A repeat visit can count again.";
  const actionIps="An IP counts about once, including suspicious minutes. Changing a filter, running a search or requesting a download can qualify. Tab alone doesn’t. We count the first such action within 30 minutes of each filtered open, at the time of the action. The open can be earlier than this period.";
  const kept="Filtered opens left after setting aside suspicious minutes. A shared link can look like automation.";
  const keptIps="Distinct addresses estimated again after removing suspicious minutes. An address seen both inside and outside a burst still counts once.";
  const keptActionIps="Estimated distinct addresses with a meaningful action outside suspicious minutes. An action after a burst can count even if the page opened during it.";
  const fiveViews="The most views in any five consecutive minutes."+(rolling?" Open Busiest hour for the exact times.":"");
  const fields={
    Tool:"Tool name in the catalogue. Opening a tool link in a new tab can add a view.",
    Opens:views,Pageviews:views,"Flagged views":views,Refreshes:views,
    "First interactions":"One first mouse, touch or key press on a visible filtered open, within 30 minutes. A swipe or Tab counts. Counted when the press happens, even if the page opened earlier.",
    "Est. unique IPs":"Each covered address counts approximately once for the selected views, including suspicious minutes. Shared networks can combine people. One person can change networks." +
      (report.breadth?" “Only here” means seen on this tool alone. “Also elsewhere” includes another tool in this period.":""),
    "Views / IP":"Covered views of this tool divided by its estimated distinct addresses. Uncovered views are left out.",
    "Outside suspicious bursts":"Opens count page loads. Action IPs use the time of the action. "+burstScope+" Available for up to seven UTC dates.",
    "First meaningful actions":action,
    "IPs with a meaningful action":actionIps+" Covered opens had a counter. Several actions can share an IP.",
    Change:change+" The arrow shows earlier and later counts.",
    ["Peak "+unit]:"Highest view count in a single UTC "+unit+" for this tool.",
    "Active minutes":rolling?"Minutes with at least one view out of covered minutes. Bars run oldest to newest in "+(metrics.hours*5)+"-minute intervals, scaled to this tool’s peak. Stripes mark missing data. "+fiveViews:minuteNote,
    ["Outside busiest "+(rolling?"5 min":"day")]:"Views left after removing this tool’s busiest "+peak+", regardless of why it peaked. The percentage uses all of this tool’s views.",
    "Share of tool views":"This tool’s views divided by all tool views for this period and traffic filter. Changing subject, search or Show leaves the denominator unchanged."
  };
  const sorts={
    title:"Tool names in alphabetical order.",views,
    outsidePeak:fields[report.outsideLabel],inputs:fields["First interactions"],
    estimate:fields["Est. unique IPs"],perIp:fields["Views / IP"],kept,keptIps,keptActionIps,
    actionSignals:action,actionIps,delta:change+" Largest increase first.",loss:change+" Largest drop first.",
    peak:fields["Peak "+unit],activeMinutes:fields["Active minutes"],fiveViews,
    minutePeak:"Highest number of filtered opens in any one UTC minute. Peak day uses UTC dates.",
    outsideFive:"Filtered opens left after removing the busiest five consecutive minutes for each tool. The separate day ranking removes one UTC date."
  };
  return {fields,sorts};
}

// Keep the native picker and its keyboard handling. The selected value can
// span multiple lines, including at large text sizes and on phones.
export function wrappingChoice(select) {
  const box=document.createElement("span"), value=document.createElement("span");
  box.className="rank-choice";
  value.setAttribute("aria-hidden","true");
  box.append(select,value);
  return {box,update() {value.textContent=select.selectedOptions[0]?.textContent;}};
}

export function fieldGlossary(columns,fields) {
  const list=document.createElement("dl");
  list.className="rank-glossary";
  for(const name of columns) {
    const term=document.createElement("dt"), description=document.createElement("dd");
    term.textContent=name;
    description.textContent=fields[name];
    list.append(term,description);
  }
  return list;
}

// A native button exposes the same definition to screen readers, mouse,
// keyboard and touch. The compact layout repeats the label within each row.
export function fieldButton(name,hint,compact=false) {
  const button=document.createElement("button");
  button.type="button";
  button.className="rank-field"+(compact?" rank-compact":"");
  button.textContent=name;
  button.title=""; // Suppress an inherited native title over the visible explanation.
  button.setAttribute("aria-description",hint);
  button.setAttribute("aria-expanded","false");
  return button;
}

// One floating explanation per report. Keep it in the top layer, outside
// scrolling tables and clipped panels. Removing a refreshed report removes
// its open tip too. The native popover handles outside taps and Escape.
export function fieldHints(root) {
  const tip=document.createElement("div");
  tip.className="rank-tip";
  tip.setAttribute("role","tooltip");
  tip.setAttribute("popover","auto");
  if(!tip.showPopover) {
    for(const b of root.querySelectorAll(".rank-field"))b.title=b.getAttribute("aria-description");
    return;
  }
  root.append(tip);
  let owner,locked=false,timer;
  function close() {
    clearTimeout(timer);
    if(tip.matches(":popover-open"))tip.hidePopover();
    else reset();
  }
  function position() {
    const rect=owner.getBoundingClientRect(), gap=8;
    const width=document.documentElement.clientWidth,height=window.innerHeight;
    if(!owner.isConnected||rect.bottom<0||rect.top>height)return close();
    const x=Math.min(width-tip.offsetWidth-gap,rect.left+(rect.width-tip.offsetWidth)/2);
    const below=rect.bottom+gap;
    const y=below+tip.offsetHeight<=height-gap ? below : rect.top-tip.offsetHeight-gap;
    tip.style.left=Math.max(gap,x)+"px";
    tip.style.top=Math.max(gap,y)+"px";
  }
  function reset() {
    owner?.setAttribute("aria-expanded","false");
    owner=null;
    locked=false;
    window.removeEventListener("resize",close);
    window.removeEventListener("scroll",position);
  }
  tip.addEventListener("beforetoggle",event=>{if(event.newState==="closed")reset();});
  function reveal(button,pin=false) {
    clearTimeout(timer);
    if(owner===button) {
      if(pin && locked)close();
      else if(pin)locked=true;
      return;
    }
    close();
    owner=button;
    button.popoverTargetElement=tip;
    locked=pin;
    const name=document.createElement("strong");
    name.textContent=button.textContent;
    tip.replaceChildren(name,button.getAttribute("aria-description"));
    owner.setAttribute("aria-expanded","true");
    tip.showPopover();
    window.addEventListener("resize",close);
    window.addEventListener("scroll",position);
    position();
  }
  function delay() {
    clearTimeout(timer);
    if(!locked)timer=setTimeout(close,180);
  }
  tip.onpointerenter=()=>clearTimeout(timer);
  tip.onpointerleave=delay;
  root.addEventListener("pointerover",e=>{
    if(e.pointerType==="mouse"&&e.target.matches(".rank-field")&&!locked)reveal(e.target);
  });
  root.addEventListener("pointerout",e=>{
    if(e.pointerType==="mouse"&&e.target===owner&&!owner.matches(":focus-visible"))delay();
  });
  root.addEventListener("focusin",e=>{
    if(e.target.matches(".rank-field:focus-visible"))reveal(e.target);
  });
  root.addEventListener("focusout",e=>{if(e.target===owner)close();});
  root.addEventListener("click",e=>{
    if(e.target.matches(".rank-field")){
      e.preventDefault();
      reveal(e.target,true);
    }
  });
}

export function columnHints(table,fields) {
  // Size by content type instead of this particular page of results.
  // Keep the layout stable as optional columns appear or disappear.
  const weights={"Tool":15,"First interactions":10,"Est. unique IPs":9,
    "Outside suspicious bursts":11,"IPs with a meaningful action":11,
    "First meaningful actions":11,"Active minutes":10,"Outside busiest 5 min":8,
    "Outside busiest day":8,"Share of tool views":6,"Views / IP":6};
  const headings=[...table.querySelectorAll("thead th")];
  const sizes=headings.map(th=>weights[th.textContent]||7);
  const total=sizes.reduce((a,b)=>a+b,0);
  for(const [i,th] of headings.entries()) {
    const name=th.textContent,hint=fields[name];
    th.title=hint;
    th.setAttribute("aria-description",hint);
    th.style.width=(sizes[i]*100/total)+"%";
    th.replaceChildren(fieldButton(name,hint));
  }
  for(const cell of table.querySelectorAll("tbody th,tbody td")) {
    const name=headings[cell.cellIndex].textContent;
    cell.prepend(fieldButton(name,fields[name],true));
  }
  fieldHints(table);
}
