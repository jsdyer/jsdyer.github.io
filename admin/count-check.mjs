import {publicCount} from "../assets/page-count.mjs";

const n = value => value.toLocaleString("en-CA");
const valid = v => Number.isSafeInteger(v) && v >= 0;
const time = t => t.slice(0,19).replace("T"," ") + " UTC";

// The SQL lifetime total, split, date-window remainder and selected report
// share one D1 batch. Only the independently fetched public display can lag.
export function balances(m) {
  const a = m.lifetime;
  const trend = m.hours ? m.intervals || m.hourly : m.daily;
  const total = rows => Array.isArray(rows) && rows.every(r=>valid(r.views))
    ? rows.reduce((sum,r)=>sum+r.views,0) : NaN;
  return !!a && [a.views,a.tools,a.site,m.totalViews].every(valid)
    && a.tools + a.site === a.views && total(m.tools) === m.totalViews
    && total(trend) === m.totalViews && (m.hours ? m.totalViews <= a.views
      : valid(a.outside) && m.totalViews + a.outside === a.views);
}

export async function countCheck(parent, metrics) {
  const box = document.createElement("section");
  box.id = "counter-check";
  box.setAttribute("aria-label","Homepage counter check");
  parent.append(box);
  function line(tag, text) {
    const el = document.createElement(tag);
    el.textContent = text;
    box.append(el);
    return el;
  }
  line("h4","Homepage counters");
  const primary = line("strong","Checking filtered pageviews…");
  line("p","The homepage leads with views without detected automation. The comparison below checks all recorded views, including earlier traffic. The two series have different start dates.");
  const a = metrics.lifetime;
  if (!a) {
    primary.remove();
    line("p","The lifetime comparison is unavailable. The selected period is still shown below.");
    return;
  }
  const ok = balances(metrics);
  line("strong", n(a.tools)+" tool views + "+n(a.site)+" site page views = "+n(a.views)+" recorded in total.");
  line("small",(a.first ? "Recorded days "+a.first+" to "+a.last+" UTC. " : "No recorded days. ")+
    "Report requested "+time(a.requestedAt)+".");
  if (!ok) line("strong","Check the report. Its totals disagree. Refresh and investigate if this persists.").setAttribute("role","alert");
  else if (metrics.hours) line("p",n(metrics.totalViews)+" in the selected complete minutes. "+
    "The lifetime total also covers earlier records and the minute in progress. Each view counts once.");
  else line("p",n(metrics.totalViews)+" in the selected dates + "+n(a.outside)+" outside them = "+n(a.views)+".");
  const status = line("p","Checking the public counter…");
  status.setAttribute("role","status");
  const note = line("small","Both totals include repeat loads, older tools and site pages with no known name. Featured appearances and clicks are separate. Filtering the tables below leaves these totals unchanged. ");
  const link = document.createElement("a");
  link.href = "/#site-stats";
  link.textContent = "Homepage counter";
  note.append(link);
  try {
    const row = await publicCount();
    primary.textContent = row.filtered ?
      n(row.filtered.views)+" filtered pageviews since "+row.filtered.first+" UTC on the homepage." :
      "Filtered homepage count unavailable.";
    const diff = row.views - a.views;
    const match = !diff && row.first === a.first && row.last === a.last;
    status.textContent = "All recorded views read "+time(row.readAt)+" · "+n(row.views)+" ("+row.first+" to "+row.last+" UTC). "+
      (match && ok ? "The counts and dates match." :
        (diff ? "The public count is "+n(Math.abs(diff))+(diff<0?" lower":" higher")+" than the lifetime report." :
         !match ? "The numbers match but the recorded dates differ." : "Check the report totals above.") +
        " The readings happen separately and the public total can be cached for one minute. Refresh reports to compare again. Investigate a persistent difference.");
  } catch {
    primary.textContent = "Filtered homepage count unavailable.";
    status.textContent = "Public counter unavailable. The private report is still available. Refresh reports to retry.";
  }
}
