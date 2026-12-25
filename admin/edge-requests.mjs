import {privateRequest} from './stats.mjs';
import {firstDay,dateRange,recent,unpack,calendar,summarize,coverage,bytes,number} from './edge-model.mjs';
import {missingKinds} from './request-kinds.mjs';
import {catalogueLink} from './tool-link.mjs';

export async function loadHttp(session,range) {
  const response=await privateRequest('/admin/edge?'+new URLSearchParams(range),session);
  let report;
  try { report=await unpack(response); }
  catch { throw Error('The compressed HTTP archive could not be read. Try again with an up-to-date browser.'); }
  return calendar(report,range);
}

function el(tag,text) {
  const node=document.createElement(tag);
  if (text!==undefined) node.textContent=text;
  return node;
}
function button(label,action) {
  const b=el('button',label);
  b.type='button';
  b.onclick=action;
  return b;
}

const regions=typeof Intl.DisplayNames==='function'?new Intl.DisplayNames('en-CA',{type:'region'}):null;
function region(code) {
  if (code==='XX') return 'Unknown';
  if (!regions || !/^[A-Z]{2}$/.test(code)) return code;
  return regions.of(code)+' · '+code;
}
const requestCount=n=>number(n)+(n===1?' request':' requests');
const labels={requests:'Requests',bytes:'Data sent',crawlers:'Crawler claims',hits:'Cache hits',
  large:'Watched requests',gets:'GET',heads:'HEAD',partialGets:'206 GET',missing:'404s'};
const delivery=['bytes','requests','crawlers','hits'];
const fileColumns=[...delivery,'missing','gets','heads','partialGets'];
const methodHelp=' GET includes requests for part of a file (206). HEAD asks for headers only. Neither confirms a completed download.';
const tables={
  tools:['Tools','Tool',[...delivery,'missing'],'All requests under each tool, including data, scripts and broken links. Shared site assets can fall outside these totals.'],
  watched:['Large files','Watched file',fileColumns,'Reviewed large files and compact alternatives. Rank by crawler claims and expand a watched file to see reported names.'+methodHelp],
  files:['Files','Path or file group',fileColumns,'An asterisk groups files. Only recognised public paths are shown individually.'+methodHelp],
  bots:['Crawlers','Reported program',['requests','bytes','large','missing'],'Names come from user agents and can be imitated. Scripts and headless browsers count too. Expand a name to see its tools. Watched requests cover the large files and their alternatives.'],
  errors:['404s','Missing address',['requests','crawlers'],'Every 404 response qualifies. Categories describe what was requested. A broken link can resemble a scanner, and a scanner may look like an ordinary browser.'],
  hours:['Hours','Hour starting UTC',['requests','bytes','crawlers','missing','large'],'Rank captured hours by requests, bytes or 404s to pinpoint spikes. A partial hour covers only part of that hour. The dates above apply to every row.'],
  statuses:['Status codes','HTTP response',['requests'],'200 means OK, 206 means partial content and 304 means a stored copy is still valid. Redirects and errors count too.'],
  cache:['Cache','Cloudflare result',['requests'],'HIT means Cloudflare used a saved copy. MISS means it needed to fetch one. DYNAMIC usually means a response was ineligible for caching. The other statuses cannot all be treated as GitHub downloads.'],
  countries:['Countries','Country',['requests','bytes'],'Cloudflare estimates the source country of each request. A VPN, proxy or crawler may be far from the person behind it. These totals cover all requests.']
};

export function initializeEdge(catalog,session) {
  const $=id=>document.getElementById('edge-'+id);
  const tools=new Map(catalog.map(tool=>[tool.id,tool]));
  const title=id=>tools.get(id)?.title || id;
  const start=$('start'),end=$('end'),measure=$('measure'),sort=$('sort'),find=$('find');
  const status=$('status'),results=$('results'),table=$('table'),plot=$('plot'),more=$('more');
  let serial=0,rows,summary,active=null,kind='tools',limit=12;
  function name(r) {
    if (r.tool) return title(r.tool);
    if (r.country) return region(r.country);
    if (r.kind) return missingKinds.get(r.kind) || (r.kind==='other'?'Other missing address':r.kind);
    return String(r.label ?? r.path ?? r.family ?? r.status);
  }
  function label(r) {
    if (r.tool) return catalogueLink(tools.get(r.tool),r.tool);
    if (r.agents?.length) {
      const fold=el('details'), list=el('ul');
      fold.append(el('summary',name(r)),list);
      for(const a of r.agents) list.append(el('li',a.family+' · '+requestCount(a.requests)));
      if (r.agents.reduce((n,a)=>n+a.requests,0)<r.crawlers)
        list.append(el('li','Some earlier requests have no recorded name for this file.'));
      return fold;
    }
    if (!r.tools?.length) return name(r);
    const fold=el('details');
    fold.append(el('summary',r.family));
    const list=el('ol');
    const ranked=sort.value==='missing'?[...r.tools].sort((a,b)=>b.missing-a.missing):r.tools;
    for (const tool of ranked) list.append(el('li',title(tool.tool)+' · '+requestCount(tool.requests)+' · '+number(tool.missing)+' missing'));
    fold.append(list);
    return fold;
  }
  function rank() {
    if (summary.limited && ['cache','countries'].includes(kind)) {
      $('summary').textContent='Unavailable for this window. Choose a day with full coverage.';
      table.replaceChildren();
      more.hidden=true;
      return;
    }
    const [,heading]=tables[kind];
    const columns=Array.from(sort.options,o=>o.value);
    const needle=find.value.trim().toLowerCase(),key=sort.value;
    const matches=summary[kind].filter(row=>!needle || [name(row),row.tool,...(row.tools||[]).flatMap(t=>[title(t.tool),t.tool])]
      .some(term=>term?.toLowerCase().includes(needle)));
    matches.sort((a,b)=>b[key]-a[key] || name(a).localeCompare(name(b),'en-CA'));
    const visible=matches.slice(0,limit);
    $('summary').textContent=(active || 'Selected dates')+' · '+(matches.length?
      number(visible.length)+' of '+number(matches.length)+(matches.length===1?' row · ':' rows · ')+requestCount(matches.reduce((n,r)=>n+r.requests,0))+
        (needle && kind==='bots'?' across all paths for the matching programs':''):
      needle?'No matching rows.':'No records for this breakdown.');
    more.hidden=matches.length<=limit;
    table.replaceChildren();
    if (!visible.length) return;
    const t=el('table');
    t.setAttribute('aria-label',tables[kind][0]+' by '+labels[key]);
    const head=t.createTHead().insertRow(),fields=[key,...columns.filter(k=>k!==key)];
    for (const text of [heading,...fields.map(k=>labels[k])]) {
      const cell=el('th',text);
      cell.scope='col';
      head.append(cell);
    }
    const body=t.createTBody();
    for (const row of visible) {
      const tr=body.insertRow(),th=el('th');
      th.scope='row';
      th.append(label(row));
      if (row.path) th.className='edge-path';
      const bar=el('span');
      bar.className='edge-meter';
      bar.style.setProperty('--share',100*row[key]/Math.max(1,visible[0][key])+'%');
      th.append(bar);
      tr.append(th);
      for (const k of fields) {
        const td=tr.insertCell();
        td.textContent=k==='bytes'?bytes(row[k]):number(row[k]);
        td.dataset.column=labels[k];
        if (k==='bytes') td.title=number(row[k])+' bytes';
      }
    }
    table.append(t);
  }
  function setSort(preferred) {
    const columns=tables[kind][2].filter(k=>!summary.limited || !['hits','gets','heads','partialGets'].includes(k));
    sort.replaceChildren(...columns.map(k=>new Option(labels[k],k)));
    if (columns.includes(preferred)) sort.value=preferred;
    find.disabled=sort.disabled=summary.limited && ['cache','countries'].includes(kind);
  }
  function choose(key) {
    kind=key;
    for (const b of $('choices').children) b.setAttribute('aria-pressed',String(b.dataset.key===kind));
    const [,,,note]=tables[kind];
    $('note').textContent=note;
    setSort();
    find.value='';
    limit=12;
    rank();
  }
  for (const [key,[title]] of Object.entries(tables)) {
    const b=button(title,()=>choose(key));
    b.dataset.key=key;
    $('choices').append(b);
  }
  sort.onchange=find.oninput=()=>{ limit=12; rank(); };
  more.onclick=()=>{ limit+=24; rank(); };

  function focusDate(day,totals) {
    active=day;
    const selected=day?rows.filter(row=>row.day===day):rows;
    summary=totals || summarize(selected);
    status.textContent=coverage(selected,summary);
    setSort(sort.value);
    const topBot=summary.bots.reduce((top,r)=>r.missing>(top?.missing||0)?r:top,null);
    const topTool=topBot?.tools.reduce((top,r)=>r.missing>(top?.missing||0)?r:top,null);
    const story=$('story');
    story.hidden=!topBot;
    if (topBot) {
      story.replaceChildren(el('strong',number(topBot.missing)+' of '+number(summary.missing)+' missing responses'),
        ' went to requests labelled '+topBot.family+'. '+(topTool?title(topTool.tool)+' accounted for '+number(topTool.missing)+' of those. ':''),
        button('See crawler 404s',()=>{
          choose('bots');
          sort.value='missing';
          rank();
          sort.focus();
        }));
    }
    $('totals').replaceChildren(...['requests','bytes','hits','crawlers','large','missing'].map(key=>{
      const box=el('div'),value=summary[key];
      box.append(el('strong',value===null?'N/A':key==='bytes'?bytes(value):number(value)),el('span',labels[key]));
      if (key==='bytes') box.title=number(value)+' bytes';
      return box;
    }));
    $('reset').disabled=!active;
    $('day').value=day || '';
    for (const b of plot.children) b.setAttribute('aria-pressed',String(b.dataset.day===active));
    $('reading').textContent=active?'Showing '+day+' UTC':'Showing all captured dates';
    limit=12;
    rank();
  }
  function trend() {
    const key=measure.value;
    const max=Math.max(1,...rows.map(row=>row[key]||0));
    plot.replaceChildren(...rows.map(row=>{
      const value=row.gap?'No capture':(key==='bytes'?bytes(row.bytes):number(row[key])+' '+labels[key].toLowerCase());
      const b=button('',()=>focusDate(row.day));
      b.title=row.day+' · '+value+(row.partial?' · partial':'');
      b.dataset.day=row.day;
      b.setAttribute('aria-label',b.title);
      b.setAttribute('aria-pressed',String(row.day===active));
      b.disabled=!!row.gap;
      b.onmouseenter=b.onfocus=()=>{ $('reading').textContent=b.title; };
      b.onmouseleave=b.onblur=()=>{ $('reading').textContent=active?'Showing '+active+' UTC':'Showing all captured dates'; };
      if (row.partial) b.className='edge-partial';
      if (!row.gap) b.style.setProperty('--height',row[key]?'max(2px,'+100*row[key]/max+'%)':'0px');
      return b;
    }));
    $('axis').replaceChildren(el('span',rows[0].day),el('span',rows.at(-1).day));
  }
  measure.onchange=trend;
  $('day').onchange=()=>focusDate($('day').value || null);
  $('reset').onclick=()=>focusDate(null);
  async function load(range) {
    const request=++serial;
    results.hidden=true;
    start.max=end.max=recent(1).end;
    status.textContent='Reading archived HTTP requests…';
    try {
      if (range) { start.value=range.start; end.value=range.end; }
      const dates=dateRange(start.value,end.value);
      const data=await loadHttp(session,dates);
      if (session.signal.aborted || serial!==request) return;
      rows=data;
      summary=summarize(rows);
      measure.querySelector('[value=hits]').disabled=!!summary?.limited;
      if (summary?.limited && measure.value==='hits') measure.value='requests';
      if (!summary) { status.textContent=coverage(rows,summary); return; }
      $('day').replaceChildren(new Option('All dates',''),...rows.map(row=>{
        const option=new Option(row.day+(row.gap?' · missing':''),row.day);
        option.disabled=!!row.gap;
        return option;
      }));
      if (!sort.children.length) choose(kind);
      focusDate(null,summary);
      $('history').hidden=rows.length<2;
      trend();
      results.hidden=false;
    } catch (error) {
      if (session.signal.aborted || serial!==request) return;
      if ([401,403].includes(error.status)) return session.lock();
      status.textContent=error.message || 'Could not read the HTTP archive. Try again.';
    }
  }
  for (const field of [start,end]) {
    field.min=firstDay;
    field.max=recent(1).end;
  }
  $('range').onsubmit=event=>{ event.preventDefault(); load(); };
  for (const b of $('range').querySelectorAll('[data-days]')) b.onclick=()=>load(recent(Number(b.dataset.days)));
  $('panel').addEventListener('toggle',()=>{
    if ($('panel').open && !serial) load(recent(7));
  },{signal:session.signal});
}
