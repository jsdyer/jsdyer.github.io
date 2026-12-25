// Only fixed family labels may reach the dashboard, even on a malformed reply.
// Keep these in step with the Worker. Never render a client-supplied agent.
const families = new Set([
  'Googlebot','Other Google','Bingbot','Other Bing','OAI-SearchBot','OAI-AdsBot','Amzn-SearchBot','Amzn-User','GPTBot','ChatGPT-User',
  'ClaudeBot','Claude-SearchBot','Claude-User','PerplexityBot','Perplexity-User','Amazonbot',
  'Applebot','Bytespider','Meta','Common Crawl','Internet Archive','DuckDuckGo','Other search',
  'SEO crawlers','Link previews','Other crawler','Headless browser','Script','WebDriver','Unnamed verified bot'
]);
export function isAutomationFamily(value) {
  return families.has(value);
}
const groups = new Map([
  ['canada','Canada'],
  ['access','Broadband or mobile'],
  ['canadaAccess','Canada on broadband or mobile']
]);
const count = value => Number.isSafeInteger(value) && value >= 0;
const format = value => value.toLocaleString('en-CA');
const share = (n,d) => n > 0 && n/d < .0005 ? '<0.1%' : n < d && n/d >= .9995 ? '>99.9%' :
  (n/d).toLocaleString('en-CA',{style:'percent',maximumFractionDigits:1});

function datesFor(m) {
  const dates = new Map();
  if (m.hours || m.screening || !Array.isArray(m.daily) || m.daily.length > 365) return null;
  for (const row of m.daily) {
    if (!row) return null;
    const {day,views} = row;
    if (typeof day !== 'string' || !/^\d{4}-\d\d-\d\d$/.test(day) || !count(views) ||
        dates.has(day) || day < m.from || day > m.through) return null;
    dates.set(day,views);
  }
  return dates;
}

// Automation counts predate family attribution. Compare the portions covered
// without assigning an identity to older signals or filling in missing days.
export function botSummary(m, selected = '') {
  const dates = datesFor(m), seen = new Set(), totals = new Map(), counted = new Map();
  if (!dates || !Array.isArray(m.botDays) || selected && !dates.has(selected)) return null;
  let views = 0, verified = 0;
  for (const row of m.botDays) {
    if (!dates.has(row?.day) || !families.has(row.family) || !count(row.views) || !row.views ||
        !count(row.verified) || row.verified > row.views) return null;
    const id = row.day + '/' + row.family;
    if (seen.has(id)) return null;
    seen.add(id);
    const total = (counted.get(row.day) || 0) + row.views;
    if (total > dates.get(row.day)) return null;
    counted.set(row.day, total);
    if (selected && row.day !== selected) continue;
    const r = totals.get(row.family) || {family:row.family,views:0,verified:0};
    r.views += row.views;
    r.verified += row.verified;
    views += row.views;
    verified += row.verified;
    totals.set(row.family, r);
  }
  if (!count(views)) return null;
  let flagged = 0;
  const covered = new Set();
  for (const row of Array.isArray(m.automationDays) ? m.automationDays : []) {
    if (selected && row?.day !== selected) continue;
    if (!dates.has(row?.day) || covered.has(row.day)) return null;
    const {measured,declared,automated,verified} = row, hits = declared + automated + verified;
    if (![measured,declared,automated,verified].every(count) || hits > measured ||
        measured > dates.get(row.day) || hits < (counted.get(row.day) || 0)) return null;
    covered.add(row.day);
    flagged += hits;
  }
  if (!covered.size || !count(flagged) || [...counted.keys()].some(day =>
    (!selected || day === selected) && !covered.has(day))) flagged = null;
  return {views, verified, flagged,
    rows:[...totals.values()].sort((a,b) => b.views - a.views || a.family.localeCompare(b.family))};
}

function validSegments(row, max) {
  if (!count(row?.clear) || row.clear > max) return false;
  for (const key of groups.keys()) {
    if (row[key] !== null && (!count(row[key]) || row[key] < 5 || row[key] > row.clear)) return false;
  }
  return row.canadaAccess === null || [row.canada,row.access].every(n =>
    n === null || row.canadaAccess <= n);
}

export function audienceSummary(m, selected = '') {
  const dates = datesFor(m);
  if (!dates || selected && !dates.has(selected)) return null;
  if (m.days === 1) {
    const r = m.audience;
    if (!r || dates.size !== 1 || !count(r.measured) || !r.measured ||
        r.measured > dates.values().next().value || !validSegments(r, r.measured)) return null;
    const unique = r.unique;
    // Each sketch can collide independently. Compare a group's estimate only
    // with its own views. A saturated sketch still has a pageview count.
    if (unique?.clear != null && (!count(unique.clear) || unique.clear > r.clear ||
        Boolean(unique.clear) !== Boolean(r.clear))) return null;
    for (const key of groups.keys()) {
      const n = unique?.[key];
      if (n == null ? r[key] !== null && r[key] <= 6553 :
          !count(n) || n < 5 || n > r[key]) return null;
    }
    return {measured:r.measured,clear:r.clear,ips:unique?.clear ?? null,
      rows:[...groups].map(([key,name])=>({name,views:r[key],ips:unique?.[key] ?? null,minimum:false}))};
  }
  if (!Array.isArray(m.audienceDays)) return null;
  // Keep each threshold independent. Hidden counts never become zero or
  // contribute to percentages. Daily distinct estimates cannot be added.
  const seen = new Set(), rows = [...groups].map(([key,name])=>({key,name,views:null,minimum:false}));
  let measured = 0, clear = 0;
  for (const r of m.audienceDays) {
    if (!dates.has(r?.day) || seen.has(r.day) || !count(r.measured) || !r.measured ||
        r.measured > dates.get(r.day) || !validSegments(r,r.measured)) return null;
    seen.add(r.day);
    if (selected && selected !== r.day) continue;
    measured += r.measured;
    clear += r.clear;
    for (const row of rows) {
      if (r[row.key] === null) row.minimum = true;
      else row.views = (row.views || 0) + r[row.key];
    }
  }
  return count(measured) && measured ? {measured,clear,rows} : null;
}

function el(tag, text, cls) {
  const e = document.createElement(tag);
  if (cls) e.className = cls;
  if (text !== undefined) e.textContent = text;
  return e;
}

function line(name,n,total,detail='',minimum=false) {
  const item = el('li');
  const value = n === null ? 'Withheld' : (minimum ? 'At least ' : '') + format(n) +
    (minimum ? '' : ' · ' + share(n,total));
  item.append(el('span',name),el('strong',value));
  if (n !== null) {
    const bar = el('span',undefined,'audience-share-bar'), fill = el('span');
    bar.setAttribute('aria-hidden','true');
    fill.style.width = 100*n/total + '%';
    bar.append(fill);
    item.append(bar);
    if (detail) item.append(el('small',detail));
  }
  return item;
}

function botPanel(report) {
  const block = el('div',undefined,'audience-bots');
  block.append(el('h5','Which bots opened tools?'));
  if (!report?.views) {
    block.append(el('p',!report ? 'Bot names are unavailable.' : report.flagged === 0 ?
      'No automation signals in the measured views.' : 'No bot labels recorded for this selection. Older views have no names.'));
    return block;
  }
  const {views,flagged,rows,verified} = report;
  block.append(el('p',format(views) + (flagged === null ? '' : ' of ' + format(flagged)) +
    ' flagged tool views classified. Shares use classified views.'));
  const list = el('ul'), more = el('ul');
  rows.forEach(({family,views:n,verified:v},i) => {
    (i < 5 ? list : more).append(line(family,n,views,v ? format(v) + ' with verified bot status' : ''));
  });
  block.append(list);
  if (rows.length > 5) {
    const expand = el('details');
    expand.append(el('summary','Show ' + (rows.length-5) + ' more'),more);
    block.append(expand);
  }
  block.append(el('p',verified ? 'Cloudflare verified bot status on ' + format(verified) +
    ' views. Software can imitate a name.' : 'Names are self-reported. No independent bot verification was recorded.'));
  const note = el('details');
  note.append(el('summary','What do AI requests mean?'),
    el('p','ChatGPT-User can fetch a page at someone’s request. OAI-SearchBot supports search. GPTBot collects content for possible training. These labels cannot tell us who read a page.'));
  block.append(note);
  return block;
}

function reachPanel(report,today) {
  const block = el('div',undefined,'audience-reach');
  block.append(el('h5','Tool views without automation signals'));
  if (!report) {
    block.append(el('p','No usable audience breakdown for this selection. Earlier views cannot be classified.'));
    return block;
  }
  const {measured,clear,ips,rows} = report;
  block.append(el('p',format(clear) + ' of ' + format(measured) + ' measured tool views · ' + share(clear,measured)),
    el('strong',today ? (ips === null ? 'IP estimate unavailable' : '≈' + format(ips) + ' distinct IPs') :
      'Choose Today for distinct IP estimates.'));
  if (!clear) return block;
  const list = el('ul');
  for (const row of rows) {
    list.append(line(row.name,row.views,clear,row.ips ? '≈' + format(row.ips) + ' distinct IPs' : '',row.minimum));
  }
  block.append(el('p','Groups overlap. Each share uses views without a signal.'),list,
    el('p',today ? 'Country and network groups need five estimated IPs. Each estimate can vary slightly.' :
      'Groups need five estimated IPs per UTC day. A minimum includes only days meeting that threshold.'));
  const note = el('details');
  note.append(el('summary','What does this say about visitors?'),
    el('p','Canada describes the connection. Selected broadband and mobile providers can also serve businesses. VPNs and shared IPs can change the estimates. Bots can hide their identity. None of these signals proves where a person lives or counts individual people.'));
  block.append(note);
  return block;
}

export function renderAudience(root,m) {
  if (m.screening) return;
  const box = el('section',undefined,'audience-report');
  box.append(el('h4','Bot names and tool audience'));
  if (m.hours) {
    box.append(el('p','Choose Today for bot names, Canadian traffic and broadband or mobile estimates.'));
  } else {
    const grid = el('div',undefined,'audience-grid');
    grid.setAttribute('aria-live','polite');
    const dates = datesFor(m);
    if (dates?.size > 1) {
      const label = el('label','Bot names and audience · UTC '), input = el('select');
      input.add(new Option('All selected days',''));
      for (const day of [...dates.keys()].sort().reverse()) input.add(new Option(day,day));
      input.addEventListener('change',()=>draw(input.value));
      label.append(input);
      box.append(label);
    }
    function draw(day) {
      grid.replaceChildren(botPanel(botSummary(m,day)),reachPanel(audienceSummary(m,day),m.days === 1));
    }
    draw('');
    box.append(grid);
  }
  root.append(box);
}
