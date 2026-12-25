// Owner-only aggregate diagnostics. Compare the selected slice with the
// corresponding graph bin. Never assign gaps to networks or devices.
import {missingKinds,serviceKinds} from './request-kinds.mjs';
import {isAutomationFamily} from './audience.mjs';
import {filterLabel,modeOf} from './traffic-filter.mjs';

const n = value => value.toLocaleString('en-CA');
const pct = (x,total) => (x/total).toLocaleString('en-CA',{style:'percent',maximumFractionDigits:1});
const valid = x => Number.isSafeInteger(x) && x >= 0;
const validASN = x => valid(x) && x < 4294967295;
const text = value => typeof value==='string' && value.length>0 && value.length<=80;
const sum = rows => rows.reduce((a,r)=>a+r.views,0);
const stamp = minute => new Date(minute*60000).toISOString().slice(0,16).replace('T',' ');
const asnName = asn => asn===-1 ? 'Other networks combined' : asn===0 ? 'No ASN available' : 'AS'+asn;
const networks = new Map([['access','Broadband or mobile'],['cloud','Cloud or hosting'],
  ['unknown','Network unavailable'],['other','Unclassified network'],['remaining','Outside the leading 100']]);
const browsers = new Set(['Headless','Chrome','Safari','Firefox','Edge','Samsung Internet','Opera','Other','Unknown']);
const browserKinds = new Set(missingKinds.values());
const reason = value => value==='clear' || text(value) && isAutomationFamily(value.replace(/^Verified bot · /,''));
const navigation = new Map([['navigate','Navigation'],['history','Back or forward'],['reload','Reload'],['unknown','Unknown navigation']]);
const sort = (a,b)=>b.views-a.views || a.label.localeCompare(b.label,'en-CA');
const units = (x,word) => n(x)+' '+word+(x===1?'':'s');
function el(tag,content,cls) {
  const node=document.createElement(tag);
  if (cls) node.className=cls;
  if (content!==undefined) node.textContent=content;
  return node;
}
function grouped(rows, key, name = value=>String(value)) {
  const groups=new Map();
  for(const r of rows) {
    const code=key(r);
    if (!groups.has(code)) groups.set(code,{code,label:name(code,r),views:0});
    groups.get(code).views+=r.views;
  }
  return Array.from(groups.values()).sort(sort);
}

export function asnReport(m) {
  if (!Array.isArray(m.asns) || !valid(m.totalViews) || !Number.isFinite(Date.parse(m.asnsBegan))) return null;
  const seen=new Set(), rows=[];
  for(const r of m.asns) {
    if (!r || (!validASN(r.asn) && r.asn!==-1) || seen.has(r.asn) || !valid(r.views) || !r.views ||
        !networks.has(r.network) || (r.network==='remaining') !== (r.asn===-1)) return null;
    seen.add(r.asn);
    rows.push({asn:r.asn,label:asnName(r.asn),note:networks.get(r.network),views:r.views});
  }
  const measured=sum(rows);
  if (measured>m.totalViews) return null;
  return {rows:rows.sort((a,b)=>Number(a.asn<=0)-Number(b.asn<=0)||sort(a,b)),measured};
}

function bars(rows, total) {
  const list=el('ol',undefined,'detail-bars');
  const max=rows.reduce((high,r)=>Math.max(high,r.views),1);
  for (const r of rows) {
    const item=el('li'), name=el('span',r.label);
    if (r.note) name.append(el('small',r.note));
    const bar=el('i');
    bar.style.setProperty('--share',100*r.views/max+'%');
    bar.setAttribute('aria-hidden','true');
    item.append(name,bar,el('strong',n(r.views)+(total?' · '+pct(r.views,total):'')));
    list.append(item);
  }
  return list;
}

// Download the same public Canadian registry file for every comparison.
// No selected network, browser, date, count or other report field is sent.
let registry;
async function addNames(list,rows) {
  try {
    registry ??= fetch('/asn-canada/data/networks.json',{credentials:'omit',redirect:'error',referrerPolicy:'no-referrer',
      signal:AbortSignal.timeout(8000)}).then(async r=>{
        if (!r.ok) throw Error();
        const data=await r.json();
        return new Map(data.filter(a=>Array.isArray(a) && validASN(Number(a[0])) && text(a[1])).map(a=>[Number(a[0]),a[1]]));
      });
    const names=await registry;
    if (!list.isConnected) return;
    rows.forEach((r,i)=>{
      if (r.asn>0 && names.has(r.asn)) {
        const link=el('a',r.label+' · '+names.get(r.asn));
        link.href='/asn-canada/?network='+r.asn;
        link.target='_blank';
        link.rel='noopener noreferrer';
        list.children[i].firstChild.firstChild.replaceWith(link);
      }
    });
  } catch {registry=null;} // The private numbers remain useful on their own.
}
export function renderNetworks(target,m) {
  if (!('asns' in m)) return;
  const box=el('details',undefined,'traffic-detail asn-report');
  const data=asnReport(m);
  const head=el('summary','Which networks supplied the views?');
  box.append(head);
  target.append(box);
  if (!data) {
    head.append(el('small','ASN figures unavailable for this period.'));
    return;
  }
  const {rows,measured}=data;
  const leader=rows.find(r=>r.asn>0);
  head.append(el('small',filterLabel(modeOf(m))+' · '+n(measured)+' of '+units(m.totalViews,'view')+' covered'+
    (leader?' · '+leader.label+' leads with '+pct(leader.views,measured):'')));
  const began=modeOf(m)==='reloads'?'':'Coverage began '+stamp(Date.parse(m.asnsBegan)/60000)+' UTC. ';
  box.append(el('p','An ASN is a number for a network, such as an internet provider or a hosting company. Many people can share it. A hosting network alone can’t prove a visit was automated.'),
    el('small',began+'Shares use covered views. The bars compare network totals. Links open matching registrations in ASN Canada.'));
  if (!measured) return;
  const list=bars(rows,measured);
  box.append(list);
  box.addEventListener('toggle',()=>{if (box.open) void addNames(list,rows);},{once:true});
}

// These two independent feeds can include reports even when the selected
// traffic filter leaves no views. Dates are inclusive, minute windows half-open.
export function requestReport(m,first,width) {
  const hourly=Boolean(m.hours);
  const rows=hourly?m.diagnostics?.anomalies:m.requestDays;
  const start=Date.parse(m.from)/60000;
  const end=Date.parse(m.through)/60000+(hourly?0:1440);
  if (!Array.isArray(rows) || !valid(start) || !valid(end) || start>=end) return null;
  const seen=new Set();
  for (const r of rows) {
    if (!valid(r?.views) || !r.views || !(browserKinds.has(r.kind) || serviceKinds.has(r.kind))) return null;
    if (!hourly && (typeof r.day!=='string' || !/^\d{4}-\d{2}-\d{2}$/.test(r.day))) return null;
    const at=hourly?r.minute:Date.parse(r.day)/60000;
    if (!valid(at) || at<start || at>=end || (!hourly && new Date(at*60000).toISOString().slice(0,10)!==r.day)) return null;
    const key=at+'|'+r.kind;
    if (seen.has(key)) return null;
    seen.add(key);
  }
  const selected=first===undefined?rows:rows.filter(r=>r.minute>=first && r.minute<first+width);
  const kinds=grouped(selected,r=>r.kind);
  if (!valid(sum(kinds))) return null;
  const missing=kinds.filter(r=>browserKinds.has(r.code));
  const errors=kinds.filter(r=>serviceKinds.has(r.code));
  const days=[];
  if (!hourly) {
    const byDay=new Map();
    for (const r of rows) {
      if (!byDay.has(r.day)) byDay.set(r.day,{label:r.day,views:0,missing:0,errors:0});
      const day=byDay.get(r.day);
      day.views+=r.views;
      day[browserKinds.has(r.kind)?'missing':'errors']+=r.views;
    }
    days.push(...byDay.values());
    days.sort((a,b)=>b.label.localeCompare(a.label));
  }
  return {kinds,missing,errors,days};
}

function requestGroups(target,{missing,errors,days}) {
  const note=el('p','Browser 404 reporting ended on December 25, 2026. See ');
  const http=el('a','HTTP requests');
  http.href='#edge-requests';
  note.append(http,' for current 404s, including missing files and crawlers. The two sources overlap on December 25. Keep their counts separate.');
  target.append(note);
  const groups=el('div',undefined,'request-groups');
  for (const [name,rows,note] of [
    ['Archived browser 404 reports',missing,'Only missing pages that ran the old reporting script appear here.'],
    ['Visitor API errors',errors,'Requests the counting service rejected or could not serve, including rate limits.']
  ]) {
    if (rows===missing && !rows.length) continue;
    const part=el('div');
    part.append(el('h4',name+' · '+n(sum(rows))),el('small',note));
    if (rows.length) part.append(bars(rows));
    groups.append(part);
  }
  target.append(groups,el('small','These categories omit the requested paths. The pageview filter leaves these counts unchanged.'));
  if (days.length>1) {
    const list=el('details');
    list.append(el('summary','Days with reports · UTC'),bars(days.map(day=>({
      ...day,note:(day.missing?n(day.missing)+' archived browser 404 · ':'')+n(day.errors)+' API'
    }))));
    target.append(list);
  }
}

export function renderRequests(target,m) {
  const box=el('details',undefined,'traffic-detail request-report');
  const head=el('summary','API errors and archived browser 404s');
  box.append(head);
  target.append(box);
  const data=requestReport(m);
  const began=Date.parse(m.hours?m.diagnostics?.began:m.requestsBegan)/60000;
  if (!data || (!data.kinds.length && !valid(began))) {
    head.append(el('small','No request data available for this period.'));
    return;
  }
  const history=data.missing.length?' · '+units(sum(data.missing),'archived browser 404 report'):'';
  head.append(el('small',units(sum(data.errors),'API error')+history+' · All traffic'));
  if (!m.hours && valid(began) && began>Date.parse(m.from)/60000)
    box.append(el('small','Partial period · Available history starts '+stamp(began)+' UTC.'));
  requestGroups(box,data);
}

function matches(r,mode) {
  if(mode==='all')return true;
  if(r.reason!=='clear')return mode==='automation';
  if(mode==='reloads')return r.nav==='reload';
  return mode==='clear' || mode==='opens' && (r.nav==='navigate' || r.nav==='history');
}

// The diagnostic store starts later than the original counters, so fewer
// matching rows are normal. More is a mismatch and must never be graphed.
export function detailSlice(m,first,width,expected) {
  const d=m.diagnostics;
  const start=Date.parse(m.from)/60000, end=Date.parse(m.through)/60000;
  const began=Date.parse(d?.began)/60000;
  if (![start,end,first,width].every(valid) || !width || first<start || first+width>end || end-start>2880 ||
      !Array.isArray(d?.rows) || typeof d.truncated!=='boolean' ||
      (d.rows.length && !Number.isFinite(began)) || !(expected===null || valid(expected))) return null;
  const inRange=r=>r.minute>=first && r.minute<first+width;
  const good=r=>valid(r?.minute) && r.minute>=start && r.minute<end && valid(r.views) && r.views>0;
  const mode=modeOf(m);
  const included=[], excluded=[];
  for(const r of d.rows) {
    if (!good(r) || r.minute<Math.floor(began) || !text(r.tool) || !/^[a-z0-9][a-z0-9_-]{0,79}$/.test(r.tool) ||
        !validASN(r.asn) || !networks.has(r.network) || r.network==='remaining' ||
        !browsers.has(r.browser) || !reason(r.reason) || !navigation.has(r.nav)) return null;
    if (inRange(r)) (matches(r,mode)?included:excluded).push(r);
  }
  const covered=sum(included);
  if (covered>(expected??0) || sum(d.rows)>(m.screening?.recorded??m.totalViews)) return null;
  const requests=requestReport(m,first,width);
  return {included,excluded,covered,anomalies:requests?.kinds??null,requests,expected,first,width,truncated:d.truncated};
}

// Reach estimates refer to one complete minute across tools. Never sum them
// over minutes or join them to a browser, network or other request detail.
export function busyMinutes(m,bursts=m.diagnostics?.bursts) {
  const first=Date.parse(m.from)/60000, end=Date.parse(m.through)/60000;
  const seen=new Set();
  if (!Array.isArray(bursts) || !Array.isArray(m.tools)) return [];
  for (const r of bursts) {
    if (!valid(r?.minute) || seen.has(r.minute) || r.minute<first || r.minute>=end ||
        !valid(r.views) || !valid(r.tools) || !r.tools || r.tools>r.views ||
        (r.estimate!==null && (!valid(r.estimate) || !r.estimate || r.estimate>r.views))) return [];
    seen.add(r.minute);
  }
  if (sum(m.tools.filter(t=>t.tool!=='site'))<sum(bursts)) return [];
  return bursts.slice().sort((a,b)=>b.views-a.views || b.tools-a.tools || b.minute-a.minute);
}

function describeMinute(r) {
  return stamp(r.minute)+' UTC · '+units(r.views,'tool view')+' across '+units(r.tools,'tool')+
    (r.estimate===null?' · No IP estimate':' · ≈'+units(r.estimate,'IP'));
}
function select(parent,name,entries) {
  const label=el('label',name), input=el('select');
  input.setAttribute('aria-label',name);
  for (const [value,caption] of entries) input.add(new Option(caption,value));
  label.append(input);
  parent.append(label);
  return input;
}

function inspectRows(target,rows,names) {
  const filters=el('div',undefined,'detail-selects');
  const result=el('div');
  const title=id=>id==='site'?'Site pages':names.get(id)||id;
  const ranked=grouped(rows,r=>r.asn,asnName);
  const tools=grouped(rows,r=>r.tool,title);
  const entries=items=>items.map(r=>[r.code,r.label+' · '+n(r.views)]);
  const network=select(filters,'Network (ASN)',[['','All networks'],...entries(ranked)]);
  const browser=select(filters,'Browser family',[['','All browsers'],...entries(grouped(rows,r=>r.browser))]);
  const tool=select(filters,'Tool or site',[['','All tools and pages'],...entries(tools)]);
  const group=select(filters,'Compare by',[['combination','ASN and browser'],['tool','Tool'],['browser','Browser family'],
    ['nav','Navigation'],['reason','Automation signal'],['minute','Minute (UTC)']]);
  const omit=el('input'), label=el('label','Exclude selected network');
  omit.type='checkbox';
  omit.disabled=true;
  label.prepend(omit);
  filters.append(label);
  function draw() {
    omit.disabled=!network.value;
    if (!network.value) omit.checked=false;
    const selected=rows.filter(r=>(!tool.value || tool.value===r.tool) && (!browser.value || browser.value===r.browser) &&
      (!network.value || (String(r.asn)===network.value)!==omit.checked));
    const key=group.value;
    const summary=grouped(selected,r=>key==='combination'?asnName(r.asn)+' · '+r.browser:r[key],
      (code,r)=>key==='combination'?code+' · '+networks.get(r.network):key==='tool'?title(code):
        key==='nav'?navigation.get(code):key==='reason' && code==='clear'?'No automation signal':
        key==='minute'?stamp(code):code);
    const count=sum(selected);
    const lead=grouped(selected.filter(r=>r.tool!=='site'),r=>r.tool,title)[0];
    result.replaceChildren(el('p',n(count)+' of '+units(sum(rows),'view')+' in this comparison'+
      (lead?' · Leading tool · '+lead.label+' ('+n(lead.views)+')':'')));
    if (summary.length) result.append(bars(summary,count));
  }
  filters.addEventListener('change',draw);
  target.append(filters,result);
  draw();
}

export function inspectSpikes(target,m,rows,report,width) {
  if (!m.hours || !('diagnostics' in m)) return;
  const box=el('details',undefined,'traffic-detail spike-detail');
  const head=el('summary','Investigate a spike');
  box.append(head);
  target.append(box);
  const d=m.diagnostics;
  if (!d) {
    head.append(el('small','No diagnostic readings available for this report.'));
    return;
  }
  const start=Date.parse(m.from)/60000;
  const names=new Map(report.rows.map(r=>[r.id,r.title]));
  const minutes=busyMinutes(m);
  const intervals=busyMinutes(m,d.slotReach??[]);
  const sub=el('small');
  head.append(sub);
  const range=select(box,'Inspect traffic',[['slot','Selected chart interval'],['all','Entire reporting period']]);
  const output=el('div');
  box.append(output);
  let index=rows.length-1;
  function draw() {
    const whole=range.value==='all';
    const first=whole?start:start+width*index;
    const span=whole?m.hours*60:width;
    const expected=whole?m.totalViews:rows[index].views;
    const busy=minutes.find(r=>r.minute>=first && r.minute<first+span);
    sub.textContent=busy?'Busiest tool minute · '+describeMinute(busy):stamp(first)+' UTC · Networks, browsers, reloads and unusual requests';
    if (!box.open) return;
    output.replaceChildren(el('p',stamp(first)+' to '+stamp(first+span)+' UTC · '+filterLabel(modeOf(m))));
    const slot=whole?null:intervals.find(r=>r.minute===first);
    if (slot && slot.views<=expected && slot.estimate) {
      output.append(el('strong',units(slot.views,'covered tool view')+' across '+units(slot.tools,'tool')+
        ' from ≈'+units(slot.estimate,'IP')+' in this interval'),
        el('p',slot.views>slot.estimate ? 'About '+n(slot.views-slot.estimate)+
          ' views came after the first load per estimated address, including visits to different tools.' :
          'The estimate shows no repeated addresses among the covered tool views.'));
    }
    if (busy) {
      const list=el('details');
      list.append(el('summary','Busiest tool minutes'));
      for (const r of minutes.filter(r=>r.minute>=first && r.minute<first+span).slice(0,10))
        list.append(el('small',describeMinute(r)));
      output.append(list,el('small','Several tools from one estimated IP in a minute can indicate a script or a shared connection. Each estimate covers its own time window. These counts cannot be linked to any network below.'));
    }
    const data=detailSlice(m,first,span,expected);
    if (!data) {
      output.append(el('p','Traffic details are incomplete or inconsistent. Refresh the report to compare again.'));
      return;
    }
    const {included,excluded,covered,requests}=data;
    output.append(el('p',expected===null?'The graph has no coverage here.':
      n(covered)+' of '+units(expected,'view')+' in the chart have browser and network details.'),
      el('small',(d.began?'Details began '+stamp(Date.parse(d.began)/60000)+' UTC. ':'No browser or network readings yet. ')+
        (d.truncated?'The response reached its size limit. The breakdown is partial. ':'')+
        'Earlier views cannot be reconstructed. Browser labels come from the reported user agent and can be imitated.'));
    if (included.length || excluded.length) {
      const totals=el('div',undefined,'detail-mix');
      const all=[...included,...excluded];
      const clear=all.filter(r=>matches(r,'clear'));
      for (const [name,value] of [['Filtered opens',sum(clear.filter(r=>matches(r,'opens')))],
        ['Unflagged refreshes',sum(clear.filter(r=>matches(r,'reloads')))],
        ['Unflagged, unknown navigation',sum(clear.filter(r=>r.nav==='unknown'))],
        ['Detected automation',sum(all)-sum(clear)]]) {
        const metric=el('div');
        metric.append(el('strong',n(value)),el('span',name));
        totals.append(metric);
      }
      output.append(el('h4','All recorded loads with details'),totals,
        el('small','Each load appears once. A flagged refresh or flagged load with unknown navigation counts under detected automation.'));
      const comparison=el('div');
      const mode=select(output,'Compare loads',[
        ['matched','In this chart · '+n(covered)],['excluded','Outside the filter · '+n(sum(excluded))],['all','All with details · '+n(sum(all))]]);
      mode.value=covered?'matched':'excluded';
      function show() {
        comparison.replaceChildren();
        const selected=mode.value==='matched'?included:mode.value==='excluded'?excluded:all;
        if (selected.length) inspectRows(comparison,selected,names);
        else comparison.append(el('p','No matching loads in this interval.'));
      }
      mode.onchange=show;
      show();
      output.append(comparison,el('small','These controls change only this comparison. Changing the main traffic filter also updates rankings, reach and exports.'));
    }
    if (requests && (requests.kinds.length || first+span>Date.parse(d.began)/60000)) {
      output.append(el('h4','API errors and archived browser 404s · All traffic'));
      requestGroups(output,requests);
    }
  }
  range.onchange=draw;
  box.addEventListener('toggle',draw);
  return i=>{index=i;range.value='slot';draw();};
}
