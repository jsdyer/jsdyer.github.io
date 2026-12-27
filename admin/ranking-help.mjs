import {burstScope} from "./action-reach.mjs";
import {filterHelp,modeOf} from "./traffic-filter.mjs";
import {minuteNote} from "./minute-rankings.mjs";

// Put the actual sorting value first in the compound burst column and the
// Data Drawer card. Unknown coverage must remain distinguishable from zero.
export function burstLabels(row,order) {
  const labels={kept:"open",keptIps:"IP",keptActionIps:"action IP"};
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
export function rankingHelp(metrics,report) {
  const rolling=Boolean(metrics.hours);
  const unit=rolling ? "minute" : "day";
  const peak=rolling ? "five consecutive minutes" : "UTC day";
  const change=rolling ? "Views in the second half minus views in the first half of the selected hours."
    : "Yesterday’s views minus the day before’s, in UTC. Today is still in progress.";
  const views="One count per page load that passes the filter. "+filterHelp.get(modeOf(metrics));
  const action="The first supported use on a filtered open, such as changing a filter or requesting a download. Counts at action time within 30 minutes of loading. A repeat visit can count again.";
  const actionIps="Estimated distinct addresses with a first meaningful action on this tool. Covered opens used the action counter. An action can follow an open from before this period.";
  const kept="Filtered opens left after setting aside suspicious minutes. A shared link can look like automation.";
  const keptIps="Distinct addresses estimated again after removing suspicious minutes. An address seen both inside and outside a burst still counts once.";
  const keptActionIps="Estimated distinct addresses with a meaningful action outside suspicious minutes. An action after a burst can count even if the page opened during it.";
  const fiveViews="The most views in any five consecutive minutes."+(rolling?" Open Busiest hour for the exact times.":"");
  const fields={
    Tool:"Tool name in the catalogue. Opening a tool link in a new tab can add a view.",
    Opens:views,Pageviews:views,"Flagged views":views,Refreshes:views,
    "First interactions":"One first mouse, touch or key press on a visible filtered open, within 30 minutes. A swipe or Tab counts. Counted when the press happens, even if the page opened earlier.",
    "Est. unique IPs":"Each covered address counts approximately once per tool over the selected period. Shared networks can combine people. One person can change networks."+
      (report.breadth?" “Only here” means seen on this tool alone. “Also elsewhere” includes another tool in this period.":""),
    "Views / IP":"Covered views of this tool divided by its estimated distinct addresses. Uncovered views are left out.",
    "Outside suspicious bursts":burstScope+" The same rule applies through seven UTC dates. Earlier dates can lack coverage.",
    "First meaningful actions":action,
    "IPs with a meaningful action":actionIps+" "+action,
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

export function columnHints(table,fields) {
  for(const th of table.querySelectorAll("thead th")) {
    const hint=fields[th.textContent];
    th.title=hint;
    th.setAttribute("aria-description",hint);
  }
}
