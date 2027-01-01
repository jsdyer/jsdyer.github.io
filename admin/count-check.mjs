import {publicCount,validReviewTime} from "../assets/page-count.mjs?v=6";

const n = value => value.toLocaleString("en-CA");
const valid = v => Number.isSafeInteger(v) && v >= 0;
const time = t => t.slice(0,19).replace("T"," ") + " UTC";

export function reviewBalances(review) {
  if (!validReviewTime(review?.checked)) return false;
  const {eligible,toolShort,toolDistributed,siteShort,siteDistributed,kept}=review;
  return [eligible,toolShort,toolDistributed,siteShort,siteDistributed,kept].every(valid) &&
    kept+toolShort+toolDistributed+siteShort+siteDistributed===eligible;
}

// The SQL lifetime total, split, date-window remainder and selected report
// share one D1 batch. The independent public snapshot can lag.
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
  box.setAttribute("aria-label","Sitewide pageview totals");
  parent.append(box);
  function line(tag, text, target = box) {
    const el = document.createElement(tag);
    el.textContent = text;
    target.append(el);
    return el;
  }
  line("h4","Sitewide pageview totals");
  const opens = line("strong","Checking filtered opens…",line("p",""));
  const review = metrics.counterReview;
  const reviewed = reviewBalances(review);
  if (reviewed) {
    line("strong",n(review.eligible)+" original eligible opens − "+n(review.eligible-review.kept)+
      " excluded = "+n(review.kept)+" after checks",line("p",""));
    line("small","Short bursts · Tools "+n(review.toolShort)+" · Site pages "+n(review.siteShort));
    line("small","Distributed crawls · Tools "+n(review.toolDistributed)+" · Site pages "+n(review.siteDistributed));
    line("small","Reviewed "+time(review.checked)+". Site pages include the homepage. Older opens stay in the total where evidence is missing. The VPS normally reviews opens every 15 minutes. D1-only reviews run hourly and can pause to conserve usage.");
  } else {
    line("small",review ? "The review figures disagree. Refresh to check again." : "Original eligible opens and exclusions unavailable.");
  }
  const primary = line("strong","Checking filtered pageviews…",line("p",""));
  const original = line("strong","Checking all recorded views…",line("p",""));
  const note = line("small","Eligible opens exclude detected automation, reloads and unknown navigation. The period, traffic filter and Hide my traffic setting leave these totals unchanged. ");
  const link = line("a","Homepage counter",note);
  link.href = "/#site-stats";
  const status = line("small","");
  status.setAttribute("role","status");

  // A filtered report has no raw lifetime breakdown to reconcile.
  const a = metrics.screening ? null : metrics.lifetime;
  const ok = a && balances(metrics);
  let check;
  if (a) {
    if (!ok) line("strong","Check the report. Its totals disagree. Refresh and investigate if this persists.").setAttribute("role","alert");
    const details = line("details","");
    line("summary","Check the all-time total",details);
    line("p",n(a.tools)+" tool views + "+n(a.site)+" site page views = "+n(a.views)+" recorded in total.",details);
    line("small",(a.first ? "Recorded days "+a.first+" to "+a.last+" UTC. " : "No recorded days. ")+
      "Report requested "+time(a.requestedAt)+".",details);
    if (ok) line("p",metrics.hours ? n(metrics.totalViews)+" in the selected complete minutes. The lifetime total also includes earlier records and the minute in progress." :
      n(metrics.totalViews)+" in the selected dates + "+n(a.outside)+" outside them = "+n(a.views)+".",details);
    check = line("p","Checking the counter…",details);
  }
  try {
    const row = await publicCount();
    opens.textContent = row.opens ?
      n(row.opens.views)+" filtered opens since "+row.opens.first+" UTC · Shown on the homepage" :
      "Filtered homepage opens unavailable.";
    if (reviewed && row.opens && row.opens.checked===review.checked && row.opens.views!==review.kept) {
      line("small","The homepage and Admin totals differ for the same review. Refresh to check again.").setAttribute("role","alert");
    } else if (row.opens && (!reviewed || row.opens.checked!==review.checked)) {
      line("small","Homepage review "+time(row.opens.checked)+". Compare only figures from the same review.");
    }
    primary.textContent = row.filtered ?
      n(row.filtered.views)+" filtered pageviews since "+row.filtered.first+" UTC · Includes reloads" :
      "Filtered pageviews unavailable.";
    original.textContent = n(row.views)+" recorded pageviews since "+row.first+" UTC · Includes automation";
    status.textContent = "Read "+time(row.readAt)+" · Totals can be cached for one minute.";
    if (!a) return;
    const diff = row.views - a.views;
    const match = !diff && row.first === a.first && row.last === a.last;
    check.textContent = match && ok ? "The counts and dates match." :
      (diff ? "The counter is "+n(Math.abs(diff))+(diff<0?" lower":" higher")+" than the lifetime report." :
       !match ? "The numbers match but the recorded dates differ." : "Check the report totals above.") +
      " The readings happen separately. Refresh reports to compare again. Investigate a persistent difference.";
  } catch {
    opens.textContent = "Filtered homepage opens unavailable.";
    primary.textContent = "Filtered pageviews unavailable.";
    original.textContent = a ? n(a.views)+" recorded pageviews in the lifetime report." : "All-time count unavailable.";
    status.textContent = "Counter unavailable. Refresh reports to retry.";
    if (check) check.textContent = "The independent comparison is unavailable.";
  }
}
