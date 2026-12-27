import {productViews} from './traffic-sections.mjs';
// Only reduce aggregate counts and public catalogue fields. Never retain the
// underlying owner report, request metadata, experiment IDs or visitor estimates.
import {repoFromSource} from './interest.mjs';
import {filterHelp, filterLabel, modeOf} from './traffic-filter.mjs';
import {balances} from './count-check.mjs';

const DAY = 86400000;
const count = n => Number.isSafeInteger(n) && n >= 0;
const sum = rows => rows.reduce((n, r) => n + r.value, 0);
export const number = n => n.toLocaleString('en-CA', {maximumFractionDigits: 1});
const ratio = (n, total) => total ? number(100*n/total) + '%' : '—';
const iso = ms => new Date(ms).toISOString().slice(0,10);
const date = d => typeof d === 'string' && /^\d{4}-\d\d-\d\d$/.test(d) &&
  Number.isFinite(Date.parse(d)) && iso(Date.parse(d)) === d;
const order = (a,b) => b.value-a.value || a.label.localeCompare(b.label,'en-CA');
const peak = rows => rows.reduce((a,b) => !a || a.value < b.value ? b : a, null);
const chart = (id, tab, title, unit, rows, insight, type = 'rank') =>
  ({id, tab, title, unit, rows, insight, type});

function grouped(items, label, value = () => 1) {
  const groups = new Map();
  for (const item of items) {
    const key = label(item);
    groups.set(key, (groups.get(key) ?? 0) + value(item));
  }
  return Array.from(groups, ([label,value]) => ({label,value})).sort(order);
}
function running(rows) {
  let total = 0;
  return rows.map(row => ({...row, value: total += row.value}));
}
function calendar(first, last, values) {
  const rows = [];
  for (let t=Date.parse(first); t<=Date.parse(last); t+=DAY) {
    const label = iso(t);
    rows.push({label, value: values.get(label) ?? 0});
  }
  return rows;
}
const subject = item => item.genre || 'Other';

// A daily window ends today, so the lifetime remainder precedes this window.
// Show a milestone only when the independent components balance exactly.
function progress(report, cumulative) {
  if (!report.totalViews) return 'No views recorded in this window.';
  if (!report.screening && balances(report)) {
    const {views, outside} = report.lifetime;
    const step = 10 ** Math.max(0, Math.floor(Math.log10(views))-1);
    const milestone = Math.floor(views/step)*step;
    if (milestone>outside) {
      const when = cumulative.find(r=>outside+r.value>=milestone);
      return 'CoolCode reached '+number(milestone)+' all-time views on '+when.label+
        ' UTC. The chart counts only the views added during this window.';
    }
  }
  return 'Half of this window’s views were in by '+cumulative.find(r=>r.value>=report.totalViews/2).label+
    '. The line starts with the first covered date.';
}

export function website(report, catalog) {
  const {from, through, days, available_from: available, daily, totalViews, tools} = report;
  const invalid = () => Error('The daily counts do not match this period. Refresh the website figures.');
  if (!date(from) || !date(through) || !count(days) || !days || days>365 ||
      Date.parse(through)-Date.parse(from)!==(days-1)*DAY ||
      !Array.isArray(daily) || !count(totalViews) || !Array.isArray(tools)) throw invalid();
  const mode = modeOf(report);
  const f = report.screening;
  if (f && !f.measured) throw Error('No measured traffic in this period for the selected filter. Try another period or filter.');
  if (available === null) throw Error('The counter has no recorded dates yet.');
  if (!date(available) || available>through) throw invalid();
  const start = available > from ? available : from;
  const values = new Map(), views = new Map();
  for (const {day, views:n} of daily) {
    if (!date(day) || day<start || day>through || !count(n) || values.has(day)) throw invalid();
    values.set(day, n);
  }
  for (const {tool, views:n} of tools) {
    if (typeof tool !== 'string' || !count(n) || views.has(tool)) throw invalid();
    views.set(tool,n);
  }
  const timeline = calendar(start, through, values);
  if (sum(timeline)!==totalViews || [...views.values()].reduce((a,b) => a+b,0)!==totalViews) throw invalid();
  timeline.at(-1).partial = true;
  if (f?.began && Date.parse(f.began) > Date.parse(start)) timeline[0].partial = true;
  const complete = timeline.filter(row=>!row.partial);
  const cumulative = running(timeline);
  const high = peak(complete);
  const {tools:products,values:totals}=productViews(catalog,views);
  const browser = products.filter(t => t.access==='browser');
  const byTool = browser.map(t => ({value:totals.get(t.id) ?? 0})).sort(orderByCount);
  const matched = sum(byTool);
  const active = byTool.filter(r=>r.value>0).length;
  const shares = running(byTool);
  const half = matched && shares.findIndex(r => r.value >= matched/2) + 1;
  const groupViews = grouped(browser, subject, t => totals.get(t.id) ?? 0);
  const lead = groupViews[0];
  const period = start+' to '+through+' UTC';
  const counter = !f && balances(report) ? [report.lifetime.views,'All-time views'] : [sum(timeline.slice(0,-1)),'Before today'];
  return {
    period:filterLabel(mode)+' · '+period, days, mode,
    notice: f ? number(f.included)+' of '+number(f.recorded)+' pageviews included · '+number(f.measured-f.included)+' excluded · '+
      number(f.recorded-f.measured)+(mode==='reloads'?' without navigation data. ':' unmeasured. ')+
      (f.began?'Filter available since '+f.began.slice(0,16).replace('T',' ')+' UTC.':'') : '',
    metrics: [[totalViews,'Window views'],counter,[active,'Tools viewed']],
    source: 'CoolCode page counter · '+period+'. '+(start>from ? 'Counting starts partway through this range. ' : '')+
      'Today is still in progress. '+filterHelp.get(mode)+' '+
      'A covered date without a count shows zero. ' +
      'Daily totals include site pages and tools. Subject and concentration charts cover '+number(matched)+' views of '+
      number(browser.length)+' currently listed browser tools. The other '+number(totalViews-matched)+' views stay outside that breakdown.',
    charts: [
      chart('daily','Daily','When did the site get the most views?', 'pageviews', timeline,
        high?.value ? high.label+' was the busiest full day with '+number(high.value)+' views. Full days averaged '+number(sum(complete)/complete.length)+' views.' : 'No completed date in this window has a recorded view yet.', 'time'),
      chart('total','Running total','How quickly did the views add up?', 'views so far', cumulative,
        progress(report,cumulative), 'time'),
      chart('subjects','Subjects','Which subjects drew the most views?', 'tool views', groupViews,
        matched ? lead.label+' accounted for '+ratio(lead.value,matched)+' of views across current browser tools.' : 'No browser tool views recorded yet.'),
      chart('share','Half the views','How many tools account for half the views?', 'views combined',
        matched ? shares.slice(0,active).map((r,i)=>({label:i ? 'Top '+(i+1)+' tools' : 'Top tool',value:r.value})) : [],
        matched ? 'It took '+number(half)+' of the '+number(active)+' active tools to reach half of the '+number(matched)+
          ' tool views. Move along the curve from the busiest tool to the least visited.' : 'No browser tool views recorded yet.', 'share'),
    ],
  };
}
function orderByCount(a,b) {return b.value-a.value;}

export function catalogue(catalog) {
  catalog=catalog.filter(t=>!t.parent);
  const browser = catalog.filter(t=>t.access==='browser');
  const install = catalog.filter(t=>t.access==='install');
  const repos = grouped(catalog.map(t=>repoFromSource(t.source)?.toLowerCase()).filter(Boolean), name=>name);
  const counts = rows => grouped(rows, subject);
  function mix(id, tab, title, items) {
    const rows = counts(items);
    return chart(id, tab, title, 'tools', rows, rows.length ?
      rows[0].label+' makes up '+ratio(rows[0].value,items.length)+' of this selection across '+rows.length+' subjects.' : 'No tools in this selection.');
  }
  return {
    period:'Current catalogue',
    metrics:[[catalog.length,'Listed tools'], [browser.length,'In browser'], [install.length,'Install only']],
    source:'CoolCode’s published catalogue. Each listing has one primary subject and access type. Browser tools with an optional install also count once. A single source repository can host several listings.',
    charts:[
      mix('all','All tools','What fills the catalogue?',catalog),
      mix('browser','Browser','Which subjects run in the browser?',browser),
      mix('install','Install only','What can you install?',install),
      chart('shared','Shared code','Which projects house more than one tool?', 'listings',
        repos.filter(r=>r.value>1), number(sum(repos))+' listings link to '+number(repos.length)+' distinct jsdyer repositories. '+
          number(repos.filter(r=>r.value===1).length)+' of those repositories have one listing.'),
    ],
  };
}

export function github({rows, expected}, today) {
  if (!rows.length || !date(today)) throw Error('No matching public repositories were available. Refresh GitHub to try again.');
  const languages = grouped(rows, r=>r.language || 'Unclassified');
  const dated = rows.filter(r=>r.created && r.created<=today);
  const months = grouped(dated,r=>r.created.slice(0,7)).sort((a,b)=>a.label.localeCompare(b.label));
  const series = [];
  if (months.length) {
    const totals = new Map(months.map(r=>[r.label,r.value]));
    const month = new Date(months[0].label+'-01T00:00:00Z');
    while (month.getTime()<=Date.parse(today)) {
      const label = iso(month).slice(0,7);
      series.push({label,value:totals.get(label) ?? 0});
      month.setUTCMonth(month.getUTCMonth()+1);
    }
    series.at(-1).partial = true;
  }
  const daily = new Map(grouped(dated,r=>r.created).map(r=>[r.label,r.value]));
  const recent = calendar(iso(Date.parse(today)-59*DAY), today, daily);
  recent.at(-1).partial=true;
  const busiest = peak(recent);
  const bands = ['Today','1–6 days','7–29 days','30–89 days','90+ days','Date unavailable'].map(label=>({label,value:0}));
  for (const r of rows) {
    const age = r.pushed ? (Date.parse(today)-Date.parse(r.pushed))/DAY : -1;
    bands[age<0 ? 5 : age===0 ? 0 : age<7 ? 1 : age<30 ? 2 : age<90 ? 3 : 4].value++;
  }
  const pushed = bands[0].value+bands[1].value;
  const stars = rows.reduce((n,r)=>n+r.stars,0), forks=rows.reduce((n,r)=>n+r.forks,0);
  const unit = 'repositories';
  return {
    period:'Public GitHub · '+today+' UTC',
    metrics:[[rows.length,'Repositories'],[stars,'Stars'],[forks,'Forks']],
    source:'GitHub’s public jsdyer repository list matched '+number(rows.length)+' of '+number(expected)+
      ' unique sources in the current catalogue. Each repository counts once. Creation dates are available for '+number(dated.length)+
      '. Dates describe repositories still linked today and can predate a tool’s launch. Current periods are incomplete. Stars and forks are current totals.',
    charts:[
      chart('created','New projects','When did the repositories start?',unit,recent,
        sum(recent) ? number(sum(recent))+' of today’s repositories were created over the past 60 days (UTC). The busiest date so far was '+
        busiest.label+' with '+number(busiest.value)+'.' : 'No recorded repository creations in these 60 days.', 'time'),
      chart('history','Growth','How did the collection grow?',unit,running(series),
        'Each point includes all current repositories created by that month. Missing creation dates are excluded.', 'time'),
      chart('languages','Languages','What powers the projects?',unit,languages,
        languages[0].label+' accounts for '+ratio(languages[0].value,rows.length)+' of the matched repositories. Each project counts once under its primary language on GitHub.'),
      chart('pushes','Last push','How recently did the code change?',unit,bands.filter((r,i)=>i<5||r.value),
        number(pushed)+' repositories had their latest push within seven UTC dates. A push can come from automation. Each repository appears in one bar.'),
    ],
  };
}
