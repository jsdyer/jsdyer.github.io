import {renderSeries} from './infrastructure.mjs';

export const target = 10000;
const n = new Intl.NumberFormat('en-CA').format;
const utc = date => new Date(date).toISOString().slice(0,16).replace('T',' ');
const count = v => Number.isSafeInteger(v) && v >= 0;
const minute = v => count(v) && v > 0 && v < 8640000000000000 && v % 60000 === 0;
function el(tag, text, cls) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (cls) node.className = cls;
  return node;
}

export function pressureModel(data) {
  if (!minute(data?.start) || data.end - data.start !== 3600000 || !minute(data.end) ||
      !Array.isArray(data.minutes) || data.minutes.length !== 60 ||
      !Array.isArray(data.locations) || data.locations.length > 5) return null;
  let account = 0, visitor = 0, singapore = 0, peak = 0;
  for (const [i,m] of data.minutes.entries()) {
    if (!m || ![m.account,m.visitor,m.singapore].every(count) ||
        m.account < m.visitor || m.visitor < m.singapore) return null;
    account += m.account;
    visitor += m.visitor;
    singapore += m.singapore;
    if (m.visitor >= data.minutes[peak].visitor) peak = i;
  }
  if (!account || !count(account*24)) return null;
  let shown = 0;
  const seen = new Set();
  for (const item of data.locations) {
    if (!item || typeof item.code !== 'string' || !/^[A-Z]{3}$/.test(item.code) ||
        !count(item.calls) || !item.calls || seen.has(item.code)) return null;
    if (item.code === 'SIN' && item.calls !== singapore) return null;
    shown += item.calls;
    seen.add(item.code);
  }
  if (shown > visitor || (seen.size < 5 && shown !== visitor)) return null;
  return {account, visitor, singapore, peak, pace:account*24};
}

export function workerPressure(data) {
  const summary = pressureModel(data);
  if (!summary) return el('p','No complete Worker activity report for the last hour. Refresh to try again.');
  const {account, visitor, singapore, peak, pace} = summary;
  const box = el('div', undefined, 'worker-hour');
  const block = el('div', undefined, 'infra-efficiency');
  block.append(el('h4','Workers · 60 complete minutes'));
  const list = el('dl');
  for (const [label,value,detail] of [
    ['Across the account', n(account), n(visitor) + ' on the visitor API'],
    ['Visitor API in Singapore', n(singapore), visitor ? (100*singapore/visitor).toFixed(1)+'% of visitor API calls' : 'No visitor API activity'],
    ['If this hour repeated', n(pace)+' per day', (pace < target ? 'Below' : 'At or above') + ' our ' + n(target) + ' daily target']
  ]) {
    const item = el('div'), number = el('dd',value);
    item.append(el('dt',label),number,el('small',detail));
    list.append(item);
  }
  block.append(list,el('small',utc(data.start)+' to '+utc(data.end)+' UTC · Estimated invocations. The latest two minutes are set aside for reporting delays.'));
  if (visitor) {
    const p = data.minutes[peak];
    block.append(el('p','At '+utc(data.start + peak*60000).slice(11)+' UTC the visitor API reached '+n(p.visitor)+
      ' calls in a minute. Singapore handled '+n(p.singapore)+' of them.'));
    block.append(el('small','Busiest data centres · '+data.locations.map(row=>row.code+' '+n(row.calls)).join('  ·  ')));
  }
  const points = data.minutes.map((m,i) => {
    const time = utc(data.start+i*60000);
    return {tick:time.slice(11),label:time+' UTC',values:[m.visitor,m.singapore,m.account]};
  });
  box.append(block,renderSeries({
    title:'Calls by minute', points, metrics:['Visitor API','Singapore · visitor API','All Workers'],
    note:'SIN is the Cloudflare data centre in Singapore. A request can be processed there from another country. Estimates can change as more records arrive.',
    peakLabel:'Peak minute'
  }));
  return box;
}

const measures = ['calls','singapore','sgSource','siteOrigin','repeats','pageviews'];
export function routeModel(data,range) {
  if (data?.version !== 1 || !['1h','24h'].includes(range) || !minute(data.start) || !minute(data.end) ||
      data.end - data.start !== (range === '1h'?1:24)*3600000 ||
      !Array.isArray(data.rows) || data.rows.length > 512) return null;
  if (!data.rows.length) return data.first === null ? {rows:[]} : null;
  if (!minute(data.first) || data.first < data.start || data.first >= data.end) return null;
  const seen = new Set();
  let calls = 0, options = 0, errors = 0;
  for (const row of data.rows) {
    if (!row || typeof row.route !== 'string' || !/^\/[A-Za-z0-9._\/-]{1,128}$/.test(row.route) ||
        !['GET','POST','OPTIONS','OTHER'].includes(row.method) || !count(row.status) ||
        row.status < 100 || row.status > 599 || !row.calls ||
        measures.some(key=>!count(row[key]) || row[key] > row.calls)) return null;
    const key = [row.route,row.method,row.status].join(' ');
    if (seen.has(key)) return null;
    seen.add(key);
    calls += row.calls;
    if (row.method === 'OPTIONS') options += row.calls;
    if (row.status >= 400) errors += row.calls;
  }
  if (!count(calls)) return null;
  const legacy = olderCalls(data.legacy);
  // A truncated top-routes list may omit some of the sampled calls.
  const comparison = claimCounts(data.claims, data.rows.length === 512 ? Number.MAX_SAFE_INTEGER : calls);
  return {rows:[...data.rows].sort((a,b)=>b.calls-a.calls), calls, options, errors,
    ...(legacy.length?{legacy}:{}), ...comparison};
}

// Only canonical products enter the report. Never display a raw User-Agent.
const botNames = new Set([
  'Googlebot','Googlebot-Image','Googlebot-Video','GoogleOther','GoogleOther-Image','GoogleOther-Video',
  'Google-InspectionTool','Google-CloudVertexBot','AdsBot-Google','AdsBot-Google-Mobile',
  'Mediapartners-Google','Storebot-Google','Google-Safety','Bingbot','Applebot','Amazonbot',
  'Amzn-SearchBot','Amzn-User','CCBot','DuckDuckBot','DuckAssistBot','GPTBot','OAI-SearchBot','OAI-AdsBot',
  'ChatGPT-User','ClaudeBot','Claude-SearchBot','Claude-User','PerplexityBot','Perplexity-User'
]);
const hostNames = {api:'api.coolcode.ca',original:'Original workers.dev',other:'Other hosts'};

function claimCounts(rows, limit) {
  if (!Array.isArray(rows) || !rows.length || rows.length > Math.min(512,limit)) return null;
  const result = {calls:0, missing:0, settingsHead:0, network:{match:0,outside:0,unavailable:0},
    host:{api:0,original:0,other:0}, method:{HEAD:0,GET:0,OTHER:0}, target:{settings:0,robots:0,other:0}};
  const groups = new Map();
  const seen = new Set();
  for (const row of rows) {
    if (!row || !count(row.calls) || !row.calls || !count(row.status) ||
        row.status < 100 || row.status > 599 || row.calls > limit - result.calls) return null;
    // The first version sampled Claude-User alone and omitted the bot field.
    const bot = Object.hasOwn(row,'bot') ? row.bot : 'Claude-User';
    if (!botNames.has(bot)) return null;
    for (const key of ['network','host','method','target']) {
      if (typeof row[key] !== 'string' || !Object.hasOwn(result[key],row[key])) return null;
      result[key][row[key]] += row.calls;
    }
    const group = [bot,row.host,row.method,row.target,row.status,row.network].join(' ');
    if (seen.has(group)) return null;
    seen.add(group);
    const key = bot+' '+row.host;
    if (!groups.has(key)) groups.set(key,{bot,host:row.host,outside:0,match:0,unavailable:0});
    groups.get(key)[row.network] += row.calls;
    result.calls += row.calls;
    if (row.status === 404) result.missing += row.calls;
    if (row.target === 'settings' && row.method === 'HEAD') result.settingsHead += row.calls;
  }
  const claimGroups = [...groups.values()].sort((a,b)=>b.outside-a.outside ||
    b.match-a.match || b.unavailable-a.unavailable || a.bot.localeCompare(b.bot) || a.host.localeCompare(b.host));
  return {claims:result, claimGroups, claimsAtLimit:rows.length===512};
}

function claimPanel(sample, groups, atLimit) {
  const panel = el('section',undefined,'infra-efficiency');
  panel.setAttribute('aria-label','Bot network checks');
  panel.append(el('h4','Bot network checks · '+n(sample.calls)+' sampled '+(sample.calls===1?'call':'calls')),
    el('small','Did the Visitor API request come from a network listed for the claimed bot?'));
  if (atLimit) panel.append(el('strong','These totals cover the busiest 512 groups. Smaller groups may be missing.'));
  const list = el('dl');
  for (const [label,value,detail] of [
    ['Outside the list',sample.network.outside,'No matching range'],
    ['On the list',sample.network.match,'Published range matched'],
    ['Check unavailable',sample.network.unavailable,'Address or list unavailable']
  ]) {
    const item = el('div');
    item.append(el('dt',label),el('dd',n(value)),el('small',detail));
    list.append(item);
  }
  const table = el('table');
  table.append(el('caption','Most calls outside the list first'));
  const header = table.createTHead().insertRow();
  for (const label of ['Bot and host','Off list','On list','No check']) {
    const th = el('th',label);
    th.scope = 'col';
    header.append(th);
  }
  // Keep the last heading legible when the route table uses a fixed phone layout.
  header.lastElementChild.style.width = '23%';
  const top = table.createTBody(), more = table.createTBody();
  more.hidden = true;
  for (const [i,row] of groups.entries()) {
    const tr = (i < 8 ? top : more).insertRow();
    const label = el('th',row.bot);
    label.scope = 'row';
    label.append(el('small',hostNames[row.host]));
    tr.append(label);
    const outside = tr.insertCell();
    outside.append(row.outside ? el('strong',n(row.outside)) : '0');
    tr.insertCell().textContent = n(row.match);
    tr.insertCell().textContent = n(row.unavailable);
  }
  panel.append(list,table);
  showMore(panel,more,'Show all '+n(groups.length)+' pairs');
  panel.append(
    el('small','api.coolcode.ca '+n(sample.host.api)+' · Original workers.dev '+n(sample.host.original)+
      ' · Other hosts '+n(sample.host.other)),
    el('small','Calls to .env paths '+n(sample.target.settings)+' ('+n(sample.settingsHead)+' HEAD) · robots.txt '+
      n(sample.target.robots)+' · Other paths '+n(sample.target.other)+' · HTTP 404 '+n(sample.missing)),
    el('p','Anyone can use a bot name. These checks cannot prove identity or impersonation. Early samples covered Claude-User only. No calls are blocked by this check.'));
  return panel;
}

function showMore(parent,extra,label) {
  if (!extra.rows.length) return;
  const more = el('button',label);
  more.type = 'button';
  more.setAttribute('aria-expanded','false');
  more.addEventListener('click',()=>{
    extra.hidden = !extra.hidden;
    more.setAttribute('aria-expanded',String(!extra.hidden));
    more.textContent = extra.hidden ? label : 'Show the top eight';
  });
  parent.append(more);
}

const formats = new Map([['plain','plain text'],['json','JSON'],['other','other format'],
  ['content-type','content type'],['other-header','additional headers'],['none','no header list']]);
const kinds = new Map([['pageview','Pageview'],['tool-activity','Tool activity'],['tool-action','First action'],
  ['engaged','Engagement'],['impression','Impression'],['click','Click'],['suggestion','Suggestion'],
  ['old-web','Old Web'],['missing','Old missing page report'],['browser-error','Browser error'],
  ['other','Other report'],['preflight','OPTIONS']]);
function olderCalls(rows) {
  if (!Array.isArray(rows) || rows.length>64) return [];
  const out=[];
  for (const row of rows) {
    if (!row || !kinds.has(row.kind) || !formats.has(row.format) || !count(row.calls) || !row.calls ||
        !count(row.singapore) || row.singapore>row.calls || !count(row.sgSource) || row.sgSource>row.calls) return [];
    out.push({label:kinds.get(row.kind)+' · '+formats.get(row.format),
      calls:row.calls,singapore:row.singapore,sgSource:row.sgSource});
  }
  return out;
}

function selector(title,options) {
  const label = el('label',title);
  const select = el('select');
  for (const [id,name] of options) select.add(new Option(name,id));
  label.append(select);
  return {label,select};
}

export function routePanel(session,privateRequest) {
  const box = el('div',undefined,'worker-routes');
  const period = selector('Window',[['1h','Last hour'],['24h','Last 24 hours']]);
  const metric = selector('Compare',[['singapore','Singapore data centre'],['sgSource','Singapore source country'],
    ['siteOrigin','CoolCode Origin header'],['repeats','Duplicate IDs'],['pageviews','Pageview reports']]);
  const controls = el('div',undefined,'stats-toolbar');
  controls.append(period.label,metric.label);
  const message = el('p'), body = el('div');
  message.setAttribute('role','status');
  box.append(el('h3','What called the visitor API?'),controls,message,body);
  let report, serial = 0;
  function draw() {
    body.replaceChildren();
    if (!report?.rows.length) return;
    const key = metric.select.value;
    const table = el('table');
    table.append(el('caption',metric.select.selectedOptions[0].text+' · largest routes first'));
    const header = table.createTHead().insertRow();
    for (const title of ['Request · status','Calls','Matching']) {
      const th = el('th',title);
      th.scope = 'col';
      header.append(th);
    }
    const tb = table.createTBody();
    const extra = table.createTBody();
    extra.hidden = true;
    for (const [i,row] of report.rows.entries()) {
      const tr = (i < 8 ? tb : extra).insertRow();
      const th = el('th',row.route);
      th.scope = 'row';
      th.append(el('small',row.method+' · HTTP '+row.status));
      tr.append(th);
      tr.insertCell().textContent = n(row.calls);
      tr.insertCell().textContent = n(row[key]);
    }
    const help = {
      singapore:'Cloudflare processed these requests in Singapore. Switch to source country to see how often the network appeared to be in Singapore.',
      sgSource:'Cloudflare placed the connecting network in Singapore. A proxy or VPN can affect this estimate.',
      siteOrigin:'The request carried the CoolCode Origin header. Other clients can supply this header too.',
      repeats:'A repeated delivery ID can mean a retry after a lost response. Repeats alone cannot identify a crawler.',
      pageviews:'A pageview report can be excluded from the public counter. Other calls can be checks, searches or actions.'
    };
    body.append(el('p',help[key]),table);
    showMore(body,extra,'Show all ' + n(report.rows.length) + ' groups');
    body.append(el('small','OPTIONS can be a browser permission check. A single report can trigger multiple calls.' +
      (report.rows.length === 512 ? ' Limited to the busiest 512 groups.' : '')));
    if (report.claims) body.append(claimPanel(report.claims,report.claimGroups,report.claimsAtLimit));
    if (report.legacy?.length) {
      const info=el('details');
      info.append(el('summary','What reached the older /event address?'),
        el('p','These samples started later. Each row counts HTTP 204 responses. An OPTIONS request can arrive without a report. The old address has no browser delivery ID to prove a replay.'));
      const rows=el('table');
      const head=rows.createTHead().insertRow();
      for (const title of ['Report or check','Calls','SIN','SG']) {
        const th=el('th',title);
        th.scope='col';head.append(th);
      }
      const group=rows.createTBody();
      for (const item of report.legacy) {
        const tr=group.insertRow(),th=el('th',item.label);
        th.scope='row';tr.append(th);
        for (const value of [item.calls,item.singapore,item.sgSource]) tr.insertCell().textContent=n(value);
      }
      info.append(rows,el('small','SIN is the processing location. SG is the network country. A call can appear in both columns.'));
      body.append(info);
    }
  }
  async function load() {
    const ticket = ++serial;
    const range = period.select.value;
    report = null;
    draw();
    message.textContent = 'Reading route counts from the VPS…';
    try {
      const data = await privateRequest('/admin/vps?routes='+range,session);
      if (ticket !== serial || session.signal.aborted) return;
      report = routeModel(data,range);
      if (!report) throw Error();
      if (!report.rows.length) {
        message.textContent = 'No route samples for this window. Traffic may still have reached the Worker.';
        return;
      }
      message.textContent = n(report.calls)+' sampled calls · '+n(report.options)+' OPTIONS · '+n(report.errors)+
        ' HTTP errors. First sample '+utc(data.first)+' UTC. Includes the current minute. Privacy settings, load or delivery failures can leave gaps.';
      draw();
    } catch (error) {
      if (ticket !== serial || session.signal.aborted) return;
      if (error.status === 401) return session.lock();
      message.textContent = 'Could not read VPS route samples. Refresh Cloudflare usage to try again.';
    }
  }
  period.select.addEventListener('change',load);
  metric.select.addEventListener('change',draw);
  load();
  return box;
}
