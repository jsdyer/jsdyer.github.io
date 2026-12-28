// Build the file from the ranking's public labels and aggregate cells only.
// Never serialize a complete report or row (these can contain minute maps).
import {actionHeaders,actionValues,weekHeaders,burstHeaders,burstValues} from "./action-reach.mjs";
import {filterLabel,modeOf} from "./traffic-filter.mjs";
import {minuteHeaders,minuteValues} from "./minute-rankings.mjs";
function cell(value) {
  if (typeof value === "number") return Number.isFinite(value) ? String(value) : "";
  let text = String(value ?? "").replace(/[\p{Cc}\p{Zl}\p{Zp}]/gu, " ");
  // CSV quoting alone does not prevent a spreadsheet from evaluating text.
  // Check compatibility forms and ignore invisible prefixes when testing.
  if (/^[\s\p{Cf}]*[=+@-]/u.test(text.normalize("NFKC"))) text = "'" + text;
  return '"' + text.replaceAll('"','""') + '"';
}
const line = cells => cells.map(cell).join(",");
const percent = (value,total) => total ? Number((100*value/total).toFixed(6)) : null;

export function rankingCsv(rows, report, metrics) {
  const {hours,from,through,available_from:first} = metrics;
  const mode=modeOf(metrics);
  const coverage = metrics.screening && (!metrics.screening.measured || metrics.screening.measured < metrics.screening.recorded || Date.parse(metrics.screening.began)>Date.parse(from)) ? "Partial" : first === null ? "Unavailable" : !first || !from ? "Unknown" :
    first > from ? "Partial" : "Full";
  const recorded = first && from ? (first > from ? first : from) : null;
  const headers = ["Rank","Tool","Tool ID","Subject","Pageviews","Share of all tool views (%)","All tool views"];
  if (report.hasInputs) headers.push("First interactions (independent, filtered opens)","First interaction counting began UTC");
  if (report.recent||report.weekly) headers.push("Views covered by IP counting","IP coverage (%)","Estimated unique IPs","Covered views per IP","Estimate status");
  if (report.hasActions) headers.push(...actionHeaders.slice(report.hasActionIps?0:1));
  if (report.hasActionIps&&!report.recent)headers.push(...weekHeaders);
  if (report.hasReview)headers.push(...burstHeaders);
  if (report.breadth) headers.push("Views covered by overlap","Estimated IPs only here",report.sectionBreadth?"Estimated IPs also on other sections":"Estimated IPs also on other tools");
  if (report.compare) headers.push(...(hours ? ["First half views","Second half views"] :
    ["Day before yesterday views (UTC)","Yesterday views (UTC)"]), "Change in views");
  if (report.peak) headers.push(hours ? "Peak minute views" : "Peak day views");
  if (report.hasMinuteSummary) headers.push(...minuteHeaders);
  if (report.hasPulse) headers.push("Active minutes","Covered minutes","Busiest five minutes (views)","Five-minute share (%)","Busiest five minutes start UTC");
  headers.push("From UTC",hours ? "Until UTC (exclusive)" : "Through date UTC (inclusive)",
    "Pageview coverage","Recorded from UTC","Report requested UTC");
  if(metrics.screening)headers.push("Traffic filter",mode==="reloads"||mode==="opens"?"Pageviews with known navigation":"All pageviews screened","Pageviews excluded","Unmeasured pageviews");
  if (mode==="opens") headers.push("Flagged with known navigation","Unflagged refreshes");
  if (report.outsideLabel) headers.push(report.outsideLabel+" (views)");
  const lines = [line(headers)];
  rows.forEach((row,i) => {
    const values = [i+1,row.title,row.id,row.subject,row.views,percent(row.views,report.total),report.total];
    if (report.hasInputs) values.push(row.inputs,metrics.interactionsBegan);
    if (report.recent||report.weekly) {
      const status = !report.available ? "Unavailable" : !row.views ? "No views" : !row.measured ? "No coverage" :
        !row.estimate ? (row.sections?"See sections":"Limit reached") : row.measured < row.views ? "Partial" : "Full";
      values.push(...(report.available ? [row.measured,percent(row.measured,row.views),row.estimate,
        row.perIp === null ? null : Number(row.perIp.toFixed(6))] : [null,null,null,null]),status);
    }
    if (report.hasActions) values.push(...actionValues(row,metrics.actionReachBegan).slice(report.hasActionIps?0:1));
    if (report.hasActionIps&&!report.recent)values.push(row.weekCovered,metrics.weeklyBegan);
    if (report.hasReview)values.push(...burstValues(row));
    if (report.breadth) values.push(...(row.overlap ? [row.overlap.measured,row.overlap.only,row.overlap.other] : [null,null,null]));
    if (report.compare) values.push(row.earlier,row.later,row.delta);
    if (report.peak) values.push(row.peak);
    if (report.hasMinuteSummary) values.push(...minuteValues(row));
    if (report.hasPulse) values.push(row.activeMinutes,row.pulse?.covered,row.fiveViews,
      row.fiveViews==null ? null : percent(row.fiveViews,row.views),
      row.pulse?.at==null ? null : new Date(row.pulse.at*60000).toISOString());
    const f=metrics.screening;
    const began=f?.began && f.began > from ? f.began : recorded;
    values.push(from,through,coverage,began,metrics.lifetime?.requestedAt || f?.requestedAt);
    if(f)values.push(filterLabel(mode), f.measured, f.measured-f.included, f.recorded-f.measured);
    if (mode==="opens") values.push(f.flagged,f.reloads);
    if (report.outsideLabel) values.push(row.outsidePeak);
    lines.push(line(values));
  });
  return lines.join("\r\n")+"\r\n";
}

export function rankingExport(rows, report, metrics) {
  const bar = document.createElement("p");
  bar.className = "stats-toolbar";
  const download = document.createElement("button");
  download.type = "button";
  download.textContent = "Download filtered CSV";
  download.disabled = !rows.length;
  download.addEventListener("click", () => {
    const file = new Blob(["\uFEFF",rankingCsv(rows,report,metrics)],{type:"text/csv;charset=utf-8"});
    const link = document.createElement("a");
    const stamp = String(metrics.through || "").replace(/[^0-9T-]/g,"").slice(0,15);
    const mode=modeOf(metrics);
    const suffix=mode==="all" ? "" : "-"+(mode==="clear" ? "screened" : mode);
    link.download = "coolcode-tools" + suffix + (stamp ? "-"+stamp : "") + ".csv";
    link.href = URL.createObjectURL(file);
    try { link.click(); }
    finally { setTimeout(()=>URL.revokeObjectURL(link.href),1000); }
  });
  const note = document.createElement("small");
  note.textContent = rows.length.toLocaleString("en-CA") + " matching " + (report.bySection?"section":"tool") + (rows.length===1?"":"s") +
    " · Current order · Aggregates only · Created on this device";
  bar.append(download,note);
  return bar;
}
