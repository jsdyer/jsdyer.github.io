import {aiPanel} from './ai-referrals.mjs';
import {breakdown,comparisonViews,families,matchesName,sectionNote} from './traffic-sections.mjs';
import {rankingHistory} from './traffic-history.mjs';
import {dailyReports} from './growth-report.mjs';
import {actionExplanation,signalScope,weekNote,actionCoverage,waitingForActions} from './action-reach.mjs';
import {rankingHelp,wrappingChoice,fieldGlossary,columnHints,hintPrompt,burstComparison} from './ranking-help.mjs';
import {compareTraffic} from "./traffic-comparison.mjs";
import {initializeIncidents} from './incident-archive.mjs';
import {renderAgents} from './agent-report.mjs';
import {renderAudience} from './audience.mjs';
import {renderCountryMap} from './country-map.mjs';
import {renderNetworks, renderRequests, inspectSpikes} from './traffic-detail.mjs';
import {renderSignals} from './signals.mjs';
import {reportGuide, reportNavigation, reports as views} from './report-guide.mjs';
import {renderReferrals} from './referrals.mjs';
import {readSharing} from './sharing-model.mjs';
import {filters, filterHelp as filterNotes, filterLabel, isBreakdown, matchesFilter, modeOf} from './traffic-filter.mjs';
import {rankingExport} from './traffic-export.mjs';
import {dailyPanel, intervalPanel} from './traffic-patterns.mjs';
import {renderTrafficLab} from './traffic-lab.mjs';
import {renderTrafficTrend} from './traffic-trend.mjs';
import {toolTraffic, orderTraffic, trafficSummary, trafficFields, trafficCells, addBusyHour} from './tool-traffic.mjs';
import {catalogueLink} from './tool-link.mjs';
import {balances,countCheck} from './count-check.mjs';
import {ownerFetch} from './session.mjs';
import { dailyTraffic, genreUsage, repoFromSource, gitTraffic, repositoryTrend } from "./interest.mjs";
import {renderSeries} from "./infrastructure.mjs";
import { publicIssues } from "./public-issues.mjs";
import { readChartReport, explainChart, readQueryReport, readSearchReport } from "./search-report.mjs";

const number = new Intl.NumberFormat("en-CA");
const percent = new Intl.NumberFormat("en-CA", { style: "percent", maximumFractionDigits: 1 });
const rate = (n, d) => d ? percent.format(n / d) : "—";

function el(tag, text, className) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = String(text);
  if (className) node.className = className;
  return node;
}
function section(parent, name) {
  const node = el("section", undefined, "stats-section");
  node.append(el("h3", name));
  parent.append(node);
  return node;
}
function status() {
  const p = el("p", "", "status");
  p.setAttribute("role", "status");
  return p;
}
function field(title, control) {
  const label = el("label", title + " ");
  label.append(control);
  return label;
}
function choice(entries) {
  const input = el("select");
  for (const [value, title] of entries) {
    const option = el("option", title);
    option.value = value;
    input.append(option);
  }
  return input;
}
function button(label) {
  const b = el("button", label);
  b.type = "button";
  return b;
}
function table(caption, columns, records) {
  const wrap = el("div", undefined, "stats-table-wrap");
  const t = el("table");
  t.append(el("caption", caption));
  const head = t.createTHead().insertRow();
  for (const column of columns) {
    const th = el("th", column);
    th.scope = "col";
    head.append(th);
  }
  const body = t.createTBody();
  for (const values of records) {
    const row = body.insertRow();
    for (const [index, value] of values.entries()) {
      const cell = el(index === 0 ? "th" : "td");
      if (index === 0) cell.scope = "row";
      if (value instanceof Node) cell.append(value);
      else cell.textContent = String(value);
      row.append(cell);
    }
  }
  wrap.append(t);
  return wrap;
}

function toolLink(tools, id, title) {
  const tool=tools.get(id);
  return catalogueLink(tool && title ? {...tool,title} : tool, id);
}

function searchConsole(parent, catalog, tools) {
  const group = section(parent, "Google Search performance");
  const dashboard = el("a", "See daily Google results, declining tools and search terms");
  dashboard.href = "#search-console";
  group.append(dashboard);
  const job=el("a","Open the private hourly check");
  job.href="https://github.com/jsdyer/coolcode-admin/actions/workflows/check-search-console.yml";
  const api=el("p");
  api.append(job," and choose Run workflow. Use Test Search Console access to check the reader, or Check tool clicks by hour with a tool ID and UTC date. Restricted access is sufficient. CSV imports below are optional.");
  group.append(api);
  group.append(el("p", "Under Performance → Search results, export CSV and unzip the download. Open Pages.csv to group results by tool. Both imports stay in this tab."));
  const file = el("input");
  file.type = "file";
  file.accept = ".csv,text/csv";
  const state = status(), result = el("div");
  group.append(field("Import Pages.csv", file), state, result);
  chartComparison(group);
  file.addEventListener("change", async () => {
    const selected = file.files[0];
    result.replaceChildren();
    state.textContent = "";
    if (!selected) return;
    try {
      const report = readSearchReport(await selected.text(), catalog);
      if (file.files[0] !== selected) return;
      state.textContent = `${number.format(report.tools.length)} tools in this export. ${number.format(report.unmatched)} other page rows and ${number.format(report.invalid)} unreadable rows excluded.`;
      if (!report.tools.length) return;
      result.append(el("p", "Review titles and snippets for pages with at least 100 impressions, an average position of 10 or better, and a CTR below 2%. This editing threshold is a starting point. Check the actual queries and dates before making changes."));
      result.append(table("Google Search results grouped by tool", ["Tool", "Clicks", "Impressions", "CTR", "Average position", "Review"], report.tools.map(row => [
        toolLink(tools, row.id), number.format(row.clicks), number.format(row.impressions),
        row.ctr === null ? "—" : percent.format(row.ctr),
        row.position === null ? "—" : row.position.toFixed(1),
        row.impressions >= 100 && row.position !== null && row.position <= 10 && row.ctr < 0.02 ? "Review search snippet" : "—",
      ])));
      result.append(el("p", "The export covers its selected dates and exported rows. Google clicks count visits from Search. A tool’s CTR uses total clicks ÷ total impressions, and average position is weighted by impressions."));
    } catch (error) {
      if (file.files[0] === selected) state.textContent = error.message;
    }
  });
}

function chartComparison(group) {
  group.append(el("h4", "How did Google clicks change?"),
    el("p", "Open daily Chart.csv from the same export. Compare the latest seven days with the previous seven. Today in Pacific time is excluded. Recent figures can still change."));
  const file = el("input");
  file.type = "file";
  file.accept = ".csv,text/csv";
  const state = status(), result = el("div");
  group.append(field("Import Chart.csv", file), state, result);
  file.addEventListener("change", async () => {
    const selected = file.files[0];
    result.replaceChildren();
    state.textContent = "";
    if (!selected) return;
    try {
      const report = readChartReport(await selected.text());
      if (file.files[0] !== selected) return;
      const ctr = new Intl.NumberFormat("en-CA", {style: "percent", maximumFractionDigits: 2});
      state.textContent = explainChart(report);
      result.append(table("Google Search by week · Pacific dates", ["Dates", "Clicks", "Impressions", "CTR", "Average position"],
        [report.before, report.after].map(row => [
          row.from + " to " + row.through, number.format(row.clicks), number.format(row.impressions),
          row.ctr === null ? "—" : ctr.format(row.ctr), row.position === null ? "—" : row.position.toFixed(2),
        ])),
        el("p", "CTR is total clicks divided by total impressions. Average position weights each day by its impressions. A smaller number is better. When low-ranking searches disappear, average position can improve even as fewer people see the site."));
    } catch (error) {
      if (file.files[0] === selected) state.textContent = error.message;
    }
  });
}

function searchPhrases(parent) {
  const group = section(parent, "Google search phrases");
  group.append(el("p", "Import Queries.csv from the same Search Console export. For the phrases that led to one tool, first filter by its page in Search Console, then export. Google omits some infrequent phrases. Your file stays in this tab."));
  const file = el("input");
  file.type = "file";
  file.accept = ".csv,text/csv";
  const filter = el("input");
  filter.type = "search";
  const order = choice([["clicks", "Most clicks"], ["impressions", "Most impressions"]]);
  const controls = el("div", undefined, "stats-toolbar");
  controls.append(field("Find a search phrase", filter), field("Sort phrases", order));
  const state = status(), output = el("div");
  controls.hidden = true;
  group.append(field("Import Queries.csv", file), controls, state, output);
  let rows = [], skipped = 0;
  function show() {
    const needle = filter.value.trim().toLocaleLowerCase("en-CA");
    const matches = rows.filter(r => r.phrase.toLocaleLowerCase("en-CA").includes(needle));
    const metric = order.value;
    matches.sort((a, b) => b[metric] - a[metric] || b.clicks - a.clicks || b.impressions - a.impressions || a.phrase.localeCompare(b.phrase));
    const visible = matches.slice(0, 100);
    state.textContent = `Showing ${number.format(visible.length)} of ${number.format(matches.length)} matching phrases in this export.`
      + (skipped ? ` ${number.format(skipped)} unreadable rows excluded.` : "");
    output.replaceChildren();
    if (visible.length) output.append(table("Google Search queries", ["Search phrase", "Clicks", "Impressions", "CTR", "Average position"],
      visible.map(r => [r.phrase, number.format(r.clicks), number.format(r.impressions),
        r.ctr === null ? "—" : percent.format(r.ctr), r.position === null ? "—" : r.position.toFixed(1)])));
  }
  filter.addEventListener("input", show);
  order.addEventListener("change", show);
  file.addEventListener("change", async () => {
    const selected = file.files[0];
    rows = [];
    skipped = 0;
    filter.value = "";
    controls.hidden = true;
    state.textContent = "";
    output.replaceChildren();
    if (!selected) return;
    try {
      const report = readQueryReport(await selected.text());
      if (file.files[0] !== selected) return;
      rows = report.queries;
      skipped = report.invalid;
      controls.hidden = !rows.length;
      show();
    } catch (error) {
      if (file.files[0] === selected) state.textContent = error.message;
    }
  });
}

// Check the same public list the event handler uses. No owner credentials,
// visitor information or test events belong in this request.
function pageCheck(pages) {
  const bar = el("div");
  const check = button("Check page counting now");
  const result = status();
  check.addEventListener("click", async () => {
    check.disabled = true;
    result.textContent = "Checking the collector’s public page list…";
    try {
      const { SERVICE } = await import("../assets/service.mjs?v=api-1");
      const response = await fetch(new URL("/registry/pages", SERVICE), {
        credentials:"omit", referrerPolicy:"no-referrer", cache:"no-store", redirect:"error",
        signal:AbortSignal.timeout(8000)
      });
      if (!response.ok) throw Error();
      const data = await response.json();
      if (data.schema !== "coolcode.page-registry.v1" || !Array.isArray(data.page_ids)) throw Error();
      const ids = new Set(data.page_ids);
      if (data.state === "stale") {
        result.textContent = "The collector could not refresh its page list. It is using the last valid copy.";
      } else if (data.state !== "ready") {
        result.textContent = "The collector cannot load the page list. New views may be saved without a page ID.";
      } else if (ids.size !== pages.length || !pages.every(([id]) => ids.has(id))) {
        result.textContent = "The collector and dashboard have different page lists. Refresh the report after the publication caches update.";
      } else {
        result.textContent = "The collector recognizes all " + number.format(ids.size) +
          " current page IDs. This check adds no views and cannot recover past page names.";
      }
    } catch {
      result.textContent = "Could not check the collector’s page list. Try again later.";
    } finally { check.disabled = false; }
  });
  bar.append(check,result);
  return bar;
}

// Public labels come from the build. Counts come from the private report.
// A missing label file must leave both the site total and the tool report usable.
async function renderSitePages(target, metrics, site, state) {
  const panel = el("details", undefined, "site-traffic");
  panel.open = state.open;
  panel.addEventListener("toggle", () => { state.open = panel.open; });
  const heading = el("summary", "Homepages, Field Notes and other pages · " + number.format(site) + " views");
  panel.append(heading);
  target.append(panel);
  let pages;
  try {
    const response = await fetch("/assets/site-pages.json", {credentials:"omit", referrerPolicy:"no-referrer",
      cache:"no-cache", signal:AbortSignal.timeout(8000)});
    if (!response.ok) throw Error();
    pages = Object.entries(await response.json()).filter(([id,p]) => /^[a-f0-9]{16}$/.test(id)
      && /^\/(?:[a-z0-9_-]+\/)*$/.test(p.path) && typeof p.title==="string" && typeof p.group==="string");
    if (!pages.length) throw Error();
  } catch {
    panel.append(el("p","Page names could not be loaded. Refresh reports to try again. The combined total is still available."));
    return;
  }
  const counts = new Map((metrics.sitePages || []).map(row => [row.id,row.views]));
  const rows = pages.map(([id,p]) => ({...p, views:counts.get(id)||0}))
    .sort((a,b) => b.views-a.views || a.title.localeCompare(b.title));
  const totals = new Map();
  for (const row of rows) totals.set(row.group,(totals.get(row.group)||0)+row.views);
  const assigned = rows.reduce((n,r) => n+r.views,0);
  const missing = site-assigned;
  const recorded = [...counts.values()].reduce((sum,n)=>sum+n,0);
  const unnamed = recorded-assigned;
  const untagged = site-recorded;
  const home = rows.find(r=>r.path==="/")?.views || 0;
  heading.textContent = "Site pages · " + number.format(site) + " views";
  const highlights = el("small", "Homepage " + number.format(home) + " · The Feed " +
    number.format(rows.find(r=>r.path==="/feed/")?.views || 0) + " · Field Notes " +
    number.format(totals.get("Field Notes")||0) + (missing ? " · Page unknown " + number.format(missing) : ""));
  heading.append(highlights);
  panel.append(el("p", "Page counts began working on December 7, 2026 at 11:15 UTC. Earlier views only have a combined total. A zero means no views could be attributed to that page in this period."));
  if (untagged > 0) panel.append(el("p", "No page ID saved · " + number.format(untagged) +
    ". These views cannot be assigned later. They include older counts and any newer views where the page ID was missing or could not be verified."));
  if (unnamed > 0) panel.append(el("p", "Page ID saved but missing from the current page list · " + number.format(unnamed) +
    ". A page may have moved, or the dashboard may need a newer copy of the list."));
  panel.append(el("p", "The Feed counts reported loads of /feed/. Scrolling, filtering and opening another card on that page add no views. Its public menu counts available cards. Data Drawer visits are grouped under the tool."));
  panel.append(pageCheck(pages));
  const group = choice([["","All site pages ("+number.format(assigned)+")"],
    ...[...totals].sort(([a],[b])=>a.localeCompare(b)).map(([k,n])=>[k,k+" ("+number.format(n)+")"])]);
  group.setAttribute("aria-label","Section");
  group.value = totals.has(state.group) ? state.group : "";
  const search = el("input");
  search.type = "search";
  search.value = state.query;
  const show = choice([["active","Pages with activity"],["all","Every site page"]]);
  show.setAttribute("aria-label","Include");
  show.value = state.show;
  const bar = el("div", undefined, "stats-toolbar");
  bar.append(field("Section",group),field("Find a site page",search),field("Include",show));
  const output = el("div");
  panel.append(bar,output);
  function draw() {
    Object.assign(state,{group:group.value,query:search.value,show:show.value});
    const q = search.value.trim().toLocaleLowerCase("en-CA");
    const selected = rows.filter(r=>(!group.value || r.group===group.value) && (r.views || show.value==="all")
      && (r.title+" "+r.path+" "+r.group).toLocaleLowerCase("en-CA").includes(q));
    const records = selected.map(r=>{
      const link = el("a",r.title);
      link.href=r.path; link.target="_blank"; link.rel="noopener noreferrer";
      return [link,r.group,number.format(r.views),rate(r.views,site)];
    });
    if (!group.value && !q) {
      if (untagged > 0) records.push(["Page unknown · No ID saved","—",number.format(untagged),rate(untagged,site)]);
      if (unnamed > 0) records.push(["Page unknown · ID missing from list","—",number.format(unnamed),rate(unnamed,site)]);
    }
    output.replaceChildren(records.length ? table("Site pageviews · "+labelPeriod(metrics),
      ["Page","Section","Pageviews","Share of site page views"],records) :
      el("p","No matching pages. Choose Every site page to include zero counts."));
  }
  group.addEventListener("change",draw);
  show.addEventListener("change",draw);
  search.addEventListener("input",draw);
  draw();
}

export function renderProductRanking(ranking, metrics, tools, pageState, report, showRecentActions) {
  const tableArea=el("div");
  const renderTable=()=>{
    const data=pageState.bySection?toolTraffic(metrics,tools,true):report;
    tableArea.replaceChildren();
    renderTraffic(tableArea, metrics, tools, pageState, data, showRecentActions);
  };
  if(families(tools).size){
    const level=choice([["tools","Tool totals"],["sections","Individual sections"]]);
    level.value=pageState.bySection?"sections":"tools";
    level.onchange=()=>{pageState.bySection=level.value==="sections";renderTable();};
    const view=el("div",undefined,"section-view");
    view.append(field("Group pageviews by",level),el("p",sectionNote));
    ranking.append(view);
  }
  ranking.append(tableArea);
  renderTable();
}

export function renderTraffic(target, metrics, tools, pageState, report, showRecentActions) {
  const site = metrics.tools.find(row => row.tool === "site")?.views || 0;
  const {rows:all,total}=report;
  const {columns,sorts}=trafficFields(report,metrics);
  const mode=modeOf(metrics);
  const unit=({opens:"filtered opens",clear:"filtered pageviews",automation:"flagged pageviews",reloads:"unflagged refreshes"})[mode] || "recorded pageviews";
  target.append(el("p", `${number.format(total + site)} ${unit} in this period. The homepage and public information pages contributed ${number.format(site)} combined.`));
  renderSitePages(target, metrics, site, pageState);
  if (isBreakdown(mode)) {
    target.append(el("p","Choose Filtered opens to compare first interactions and meaningful actions.","traffic-key"));
  } else {
    const info=el("details",undefined,"traffic-inputs");
    info.append(el("summary","How interactions and meaningful actions count"));
    if (report.hasInputs) info.append(el("p","First interactions count the first mouse, touch or key press on a visible page. Starting a swipe or pressing Tab counts."));
    else if ("interactions" in metrics) info.append(el("p","First interaction counts are unavailable for this period."));
    if (report.hasActions) {
      info.append(el("p",actionExplanation),el("small",metrics.actionReachBegan?"Meaningful action counting began "+utc(metrics.actionReachBegan)+" UTC. "+actionCoverage:waitingForActions));
      if(report.hasActionIps&&!report.recent)info.append(el("small",weekNote(utc(metrics.weeklyBegan))));
      if(!report.hasActionIps)info.append(el("p",signalScope));
    }
    target.append(info);
    if (!report.recent&&!report.hasActionIps) {
      const recent=button("Rank by IPs with a meaningful action · 48h");
      recent.onclick=showRecentActions;
      target.append(recent);
    } else if(!report.hasActions)info.append(el("p","IP estimates for meaningful actions are unavailable for this period."));
    if (report.hasInputs) info.append(el("small","First interaction counting began "+utc(metrics.interactionsBegan)+" UTC. Both measures use filtered opens and count actions within 30 minutes, even if the page opened before this period. People can just read. Bots can interact too."));
  }
  const search = el("input");
  search.type = "search";
  const options=[["active", "Tools with activity"]];
  if(report.outsideLabel) options.push(["outsidePeak","Active outside peak"]);
  options.push(["all", "Every tool"]);
  const display = choice(options);
  const output = el("div"), bar = el("div", undefined, "stats-toolbar");
  search.value=pageState.toolQuery??"";
  display.value=options.some(([key])=>key===pageState.toolShow) ? pageState.toolShow : "active";
  const subjects = new Map();
  for (const row of all) subjects.set(row.subject, (subjects.get(row.subject) || 0) + row.views);
  const subject = choice([["", "All subjects (" + number.format(total) + " views)"],
    ...[...subjects].sort(([a,x],[b,y]) => y-x || a.localeCompare(b))
      .map(([k,n]) => [k,k + " (" + number.format(n) + " views)"])]);
  subject.value = subjects.has(pageState.subject) ? pageState.subject : "";
  subject.addEventListener("change", () => { pageState.subject = subject.value; show(); });
  const sort=choice(sorts);
  // Hourly reports use the legacy peak keys. Carry a minute selection into
  // daily reports without silently turning it into the busiest-day ranking.
  const requested=metrics.hours?({minutePeak:"peak",outsideFive:"outsidePeak"}[pageState.order]??pageState.order):pageState.order;
  if (sorts.some(([id])=>id===requested)) sort.value=requested;
  function changeOrder() {
    pageState.order=metrics.hours?({peak:"minutePeak",outsidePeak:"outsideFive"}[sort.value]??sort.value):sort.value;
    show();
  }
  sort.addEventListener("change",changeOrder);
  const help=rankingHelp(metrics,report);
  const picked=[subject,display,sort].map(wrappingChoice);
  const hint=el("p",undefined,"rank-hint");
  hint.id="rank-hint";
  hint.setAttribute("aria-live","polite");
  sort.setAttribute("aria-describedby",hint.id);
  bar.classList.add("traffic-filters");
  bar.append(field("Tool subject",picked[0].box),field("Find a tool",search),field("Show",picked[1].box),field("Rank by",picked[2].box));
  const note=el("p","Hourly reports end at the last complete minute. Daily reports include today since midnight UTC. A zero means none counted on measured traffic. A dash means no usable measurement. The ≈ symbol marks an estimate. ");
  const explanation = el("a", "How counting works");
  explanation.href = "/about/#counting";
  note.append(explanation);
  const key=el("details");
  key.append(el("summary","How to read this table"),note,fieldGlossary(columns,help.fields));
  if (report.hasReview){
    const held=all.reduce((n,r)=>n+(r.held||0),0);
    const review=el("p",number.format(held)+" opens in possible automation bursts. Shared links can look similar. ","traffic-key");
    const missing=all.reduce((n,r)=>n+(r.kept===null?r.views:0),0);
    if(missing)review.append(number.format(missing)+" opens are on tools without complete burst coverage. Those tools show a dash. ");
    const exclude=button("Compare IPs outside bursts");
    exclude.onclick=()=>{sort.value="keptIps";pageState.order=sort.value;show();};
    review.append(exclude);
    target.append(review);
  }
  if (report.recent||report.weekly) key.append(el("p","Each measured section estimates distinct network addresses for the selected window. Shared Wi-Fi can combine visitors. Changing networks can count someone twice. Bots can count too. Views / IP uses only covered pageviews.","traffic-key"));
  output.className="traffic-ranking";
  let peakCount,rank;
  if(report.outsideLabel) {
    const peakNote=el("div",undefined,"peak-note");
    peakCount=el("strong");
    peakCount.setAttribute("role","status");
    rank=button("Rank outside peak");
    rank.addEventListener("click",()=>{
      sort.value=sort.value==="outsidePeak"?"views":"outsidePeak";
      changeOrder();
    });
    const text=el("div");
    text.append(peakCount,el("span","Set aside each tool’s busiest "+(metrics.hours?"five consecutive minutes":"UTC day")+
      " to see which tools still get traffic. A spike can also come from a shared link. Totals stay unchanged."));
    peakNote.append(text,rank);
    target.append(peakNote);
  }
  const prompt=el("p",hintPrompt,"rank-prompt");
  if(report.hasReview)prompt.prepend(el("strong",burstComparison+" "));
  target.append(bar,hint,key,prompt,output);
  function show() {
    for(const choice of picked)choice.update();
    if(hint.textContent!==help.sorts[sort.value])hint.textContent=help.sorts[sort.value];
    const q = search.value.trim().toLocaleLowerCase("en-CA");
    const matches = all.filter(row => (!subject.value || row.subject === subject.value)
      && matchesName(row,q));
    const filtered=matches.filter(row=>display.value==="outsidePeak" ? row.outsidePeak>0 :
      display.value==="all" || row.views || row.inputs || row.actionSignals);
    output.classList.toggle("rank-actions",sort.value==="actionIps"||sort.value==="actionSignals");
    output.classList.toggle("rank-bursts",sort.value.startsWith("kept"));
    if(peakCount) {
      const measured=matches.filter(r=>r.outsidePeak!==null);
      const outside=measured.filter(r=>r.outsidePeak>0).length;
      peakCount.textContent=measured.length ? "Tools active outside the peak · "+number.format(outside)+" of "+number.format(measured.length)+" measured" : "No peak comparison for these tools";
      const ranked=sort.value==="outsidePeak";
      output.classList.toggle("rank-outside",ranked);
      rank.textContent=ranked?"Rank by total":"Rank outside peak";
      rank.disabled=!measured.length && !ranked;
    }
    if (filtered.length) {
      const wrap=table((pageState.bySection?"Section ranking · ":mode==="opens" || isBreakdown(mode) ? "Tool ranking · " : "Recorded tool pageviews · ") + labelPeriod(metrics),columns,
        orderTraffic(filtered,sort.value).map(r=>trafficCells(r,toolLink(tools,r.id,r.title),report,sort.value)));
      columnHints(wrap,help.fields);
      for(const row of wrap.querySelectorAll("tbody tr")) {
        const item=filtered[row.sectionRowIndex];
        if(item.sections)row.cells[0].append(breakdown(item,tools,"views",unit));
        addBusyHour(row,item,metrics);
      }
      output.replaceChildren(rankingExport(filtered,report,metrics),wrap);
    }
    else output.replaceChildren(el("p", display.value==="outsidePeak" ? "No matching tools had measured activity outside the peak. Choose Tools with activity to see all spikes." :
      q || subject.value ? "No matching tools in this view. Choose Every tool to include zero counts." : "No tool views matched this period and filter."));
  }
  display.addEventListener("change",()=>{pageState.toolShow=display.value;show();});
  search.addEventListener("input",()=>{pageState.toolQuery=search.value;show();});
  show();
}
const hoursLabel = hours => "Last " + hours + (hours === 1 ? " hour" : " hours");
const periods = [
  ...[1,2,4,8,12,24,48].map(hours => [hours + "h", hoursLabel(hours)]),
  ["custom", "Custom hours or days…"], ["1", "Today (UTC)"],
  ["7", "Last 7 days"], ["14", "Last 14 days"], ["28", "Last 28 days"], ["30", "Last 30 days"],
  ["90", "Last 90 days"], ["3m", "Last 3 months"], ["180", "Last 180 days"], ["365", "Last 365 days"],
];
const utc = value => value.slice(0,16).replace("T"," ");
function rollingCoverage(m) {
  if (!m.hours) return null;
  const first = Date.parse(m.available_from);
  const end = Date.parse(m.through);
  if (!Number.isFinite(first)) return {label:"0 min of " + m.hours + " h"};
  if (first <= Date.parse(m.from)) return null;
  const minutes = Math.max(0, (end-first)/60000);
  const duration = [Math.floor(minutes/60) + " h", minutes%60 + " min"]
    .filter(part => !part.startsWith("0 ")).join(" ") || "0 min";
  return {label:duration + " of " + m.hours + " h", minutes,
    fullAt:utc(new Date(first + m.hours*3600000).toISOString())};
}
function labelPeriod(m) {
  return (m.screening?filterLabel(modeOf(m))+" · ":"")+periodName(m);
}
function periodName(m) {
  const partial = rollingCoverage(m);
  if (partial) return "Partial · " + partial.label;
  if (m.hours) return hoursLabel(m.hours);
  const label = m.months ? m.months + " months" : m.days === 1 ? "today (UTC)" : m.days + " days";
  return m.available_from > m.from ? label + " · partial" : label;
}
// Reuse the same report and grouped ranking as the detailed view. Never
// mix a previous period's counts with a new filter or an unavailable read.
function quickTraffic(message, metrics, report) {
  const box=document.getElementById("quick-traffic");
  if (!box) return;
  const period=box.querySelector("#quick-period"), counts=box.querySelector("#quick-counts");
  counts.replaceChildren();
  box.hidden=!message && !metrics;
  period.textContent=message;
  if (!metrics) return;
  const {totalViews,screening,available_from,through}=metrics;
  const site=metrics.tools.find(row=>row.tool==="site")?.views ?? 0;
  const requested=screening?.requestedAt ?? metrics.lifetime?.requestedAt;
  const asOf=metrics.hours ? through : requested ?? through;
  const partial=screening && (screening.measured<screening.recorded ||
    Date.parse(screening.began)>Date.parse(metrics.from));
  const label=periodName(metrics);
  const context=[filterLabel(modeOf(metrics)),label];
  if (partial && !/partial/i.test(label)) context.push("Partial coverage");
  if (typeof asOf==="string") context.push(utc(asOf)+" UTC");
  period.textContent=context.join(" · ");
  if (available_from===null || (screening && !screening.measured)) {
    period.append(" · No measurements");
    return;
  }
  if (![totalViews,report.total,site].every(n=>Number.isSafeInteger(n) && n>=0) ||
      totalViews!==report.total+site || (metrics.lifetime && !screening && !balances(metrics))) {
    period.append(" · Totals disagree. Refresh reports.");
    return;
  }
  for (const [label,value] of [["Total",totalViews],["Tools incl. sections",report.total],["Site pages",site]]) {
    const item=el("div");
    item.append(el("dt",label),el("dd",number.format(value)));
    counts.append(item);
  }
}

function showWindow(target, m, today) {
  const coverage = el("div");
  coverage.id = "traffic-window";
  const partial = rollingCoverage(m);
  if (partial) {
    coverage.className = "partial-window";
    coverage.append(el("strong", "Partial coverage · " + partial.label + " recorded"));
    if (partial.fullAt) {
      coverage.append(el("p", "Minute counts began " + utc(m.available_from) + " UTC. The full " + m.hours +
        "-hour window will be available from " + partial.fullAt + " UTC."));
    }
    coverage.append(el("p", m.screening ? "Only screened pageviews are included. The current minute is still in progress." : "Earlier views are grouped by day. Today includes all recorded views since midnight UTC. Rolling counts exclude the minute still in progress."));
    const jump = button("Show today (UTC)");
    jump.addEventListener("click", today);
    coverage.append(jump);
  } else if (m.hours) {
    coverage.append(el("p", hoursLabel(m.hours) + " · " + utc(m.from) + " to " + utc(m.through) + " UTC. Excludes the minute still in progress."));
  } else if (m.from) {
    coverage.append(el("p", m.days === 1 ? (m.screening ? "Today · "+m.from+" UTC so far." : "Today · Since midnight UTC on " + m.from + ".") : m.from + " through " + m.through + " UTC · Includes today so far."));
    if (m.available_from === null) coverage.append(el("strong", "No traffic totals are available yet."));
    else if (m.available_from > m.from) coverage.append(el("strong", "Partial coverage · Counts begin " + utc(m.available_from) + " UTC."));
  }
  target.append(coverage);
}

function renderTrend(target, metrics, report) {
  const rolling = Boolean(metrics.hours);
  const fine = rolling && [5,15].includes(metrics.slotMinutes) && Array.isArray(metrics.intervals);
  const minutes = fine ? metrics.slotMinutes : 60;
  const series = fine ? metrics.intervals : rolling ? metrics.hourly : metrics.daily;
  if (!Array.isArray(series)) return;
  const length = rolling ? metrics.hours * 60 / minutes : metrics.days;
  const step = rolling ? minutes * 60000 : 86400000;
  const start = metrics.from ? Date.parse(metrics.from) : Date.parse(metrics.through) - (length-1)*step;
  if (!Number.isFinite(start) || !Number.isInteger(length) || length < 1 || length > 365) return;
  const first = metrics.screening?.began ? Date.parse(metrics.screening.began) :
    metrics.available_from === null ? Infinity : metrics.available_from ? Date.parse(metrics.available_from) : -Infinity;
  const counts = new Map(series.map(row => [rolling ? row.slot : row.day, row.views]));
  const rows = Array.from({length}, (_, index) => {
    const at = start + index*step;
    const date = new Date(at).toISOString();
    const key = rolling ? index : date.slice(0,10);
    const partial = first > at && first < at + step;
    return {label:(rolling ? utc(date) : key) + (partial ? " (partial)" : ""),
      views:at+step <= first ? null : counts.get(key) || 0};
  });
  const peak = Math.max(1,...rows.map(row => row.views || 0));
  const details = el("details");
  const frequency = fine ? minutes + "-minute" : rolling ? "Hourly" : "Daily";
  const title = frequency + " pageviews";
  details.append(el("summary", title + " · " + rows[0].label + " to " + utc(metrics.through) + " (UTC)"));
  details.append(el("p", "Includes tool views and the shared site total. A dash means the interval predates the first available count. A zero means no views matched this filter." +
    (rolling ? " Each row starts a " + minutes + "-minute interval." : " The current UTC day is still accumulating.")));
  details.append(table(frequency + " recorded pageviews",
    [rolling ? "Start (UTC)" : "UTC date", "Pageviews", rolling ? "Relative to busiest interval" : "Relative to busiest day"], rows.map(row => {
      if (row.views === null) return [row.label,"—",""];
      const bar = el("meter");
      bar.min = 0;
      bar.max = peak;
      bar.value = row.views;
      bar.setAttribute("aria-label", row.label + " recorded pageviews");
      return [row.label,number.format(row.views),bar];
    })));
  const drilldown = document.createDocumentFragment();
  const inside = rolling ? intervalPanel(drilldown,rows,report,metrics,minutes) : undefined;
  const investigate = rolling ? inspectSpikes(drilldown,metrics,rows,report,minutes) : undefined;
  renderTrafficTrend(target, rows, {rolling,minutes,through:metrics.through,onSelect(index) {
    inside?.(index);
    investigate?.(index);
  }});
  if (!rolling) {
    const growth=el("a","Check tool growth outside suspicious bursts →");
    growth.href="#growth";
    target.append(growth);
    dailyPanel(drilldown,rows);
  }
  target.append(drilldown);
  target.append(details);
}

function renderGitHubDays(output, results) {
  const series = ["views", "clones"].map((metric, i) => dailyTraffic(results[i].value, metric));
  const model = repositoryTrend(...series);
  if (!model) {
    if (results.some(r => r.status === "fulfilled")) output.append(el("p", "No usable daily figures in this response."));
    return;
  }
  output.append(renderSeries(model));
  const details = el("details");
  details.append(el("summary", "Daily GitHub traffic"));
  const rows = model.points.slice().reverse().map(point => [
    point.label, ...point.values.map(value => value === null ? "—" : number.format(value)),
  ]);
  details.append(table("GitHub daily counts", ["UTC date", ...model.metrics], rows));
  output.append(details);
}

function renderGenres(target, catalog, metrics, tools) {
  function leaders(ids) {
    if (!ids.length) return "—";
    const list = el("span");
    ids.forEach((id, i) => {
      if (i) list.append(", ");
      list.append(toolLink(tools, id));
    });
    if (ids.length > 1) list.append(" (tied)");
    return list;
  }
  const groups = genreUsage(catalog, metrics.tools);
  target.append(table("Usage by catalogue genre · " + labelPeriod(metrics),
    ["Genre", "Tool views", "Active / listed browser tools", "Leading tool", "Leader’s share"],
    groups.map(group => [
      group.genre, number.format(group.total), group.active + " / " + group.size,
      leaders(group.leaders),
      rate(group.peak, group.total),
    ])));
  target.append(el("p", "An active tool had at least one view matching the selected filter. The leader’s share is its fraction of matching views within that genre. Only currently listed browser tools are grouped."));
}

// The comparison is independent of the changing pageview window. Loading or
// refreshing CoolCode counts must never request traffic for a GitHub repository.
function githubPanel(target, catalog, metrics, session) {
  const details = el("details"), output = el("div"), siteCount = el("p");
  details.id = "github-traffic";
  const hub = "jsdyer.github.io";
  const genre = choice([]);
  let catalogueStart;
  const tool = choice([]);
  const load = button("Load GitHub traffic");
  const filters = el("div", undefined, "stats-toolbar");
  const insight = el("a", "Open Insights → Traffic on GitHub");
  insight.target = "_blank";
  insight.rel = "noopener noreferrer";
  genre.setAttribute("aria-label", "Comparison genre");
  tool.setAttribute("aria-label", "Comparison tool");
  filters.append(field("Comparison genre", genre), field("Comparison tool", tool), load);
  const notice = status();
  details.append(el("summary", "Compare tool views with GitHub interest"),
    el("p", "GitHub counts activity on the repository over the last 14 days. Changing the CoolCode period only changes the site figures."),
    filters, siteCount, insight, notice, output);
  target.append(details);
  let pending;
  const selected = () => catalog.find(t => t.id === tool.value);
  const repository = () => tool.value === hub ? hub : repoFromSource(selected()?.source);
  function updateCount() {
    const repo = repository();
    const project = selected();
    let local = "";
    if (metrics?.screening && !metrics.screening.measured) {
      local = "No screened traffic available. ";
    } else if (tool.value === hub) {
      if (Number.isSafeInteger(metrics?.totalViews)) local = number.format(metrics.totalViews) + " CoolCode site and tool views · " + labelPeriod(metrics) + ". ";
    } else if (project?.access === "browser" && metrics) {
      const {total,main,count} = comparisonViews(project.id,catalog,metrics.tools);
      local = number.format(total) + " CoolCode views · " + labelPeriod(metrics) + ". ";
      if(count>1) local += number.format(main) + " in the main section and " + number.format(total-main) + " in other sections. ";
      else if(project.parent) local += "Selected section only. ";
    } else if (project?.access === "install") local = "Install-only project. ";
    const shared = repo === hub ? " Counts cover the entire shared site repository." : "";
    siteCount.textContent = local + (repo ? "GitHub · jsdyer/" + repo + "." + shared : "No supported GitHub repository is listed.");
  }
  function selection() {
    pending?.abort();
    const repo = repository();
    load.disabled = !repo;
    output.replaceChildren();
    notice.textContent = "";
    insight.hidden = !repo;
    if (repo) insight.href = "https://github.com/jsdyer/" + repo + "/graphs/traffic";
    else insight.removeAttribute("href");
    updateCount();
  }
  function populateTools() {
    const options = catalog.filter(t => !genre.value || (t.genre || "Unclassified") === genre.value)
      .sort((a,b) => a.title.localeCompare(b.title)).map(t => new Option(t.title,t.id));
    if (!genre.value) options.unshift(new Option("CoolCode site repository", hub));
    tool.replaceChildren(...options);
    selection();
  }
  function populateCatalogue() {
    // A catalogue refresh replaces its rows. Discard results if the selection
    // could now refer to a different repository.
    catalogueStart = catalog[0];
    const genres = [...new Set(catalog.map(t => t.genre || "Unclassified"))].sort();
    genre.replaceChildren(new Option("All genres",""), ...genres.map(g => new Option(g,g)));
    populateTools();
  }
  genre.addEventListener("change", populateTools);
  tool.addEventListener("change", selection);
  populateCatalogue();
  load.addEventListener("click", async () => {
    const repo = repository();
    if (!repo) return;
    pending?.abort();
    pending = new AbortController();
    const signal = pending.signal;
    const current = () => !signal.aborted && !session.signal.aborted && target.isConnected && repo === repository();
    load.disabled = true;
    output.replaceChildren();
    notice.textContent = "Loading GitHub’s last 14 days…";
    const results = await Promise.allSettled(["views","clones"].map(type => gitTraffic(repo, type, session, signal)));
    if (!current()) return;
    const rows = results.map((r,i) => [i ? "Full clones" : "Repository views",
      r.status === "fulfilled" ? number.format(r.value.count) : "Unavailable",
      r.status === "fulfilled" ? number.format(r.value.uniques) : "—"]);
    notice.textContent = results.every(r => r.status === "rejected") ? "GitHub traffic unavailable." :
      "Read " + new Date().toISOString().slice(0,16).replace("T"," ") + " UTC · GitHub updates visitor and clone figures hourly.";
    output.append(table("GitHub repository traffic · last 14 days", ["Metric","Total","Unique"], rows));
    for (const message of new Set(results.filter(r => r.status === "rejected").map(r => r.reason.message)))
      output.append(el("p", message));
    renderGitHubDays(output, results);
    output.append(el("p", "A clone makes a local Git copy of the repository. Fetches update an existing copy and are excluded. GitHub counts distinct cloners across the period. One source can clone repeatedly, and automated builds can count. These figures cannot tell you how many people visited CoolCode."));
    load.disabled = false;
    if (!results.some(r => r.status === "fulfilled")) return;
    const referrers = button("Load GitHub referrers"), sources = el("div");
    sources.setAttribute("role","status");
    output.append(el("h4","Which sites sent visitors to this repository?"),
      el("p","GitHub updates its top ten referring sites daily. Small sources with fewer than three views and unrecognized names are grouped. A referral to GitHub cannot tell us whether anyone followed a link to CoolCode."),
      referrers, sources);
    referrers.addEventListener("click", async () => {
      referrers.disabled = true;
      sources.textContent = "Reading GitHub’s top referring sites…";
      try {
        const sites = await gitTraffic(repo, "referrers", session, signal);
        if (!current()) return;
        if (sites.length) sources.replaceChildren(table("Sources of GitHub repository views · last 14 days", ["Referring site", "Views"],
          sites.map(r => [r.referrer || "Other sources", number.format(r.count)])));
        else sources.textContent = "GitHub supplied no referring sites for this period.";
      } catch (error) {
        if (current()) sources.textContent = error.message;
      } finally {
        if (current()) referrers.disabled = false;
      }
    });
  });
  return nextMetrics => {
    metrics = nextMetrics;
    if (catalogueStart !== catalog[0]) populateCatalogue();
    else updateCount();
  };
}

function renderExperiments(target, rows, cards, tools) {
  if (!rows.length) {
    target.append(el("p", "No featured lineup impressions or clicks were recorded in this period."));
    return;
  }
  target.append(table("Featured cards by experiment and lineup", ["Experiment", "Lineup", "Impressions", "Clicks", "Clicks per impression"], rows.map(row => [
    row.experiment, row.variant.toUpperCase(), number.format(row.impressions), number.format(row.clicks), rate(row.clicks, row.impressions),
  ])));
  target.append(el("p", "Compare lineups from the same experiment and date range. Small samples can change after only a few clicks. The rate divides recorded card clicks by recorded card impressions. Each card can contribute one of each per homepage load. Reloads and blocked requests affect these totals."));
  if (cards?.length) {
    const details = el("details");
    details.append(el("summary", "See individual featured cards"));
    details.append(table("Featured tool performance", ["Tool", "Experiment", "Lineup", "Impressions", "Clicks", "Clicks per impression"], cards.map(row => [
      toolLink(tools, row.tool), row.experiment, row.variant.toUpperCase(),
      number.format(row.impressions), number.format(row.clicks), rate(row.clicks, row.impressions),
    ])));
    target.append(details);
  }
}

// Referrers have their own clock and denominator. Reuse the signed-in seven-day
// response until a new snapshot is requested. No joins to filtered or hourly rows.
function referralPanel(root,session,initial,tools) {
  const aiFilters={};
  const panel = section(root,"Where are we being shared?");
  panel.firstElementChild.id="sharing";
  panel.classList.add("source-window");
  const period = choice(periods.filter(([id])=>id!=="custom"&&!id.endsWith("h")));
  period.value = "7";
  const reload = button("Refresh referrers");
  const toolbar = el("div",undefined,"stats-toolbar");
  toolbar.id="sharing-ai";
  toolbar.append(field("Referrer period",period),reload);
  const note = status(), output = el("div");
  const scope=el("p","Sitewide totals can include bots and refreshes. The traffic filter does not apply here.");
  const edge=el("a","Cloudflare HTTP totals");
  edge.href="#edge-requests";
  const context=el("p","The counter keeps sitewide referrers separately from tool opens. ");
  const performance=el("a","Tool performance");
  performance.href="#tool-performance";
  context.append("Open ",performance," for Cloudflare’s separate sample of sources by tool. ",edge," have no referrers. The firewall report can show some for security events only.");
  const compare=el("a","Compare Google, DuckDuckGo and Bing referrals with filtered opens and tool actions.");
  compare.href="#search-referrals";
  panel.append(toolbar,note,output,scope,context,compare);
  let serial=0, data, update,started=false;
  function showSharing() {
    if(!data||started||panel.hidden||session.signal.aborted)return;
    started=true;
    const ticket=serial;
    readSharing(data.from,data.through,path=>privateRequest(path,session)).then(archive=>{
      if(!session.signal.aborted && ticket===serial)update(archive);
    }).catch(error=>{
      if(session.signal.aborted || ticket!==serial)return;
      if(error.status===401 || error.status===403)return session.lock();
      update(null);
    });
  }
  async function read(saved) {
    const ticket=++serial;
    data=update=null;
    started=false;
    output.replaceChildren();
    note.textContent="Loading referring sites…";
    reload.disabled=true;
    try {
      const next=saved || await getMetrics(session,period.value,"all");
      if(session.signal.aborted || ticket!==serial)return;
      if(modeOf(next)!=="all" || next.hours) throw Error("Daily report required.");
      data=next;
      note.textContent=(data.from===data.through ? data.through : data.from+" to "+data.through)+
        " UTC · Read "+new Date().toISOString().slice(11,16)+" UTC";
      update=renderReferrals(output,data,tools);
      output.append(aiPanel(data,false,aiFilters));
      showSharing();
    } catch(error) {
      if(session.signal.aborted || ticket!==serial)return;
      if(error.status===401 || error.status===403)return session.lock();
      note.textContent="Referrers are unavailable. Select Refresh referrers to try again.";
    } finally {
      if(ticket===serial)reload.disabled=false;
    }
  }
  period.onchange=reload.onclick=()=>read();
  panel.hidden=true;
  read(initial);
  return {panel,showSharing};
}

export function initializeStats(catalog, session, initialMetrics, unlisted = [], notify = () => {}, refreshNames = () => {}, bindTraffic) {
  const root = document.getElementById("statistics");
  root.replaceChildren(el("h2", "Statistics and issue reports"));
  const tools = new Map([...unlisted, ...catalog.filter(t => t.access === "browser")].map(t => [t.id, t]));
  const markView=reportNavigation(root);
  const dailyView=dailyReports(root,session,privateRequest,catalog);
  const {panel:referrals,showSharing}=referralPanel(root,session,initialMetrics,tools);
  const archive=section(root,"Incident archive");
  const loadArchive=initializeIncidents(archive,session,privateRequest,tools);
  const savedRankings=rankingHistory(tools,session,privateRequest);
  const guide=section(root,"What happens after 48 hours?");
  guide.classList.add("report-guide");
  reportGuide(guide);
  const access = section(root, "Traffic overview");
  const extra=el("div");
  root.append(extra);
  const pageState = {open:false,group:"",query:"",show:"active"};
  const period = choice(periods);
  period.value = "7";
  const load = button("Refresh reports");
  load.type = "submit";
  const controls = el("form", undefined, "stats-toolbar");
  const selector = field("Reporting period", period);
  const filter = choice([]);
  filter.setAttribute("aria-label","Traffic filter");
  const trafficFilter = field("Traffic filter",filter);
  const filterHelp=el("p",undefined,"traffic-key");
  const retention=el("details",undefined,"report-tip");
  const explain=el("a","What we keep");
  explain.href="#counting";
  const cases=el("a","Incident archive");
  cases.href="#incidents";
  retention.append(el("summary","How long are reports kept?"),"Daily totals stay available. The ",cases," saves unusual bursts automatically before routine minute detail expires after 48 hours. ",explain);
  const amount = el("input");
  Object.assign(amount, {type:"number", min:"1", step:"1", value:"6", required:true});
  const unit = choice([["h","Hours (1–48)"], ["","UTC days (1–365)"]]);
  const quantity = field("Last", amount);
  const units = field("Time unit", unit);
  const hint = el("p", "Hours end at the last complete minute. Days include today since midnight UTC. Apply to update the report below.");
  hint.hidden = true;
  const live=el("input");
  live.type="checkbox";
  const liveText=el("span","Update pageviews every minute");
  const liveLabel=el("label",undefined,"live-traffic-toggle");
  liveLabel.append(live,liveText);
  const lastTick=el("small","");
  controls.append(selector, trafficFilter, load,liveLabel,lastTick);
  const notice = status();
  const results = el("div");
  access.append(controls, hint, filterHelp, retention, notice);
  const updateGitHub = githubPanel(access, catalog, null, session);
  access.append(results);
  publicIssues(extra, catalog);
  searchConsole(extra, catalog, tools);
  searchPhrases(extra);

  // The links are mounted before the first async load so bookmarks also work
  // after sign-in. Moving between reports does not discard selections.
  let view="statistics";
  function selectView(id=view) {
    view=(id==="sharing"||id==="sharing-ai")?"referrers":views.has(id)?id:"statistics";
    markView(view);
    const overview=view==="statistics";
    extra.hidden=!overview;
    referrals.hidden=view!=="referrers";
    if(!referrals.hidden)showSharing();
    guide.hidden=view!=="counting";
    archive.hidden=view!=="incidents";
    if(!archive.hidden)loadArchive();
    access.hidden=dailyView(view) || !referrals.hidden || !guide.hidden || !archive.hidden;
    access.dataset.report=view;
    access.firstElementChild.hidden=view==="country-map" || view==="user-agents";
    filterHelp.hidden=!overview && view!=="tool-rankings" && (view==="user-agents" || !isBreakdown(filter.value));
    access.firstElementChild.textContent=overview?"Traffic overview":views.get(view);
    retention.hidden=!overview && view!=="spikes";
    access.querySelector("#github-traffic").hidden=!overview;
    for(const section of results.children) section.hidden=!overview && section!==results.firstElementChild;
    const page=results.firstElementChild;
    if(!page)return;
    for(const child of page.children) child.hidden=!overview && child.dataset.view!==view;
    if(view==="networks") {
      const networks=page.querySelector(".asn-report");
      if(networks)networks.open=true;
    }
  }
  root.addEventListener("reportnavigate",event=>{
    if(event.detail==="sharing-ai"||event.detail==="sharing"){
      const ai=event.detail==="sharing-ai";
      referrals.dataset.ai=ai?'1':'0';
      referrals.querySelector(ai?'.sharing-filters [data-ai]':'.sharing-filters button')?.click();
    }
    selectView(event.detail);
  });
  selectView();

  let serial = 0;
  // Background refreshes and issue edits keep using the last applied window.
  let applied = period.value;
  function updateLimit() {
    amount.max = unit.value === "h" ? "48" : "365";
  }
  unit.addEventListener("change", updateLimit);
  function selectPeriod() {
    const custom = period.value === "custom";
    hint.hidden = !custom;
    load.textContent = custom ? "Apply and refresh" : "Refresh reports";
    if (custom) {
      updateLimit();
      load.before(quantity, units);
      amount.focus();
    } else {
      quantity.remove();
      units.remove();
      applied = period.value;
      refresh();
    }
  }
  period.addEventListener("change", selectPeriod);
  bindTraffic(filter, session.signal, ()=>refresh());
  controls.addEventListener("submit", event => {
    event.preventDefault();
    applied = period.value === "custom" ? String(amount.valueAsNumber) + unit.value : period.value;
    refresh();
  });
  let updating=false, timer, resumeAt=0;
  function updateBudget(budget){
    resumeAt=0;
    if(!budget)return;
    if(['low','reserve'].includes(budget.mode)){
      resumeAt=Date.parse(budget.day)+86400000;
      lastTick.textContent="D1 "+(budget.mode==="reserve"?"reserve":"low usage")+" mode. Automatic updates pause until 00:00 UTC. Manual refresh remains available.";
    }else if(budget.burstAt){
      lastTick.textContent="Burst protection reduced some secondary breakdowns today. Filtered opens still count.";
    }
  }
  const canRead=()=>live.checked && !access.hidden && !document.hidden && !session.signal.aborted &&
      !load.disabled && !updating && results.querySelector(".stats-section") &&
      (!root.closest("details")||root.closest("details").open);
  function schedule() {
    clearTimeout(timer);
    if(!session.signal.aborted&&live.checked&&!document.hidden)
      timer=setTimeout(tick,Math.max(62000-Date.now()%60000,resumeAt-Date.now()+2000));
  }
  function inspecting(page) {
    if (page.contains(document.activeElement))return true;
    return [...page.querySelectorAll('details[open],button[aria-expanded="true"]')]
      .some(node=>!node.closest("[hidden]") && !(view==="networks" && node.matches(".asn-report")));
  }
  async function tick() {
    if(!canRead()){schedule();return;}
    const old=results.querySelector(".stats-section");
    if(inspecting(old)){
      lastTick.textContent="Paused while you inspect the report.";
      schedule();return;
    }
    const ticket=serial;
    updating=true;
    try{
      const metrics=await getMetrics(session,applied,filter.value,true);
      if(ticket!==serial||session.signal.aborted||!live.checked||document.hidden||!old.isConnected||
         inspecting(old))return;
      updateBudget(metrics.budget);
      if(metrics.paused)return;
      const next=section(document.createDocumentFragment(),"Pageviews");
      renderViews(next,metrics);
      old.replaceWith(next);
      const genre=results.querySelector(".traffic-genres");
      if(genre) {
        const replacement=section(document.createDocumentFragment(),"Genre usage");
        replacement.classList.add("traffic-genres");
        if (!metrics.screening || metrics.screening.measured) renderGenres(replacement,catalog,metrics,tools);
        else replacement.append(el("p","No measurements for this period and filter."));
        genre.replaceWith(replacement);
      }
      selectView();
      updateGitHub(metrics);
      lastTick.textContent="Pageviews updated "+new Date().toISOString().slice(11,19)+" UTC";
    }catch(error){
      if(ticket===serial&&!session.signal.aborted){
        if(error.status===401||error.status===403)return session.lock();
        lastTick.textContent="Live update missed. Showing the last reading.";
        quickTraffic("Traffic update missed. Refresh reports.");
      }
    }finally{updating=false;schedule();}
  }
  live.onchange=()=>{if(!resumeAt)lastTick.textContent=live.checked?"Updates after each completed minute.":"";schedule();};
  document.addEventListener("visibilitychange",schedule,{signal:session.signal});
  session.signal.addEventListener("abort",()=>{clearTimeout(timer);quickTraffic("");},{once:true});
  refresh(modeOf(initialMetrics)===filter.value ? initialMetrics : null);
  return () => refresh();

  function renderViews(traffic,metrics){
      function group(id) {
        const box=el("div");
        box.dataset.view=id;
        traffic.append(box);
        return box;
      }
      const overview=group("statistics");
      compareTraffic(overview,metrics.comparison);
      const report=toolTraffic(metrics,tools);
      if (metrics.screening) {
        const {recorded,measured,included,began}=metrics.screening;
        const box=el("div",undefined,"partial-window");
        const mode=modeOf(metrics);
        const navigation=mode==="opens" || mode==="reloads";
        const label=({opens:"filtered opens",automation:"pageviews flagged as automated",reloads:"unflagged refreshes",
          clear:"pageviews without a recognised automation signal"})[mode];
        box.append(el("strong",number.format(included)+" "+label),
          el("p",mode==="opens" ? number.format(recorded)+" recorded · "+number.format(metrics.screening.flagged)+" flagged with known navigation · "+
            number.format(metrics.screening.reloads)+" unflagged refreshes · "+number.format(recorded-measured)+" before open counting or without navigation data. These three groups are excluded." :
            mode==="reloads" ? number.format(measured)+" of "+number.format(recorded)+" pageviews had known navigation · "+
            number.format(measured-included)+" were flagged or were not refreshes · "+number.format(recorded-measured)+" lacked navigation data." :
            number.format(measured)+" of "+number.format(recorded)+" pageviews screened · "+
            number.format(measured-included)+(mode==="automation"?" unflagged":" excluded")+" · "+number.format(recorded-measured)+" unmeasured and left out."),
          el("p",(began?(navigation?"Navigation reporting":"Screening")+" began "+utc(began)+" UTC. ":"No coverage yet. ")+
            "Page and tool totals, graphs and view-based IP estimates use this filter. Interactions and meaningful actions always use filtered opens. Choose All recorded views for daily bot names and audience groups."));
        overview.append(box);
        if(!measured) overview.append(el("p",navigation?"No known navigation data for this period.":"No screened traffic available for this period. Earlier traffic cannot be classified retrospectively."));
      }
      if(!metrics.screening || metrics.screening.measured) trafficSummary(overview,report,metrics,()=>{
        period.value="48h";
        selectPeriod();
        period.focus();
      });
      const trend=group("spikes");
      showWindow(trend, metrics, () => {
        period.value = "1";
        selectPeriod();
        period.focus();
      });
      const counting = el("details");
      counting.append(el("summary", "Which visits count?"), el("p", "A participating page counts when its report arrives and matches the chosen filter. Filtered opens exclude reloads. Same-tool repeats can include later visits and different people on a shared connection. Changing filters on the same page usually adds no view. Some pages omit the counter. Browser blocking, Do Not Track and Global Privacy Control can prevent reports. Coverage expanded on December 3, 2026. Featured card impressions and clicks are separate."));
      overview.append(counting);
      renderRequests(overview,metrics);
      if(!metrics.hours) {
        const start=button("Inspect the last 12 hours");
        start.onclick=()=>{period.value="12h";selectPeriod();period.focus();};
        const tip=el("div",undefined,"report-zoom");
        tip.append(start,el("span","To investigate a spike, choose a period in hours. The chart will show when it happened and which tools were busy."));
        trend.append(tip);
      } else {
        trend.append(el("p","Choose a bar or select Peak, then open Investigate a spike below the chart to compare tools, browser names and networks.","traffic-key"));
      }
      renderTrend(trend, metrics, report);
      const map=group("country-map");
      renderCountryMap(map,metrics,modeOf(metrics));
      const empty=map.querySelector(".cm-empty");
      if (empty && metrics.screening) {
        empty.append(el("p","For a wider comparison, choose All recorded views above. This includes bots and refreshes and also changes Data Drawer."));
      }
      renderAgents(group("user-agents"),metrics);
      const networks=group("networks");
      renderNetworks(networks,metrics);
      if(!networks.childElementCount) networks.append(el("p","Network counts are unavailable for this report."));
      if (!metrics.screening) {
        renderAudience(traffic, metrics);
        renderSignals(traffic, metrics);
      }
      const ranking=group("tool-rankings");
      if(metrics.screening && !metrics.screening.measured && !report.interactionTotal && !report.hasActions) {
        ranking.append(el("p","No views were measured with this filter in this period."));
      } else {
        renderProductRanking(ranking, metrics, tools, pageState, report, ()=>{
            pageState.order="actionIps";
            pageState.toolShow="active";
            period.value="48h";
            selectPeriod();
            period.focus();
        });
        renderTrafficLab(traffic, report, metrics);
      }
      ranking.append(savedRankings);
      countCheck(traffic, metrics);
      quickTraffic("",metrics,report);
  }
  async function refresh(savedMetrics) {
    const request = ++serial;
    filterHelp.textContent=filterNotes.get(filter.value)+" This choice also applies to Data Drawer.";
    load.disabled = true;
    lastTick.textContent="";
    notice.classList.remove("report-ready");
    notice.textContent = "Loading private reports…";
    quickTraffic("Loading traffic…");
    results.replaceChildren();
    updateGitHub(null);
    try {
      // An inbox outage should leave the independent traffic report usable.
      const issues = getReports(session).catch(error => {
        if (error.status === 401 || error.status === 403 || session.signal.aborted) throw error;
        return null;
      });
      const [metrics, reports] = await Promise.all([savedMetrics || getMetrics(session, applied, filter.value), issues, savedMetrics ? null : refreshNames()]);
      if (serial !== request || session.signal.aborted) return;
      updateBudget(metrics.budget);
      schedule();
      tools.clear();
      for (const tool of [...unlisted, ...catalog.filter(t => t.access === "browser")]) tools.set(tool.id, tool);
      const traffic = section(results, "Pageviews");
      renderViews(traffic,metrics);
      updateGitHub(metrics);
      const genre=section(results, "Genre usage");
      genre.classList.add("traffic-genres");
      if (!metrics.screening || metrics.screening.measured) renderGenres(genre,catalog,metrics,tools);
      else genre.append(el("p","No measurements for this period and filter."));
      if(!metrics.screening){
        const features = section(results, "Featured lineup performance");
        renderExperiments(features, metrics.experiments, metrics.cards, tools);
      }
      const inbox = section(results, "Site issue inbox");
      inbox.id = "feedback";
      if (reports === null) inbox.append(el("p","Visitor reports are unavailable. Refresh reports to try again."));
      else renderInbox(inbox, reports, tools, async (action, id, newStatus) => {
        action.disabled = true;
        try {
          await setReportStatus(session, id, newStatus);
          if (serial === request) await refresh();
        } catch (error) {
          if (error.status === 401 || error.status === 403) return session.lock();
          if (serial === request) { notice.classList.remove("report-ready"); notice.textContent = error.message; action.disabled = false; }
        }
      });
      selectView();
      notify(reports);
      notice.textContent = reports === null ? "Traffic loaded. Visitor reports are unavailable." : "Private reports loaded.";
      notice.classList.toggle("report-ready",reports !== null);
    } catch (error) {
      if (serial !== request || session.signal.aborted) return;
      notify(null);
      quickTraffic("Traffic unavailable. Refresh reports.");
      if (error.status === 401 || error.status === 403) return session.lock();
      notice.textContent = error.message;
    } finally {
      if (serial === request) load.disabled = false;
    }
  }
}

export async function privateRequest(path, session, init = {}) {
  const { SERVICE } = await import("../assets/service.mjs?v=api-1");
  const base = new URL(SERVICE);
  if (base.protocol !== "https:") throw new Error("The private reporting service is unavailable.");
  const response = await ownerFetch(session,path,new URL(path, base), {
    method: init.method || "GET", body: init.body, credentials: "omit", cache: "no-store",
    redirect: "error", referrerPolicy: "no-referrer", signal: AbortSignal.any([session.signal, AbortSignal.timeout(15000)]),
    headers: { Authorization: "Bearer " + session.token, ...(init.body && { "Content-Type": "application/json" }) },
  });
  if (!response.ok) {
    const message = response.status === 401 || response.status === 403
      ? "Access was denied. Check your private reporting credential."
      : response.status === 429 ? "The reporting limit was reached. Try again shortly."
      : "The private reporting service could not complete the request. Try again later.";
    const error = new Error(message);
    error.status = response.status;
    throw error;
  }
  return response.status === 204 ? null : response.json();
}

function renderInbox(target, reports, tools, apply) {
  if (!reports.length) {
    target.append(el("p", "No issue reports returned."));
    return;
  }
  const list = el("div");
  for (const report of reports) {
    const item = el("details");
    const tool = tools.get(report.tool)?.title || report.tool || "Homepage";
    const label = report.status === "resolved" ? "Resolved" : "Open";
    const summary = el("summary", `${label} · ${tool} · ${report.category} · ${report.created}`);
    item.append(summary);
    if (tools.has(report.tool)) item.append(toolLink(tools, report.tool));
    item.append(el("p", report.description));
    const next = label === "Open" ? "resolved" : "open";
    const action = button(next === "open" ? "Reopen report" : "Mark resolved");
    action.addEventListener("click", () => apply(action, report.id, next));
    item.append(action);
    list.append(item);
  }
  target.append(list);
}

export async function getMetrics(session, period, mode="all", live=false) {
  const key = String(period);
  const valid = key === "3m" || (/^[1-9]\d?h$/.test(key) && Number(key.slice(0,-1)) <= 48)
    || (/^[1-9]\d{0,2}$/.test(key) && Number(key) <= 365);
  if (!valid) throw new Error("Unknown reporting period.");
  const query = key.endsWith("h") ? "hours=" + key.slice(0,-1) : key.endsWith("m") ? "months=" + key.slice(0,-1) : "days=" + key;
  if (!filters.has(mode)) throw Error("Unknown traffic filter.");
  const data = await privateRequest("/admin/stats?" + query + (mode==="all" ? "" : "&traffic="+mode) + (live?"&live=1":""), session);
  if(live && data.paused===true && ["low","reserve"].includes(data.budget?.mode))return data;
  if(!matchesFilter(data,mode)) throw Error("The returned counts do not match the selected filter. Refresh to try again.");
  if ((key.endsWith("h") && data.hours !== Number(key.slice(0,-1))) ||
      (key.endsWith("m") && data.months !== Number(key.slice(0,-1))) ||
      (/^\d+$/.test(key) && data.days !== Number(key))) {
    throw new Error("The service did not return the selected reporting period. Refresh and try again.");
  }
  if (!Array.isArray(data.tools) || !Array.isArray(data.experiments)) throw new Error("The service returned an unreadable traffic report.");
  return data;
}
async function getReports(session) {
  const data = await privateRequest("/admin/reports", session);
  if (!Array.isArray(data.reports)) throw new Error("The service returned an unreadable issue list.");
  return data.reports;
}
async function setReportStatus(session, id, status) {
  return privateRequest("/admin/reports/" + encodeURIComponent(id), session, {
    method: "PATCH", body: JSON.stringify({ status }),
  });
}
