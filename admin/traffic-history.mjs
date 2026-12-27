// Owner-only snapshots. Adjacent dates overlap. Only add sections within
// one reporting window when each section has a matching saved snapshot.
import {families,sectionTitle} from './traffic-sections.mjs';
const dayMs = 86_400_000;
const windows = {'48h':2, '7d':7};
const validTool = id => typeof id==='string' && /^[a-z0-9]+(?:-[a-z0-9]+)*$/.test(id) &&
  !['site','noticeguide','pwncheck-kanon'].includes(id);
const validDay = s => typeof s==='string' && /^\d{4}-\d\d-\d\d$/.test(s) &&
  Number.isFinite(Date.parse(s)) && new Date(s).toISOString().slice(0,10)===s;
const count = n => Number.isSafeInteger(n) && n>=0;
const estimates = new Set(['estimate','actionIps','keptIps','keptActionIps']);
const required = new Set(['opens','inputs','toolViews']);

function columns(period) {
  const recent = period==='48h';
  return [
    ['opens','Filtered opens','Page loads after removing detected automation, refreshes and unknown navigation types. Back and forward visits can count.'],
    ['inputs','First interactions','First press, touch or keystroke on a visible page within 30 minutes. A swipe or Tab can count. The time of the interaction determines its window.'],
    ['estimate','Estimated unique IPs','Distinct network addresses on covered opens of this tool. Networks can be shared and one visitor can switch networks.'],
    ['actionSignals','First meaningful actions','One qualifying use per page within 30 minutes, such as changing a filter or submitting a search. Counted when the action happens.'],
    ['actionIps','Estimated action IPs','Distinct network addresses with a covered meaningful action. An action can follow an open in an earlier window.'],
    ['kept','Opens outside bursts','Filtered opens remaining after setting aside suspicious bursts. Shared links can cause similar patterns.'],
    ['keptIps','Estimated IPs outside bursts','Distinct addresses estimated again using covered opens outside suspicious bursts.'],
    ['keptActionIps','Estimated action IPs outside bursts','Distinct addresses with a covered action outside suspicious minutes. An action after a burst can count.'],
    ['held','Opens set aside','Filtered opens in suspicious minutes. These still count in filtered opens above.'],
    ['peak',recent?'Peak minute':'Peak day',recent?'Opens in the busiest minute.':'Opens on the busiest UTC date.'],
    ['outsidePeak',recent?'Outside busiest 5 min':'Outside busiest day',recent?
      'Opens outside the busiest five consecutive minutes, regardless of whether they look suspicious.':
      'Opens outside the busiest UTC date, regardless of whether they look suspicious.'],
    ['activeMinutes','Active minutes','UTC minutes with at least one filtered open.'],
    ...(recent?[]:[['minutePeak','Peak minute','Filtered opens in the busiest UTC minute.'],
      ['fiveViews','Busiest 5 min','The highest number of filtered opens in any five consecutive minutes.']]),
    ['measured','Opens with IP coverage','Filtered opens available for estimating distinct network addresses.'],
    ['actionOpens','Opens with action coverage','Filtered opens on pages that could report a meaningful action.'],
    ['actionCovered','Actions with IP coverage','First meaningful actions available for estimating distinct action IPs.'],
    ['toolViews','All tool opens','Filtered opens of all tools in this window, excluding the homepage and information pages.']
  ];
}

// Keep an explicit allowlist for both the screen and the CSV. Missing days
// and unmeasured counts must never be converted to zero.
export function historyRows(packet, query) {
  const {tool,window,days} = query;
  if (!validTool(tool) || !Object.hasOwn(windows,window) || ![30,90,365].includes(days) ||
      packet?.tool!==tool || packet.window!==window || packet.days!==days ||
      (query.through && packet.through!==query.through) || !validDay(packet.from) || !validDay(packet.through) || packet.from>packet.through ||
      Date.parse(packet.through)-Date.parse(packet.from)>=(days*dayMs) ||
      !Array.isArray(packet.rows) || packet.rows.length>days) return null;
  const fields=columns(window), rows=[], seen=new Set();
  for (const item of packet.rows) {
    const {day,end,partial}=item||{};
    if (!validDay(day) || seen.has(day) || day<packet.from || day>packet.through ||
        typeof partial!=='boolean' || typeof end!=='string' ||
        !/^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d{3})?Z$/.test(end) ||
        !(Date.parse(end)>Date.parse(day) && Date.parse(end)<=Date.parse(day)+dayMs)) return null;
    seen.add(day);
    const row={day,end,partial};
    for (const [key] of fields) {
      const value=item[key]??null;
      if (!count(value) && (value!==null || required.has(key))) return null;
      row[key]=value;
    }
    if (row.opens>row.toolViews || (row.kept!==null && row.held!==null && row.kept+row.held!==row.opens)) return null;
    rows.push(row);
  }
  return rows.sort((a,b)=>b.day.localeCompare(a.day));
}

export function historyChoices(catalog) {
  const tools=new Map([...catalog.values()].filter(t=>t.access!=='install' && validTool(t.id))
    .map(t=>[t.id,{...t,title:t.title||t.id}]));
  const groups=families(tools);
  const sections=new Set([...groups.values()].flatMap(ids=>ids.slice(1)));
  return [...tools.values()].filter(t=>!sections.has(t.id))
    .sort((a,b)=>(a.title||a.id).localeCompare(b.title||b.id,'en'))
    .flatMap(({id,title})=>{
      const name=title||id, ids=groups.get(id);
      if (!ids) return [{key:id,label:name,ids:[id]}];
      return [
        {key:id,label:name+' · All sections',ids,scope:'all-sections',
          sections:ids.slice(1).map(child=>sectionTitle(tools.get(child),tools))},
        {key:'main/'+id,label:name+' · Main section',ids:[id],scope:'main-section'},
        ...ids.slice(1).map(child=>({key:child,ids:[child],scope:'section',
          label:name+' · '+sectionTitle(tools.get(child),tools)}))
      ];
    });
}

// Estimates, peaks, busiest periods and active minutes cannot be recovered
// from per-section summaries. toolViews is the same site total in each row.
const additive=new Set(['opens','inputs','actionSignals','kept','held','measured','actionOpens','actionCovered']);
export function sectionHistory(packets,ids,query) {
  if (!ids.length || ids.length!==packets.length || new Set(ids).size!==ids.length ||
      query.tool!==ids[0]) return null;
  const sets=packets.map((packet,i)=>historyRows(packet,{...query,tool:ids[i]}));
  if (sets.some(rows=>!rows) || packets.some(p=>p.from!==packets[0].from || p.through!==packets[0].through)) return null;
  if (ids.length===1) return sets[0];
  const others=sets.slice(1).map(rows=>new Map(rows.map(row=>[row.day,row])));
  const fields=columns(query.window), combined=[];
  for (const base of sets[0]) {
    const {day,end,toolViews}=base;
    const group=[base,...others.map(rows=>rows.get(day))];
    if (group.some(row=>!row || row.end!==end || row.toolViews!==toolViews)) continue;
    const row={day,end,partial:group.some(r=>r.partial)};
    for (const [key] of fields) {
      row[key]=null;
      if (additive.has(key) && group.every(r=>r[key]!==null)) {
        row[key]=group.reduce((n,r)=>n+r[key],0);
        if (!count(row[key])) return null;
      }
    }
    if (row.opens>toolViews) return null;
    combined.push({...row,toolViews});
  }
  return combined;
}

export function historyCsv(rows,{tool,window,scope,ids}) {
  const fields=columns(window);
  const header=['Tool ID','Window','Last day UTC','Until UTC (exclusive)','Partial',...fields.map(([,label])=>label)];
  const lines=rows.map(row=>[tool,window,row.day,row.end,row.partial,...fields.map(([key])=>row[key])]);
  if (scope) {
    header.push('Scope','Included tool IDs');
    for (const line of lines) line.push(scope,ids.join(' '));
  }
  return [header,...lines].map(values=>values.join(',')+'\r\n').join('');
}

function download(rows,query) {
  const file=new Blob(['\uFEFF',historyCsv(rows,query)],{type:'text/csv;charset=utf-8'});
  const link=el('a');
  link.href=URL.createObjectURL(file);
  link.download='coolcode-'+query.tool+(query.scope?'-'+query.scope:'')+'-'+query.window+'-filtered-'+rows[0].day+'.csv';
  document.body.append(link);
  link.click();
  link.remove();
  setTimeout(()=>URL.revokeObjectURL(link.href),1000);
}

const overlaps = (first,last,period) => Date.parse(last.end)-Date.parse(first.end)<windows[period]*dayMs;
export function historyPair(rows,period) {
  // Prefer complete, non-overlapping windows, with provisional values still
  // available as soon as the first snapshot arrives.
  const complete=rows.filter(r=>!r.partial);
  const last=complete.length>1?complete[0]:rows[0];
  const older=rows.filter(r=>r.day<last.day);
  const first=older.find(r=>!r.partial && !overlaps(r,last,period)) ||
    older.find(r=>!overlaps(r,last,period)) || older[0];
  return {first,last};
}

function el(tag,text) {
  const node=document.createElement(tag);
  if (text!==undefined) node.textContent=text;
  return node;
}
function button(text,handler) {
  const node=el('button',text);
  node.type='button';
  node.onclick=handler;
  return node;
}
function select(parent,label,options) {
  const field=el('label',label), node=el('select');
  node.append(...options.map(([key,text])=>new Option(text,key)));
  field.append(node);
  parent.append(field);
  return node;
}
const format = n => n.toLocaleString('en-CA');
const dateLabel = row => row.day+(row.partial?' · partial':'');
function comparison(first,last,period) {
  const panel=el('div'), table=el('table'), head=table.createTHead().insertRow(), body=table.createTBody();
  const partial=first?.partial || last.partial;
  const overlap=first && overlaps(first,last,period);
  const difference=first && !partial && !overlap;
  if (partial) panel.append(el('p','Partial windows have incomplete time or measurement coverage.'));
  if (overlap) panel.append(el('p','These windows share traffic. Choose dates at least '+windows[period]+' days apart to compare separate periods.'));
  if (first && !difference) panel.append(el('p','Changes appear only for complete, separate windows.'));
  const times=[first,last].filter(Boolean).map(r=>new Date(Date.parse(r.end)-1).toISOString().slice(0,16).replace('T',' '));
  table.createCaption().textContent='Last included UTC minute · '+times.join(' and ');
  for (const text of ['Measure',...(first?['Earlier','Later']:['Saved']),...(difference?['Change']:[])]) {
    const th=el('th',text);
    th.scope='col';
    head.append(th);
  }
  for (const [key,label,definition] of columns(period)) {
    const row=body.insertRow(), name=el('th'), help=el('details'), summary=el('summary',label);
    name.scope='row';
    summary.title=definition;
    help.append(summary,el('p',definition));
    name.append(help);
    row.append(name);
    const approx=estimates.has(key)?'≈':'';
    for (const entry of [first,last].filter(Boolean)) {
      const cell=row.insertCell();
      cell.dataset.period=first?(entry===first?'Earlier':'Later'):'Saved';
      cell.textContent=entry[key]===null?'—':approx+format(entry[key]);
    }
    if (difference) {
      const delta=first[key]===null || last[key]===null?null:last[key]-first[key];
      const cell=row.insertCell();
      cell.dataset.period='Change';
      cell.textContent=delta===null?'—':approx+(delta>0?'+':'')+format(delta);
    }
  }
  const wrap=el('div');
  wrap.className='rh-scroll';
  wrap.append(table);
  panel.append(wrap);
  return panel;
}

function render(rows,query) {
  const panel=el('div'), result=el('div'), controls=el('div');
  controls.className='rh-dates';
  let {first,last}=historyPair(rows,query.window);
  const show=()=>result.replaceChildren(comparison(first,last,query.window));
  if (first) {
    const earlier=select(controls,'Earlier · last UTC date',[]);
    const later=select(controls,'Later · last UTC date',rows.slice(0,-1).map(r=>[r.day,dateLabel(r)]));
    later.value=last.day;
    function dates() {
      const choices=rows.filter(r=>r.day<last.day);
      earlier.replaceChildren(...choices.map(r=>new Option(dateLabel(r),r.day)));
      earlier.value=first.day;
      show();
    }
    later.onchange=()=>{
      last=rows.find(r=>r.day===later.value);
      if (first.day>=last.day || overlaps(first,last,query.window)) {
        first=rows.find(r=>r.day<last.day && !overlaps(r,last,query.window)) || rows.find(r=>r.day<last.day);
      }
      dates();
    };
    earlier.onchange=()=>{ first=rows.find(r=>r.day===earlier.value); show(); };
    dates();
  } else {
    controls.append(el('strong','Last UTC date · '+dateLabel(last)));
    panel.append(el('p','One snapshot available. A second saved date will enable comparison.'));
    show();
  }
  controls.append(button('Download history CSV',()=>download(rows,query)));
  panel.append(controls,el('p','Open a measure for its definition. A dash means unavailable. IP counts are estimates. The CSV includes all saved dates in this range.'),result);
  return panel;
}

export function rankingHistory(catalog,session,privateRequest) {
  const panel=el('details');
  panel.className='ranking-history';
  panel.append(el('summary','Compare saved tool counts'));
  panel.addEventListener('toggle',function start() {
    if (!panel.open || session.signal.aborted) return;
    panel.removeEventListener('toggle',start);
    const choices=historyChoices(catalog);
    const options=choices.map(({key,label})=>[key,label]);
    if (!options.length) return panel.append(el('p','No measured tools available.'));
    const controls=el('div'), status=el('p'), results=el('div');
    controls.className='rh-controls';
    status.setAttribute('role','status');
    const tool=select(controls,'Tool',options);
    if (options.some(([id])=>id==='robotwatch')) tool.value='robotwatch';
    const period=select(controls,'Reporting window',[['48h','48 hours'],['7d','7 UTC days']]);
    const days=select(controls,'Look back',[30,90,365].map(d=>[d,d+' days']));
    const refresh=button('Refresh history',load);
    const limit=el('label','Through UTC'),through=el('input');
    through.type='date';
    through.max=new Date().toISOString().slice(0,10);
    through.min='2026-01-01';
    through.value=through.max;
    limit.append(through);
    controls.append(limit,refresh);
    panel.append(el('p','Filtered opens only, independent of the live report. Each saved date covers the selected window. Change Through UTC to look back further. Missing dates have no snapshot. Only counts are kept.'),controls,status,results);
    let current;
    async function load() {
      if (session.signal.aborted) return;
      current?.abort();
      current=new AbortController();
      const signal=AbortSignal.any([session.signal,current.signal]);
      const {ids,scope,sections}=choices[tool.selectedIndex];
      const query={tool:ids[0],window:period.value,days:Number(days.value),...(through.value?{through:through.value}:{})};
      refresh.disabled=true;
      results.replaceChildren();
      status.textContent='Loading saved counts…';
      try {
        const packets=await Promise.all(ids.map(tool=>privateRequest(
          '/admin/ranking-history?'+new URLSearchParams({...query,tool}),{...session,signal})));
        if (signal.aborted) return;
        const packet=packets[0], rows=sectionHistory(packets,ids,query);
        if (!rows) return void (status.textContent='Saved counts did not match this request. Refresh history to try again.');
        status.textContent=tool.selectedOptions[0].textContent+' · '+period.selectedOptions[0].textContent+
          ' · '+packet.from+' to '+packet.through+' UTC · '+(rows.length?format(rows.length)+' saved '+(rows.length===1?'date':'dates'):'No saved dates in this range.');
        if (ids.length>1) results.append(el('p','Includes the main section and '+
          sections.join(', ')+
          '. Only dates with matching snapshots for every section appear. Select a section for other dates, IP estimates, peaks and active minutes.'));
        if (rows.length) results.append(render(rows,{...query,scope,ids}));
      } catch(error) {
        if (signal.aborted) return;
        if ([401,403].includes(error.status)) return session.lock();
        status.textContent=error.status===429?'Reporting limit reached. Try again shortly.':'Could not load saved counts. Refresh history to try again.';
      } finally {
        if (!signal.aborted) refresh.disabled=false;
      }
    }
    for (const field of [tool,period,days,through]) field.onchange=load;
    load();
  });
  session.signal.addEventListener('abort',()=>panel.replaceChildren(),{once:true});
  return panel;
}
