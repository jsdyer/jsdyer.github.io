import {privateRequest} from './stats.mjs';
import {firstDay,number,bytes} from './edge-model.mjs';
import {calendar,directories,feeds,formats,firstVisits,gapLabel,weekEnding} from './behaviour-model.mjs';

const studies={
  redirects:['Redirects','Which names generated the most requests?',
    'Redirects include HTTP 301, 302, 303, 307 and 308. Successful GETs returned 200. Bytes include headers. The HTTP breakdown includes all methods.'],
  gaps:['Sitemap gaps','Which parts of the directory did each name reach?',
    'Compare distinct pages with a successful GET against the lists frozen on 25 December 2026. At 100 or more outside pages we flag zero listed pages as a complete gap, or outside coverage at least 30 percentage points higher as a wide gap. This cannot tell us which links a crawler followed.'],
  returns:['Return visits','Which records came back into view?',
    'Yesterday’s overlap counts distinct records fetched under the same name on both UTC days. Repeats are successful GETs above the distinct record count for the selected day. We time each record from its last earlier visit across continuous captures, or use its first two different active minutes on the selected day.'],
  formats:['Pages vs files','Did they fetch pages or the underlying data?',
    'Percentages use all successful GETs under that name, including repeats. We infer type from the address. HTML includes directory pages, JSON includes GeoJSON and JSONL, CSV includes TSV and XML includes feeds. Older captures can group downloads under Other.'],
  feeds:['Feed checks','Who keeps checking for updates?',
    'Checks include GET and HEAD responses of any status. Each column is one UTC hour. The median interval uses distinct minutes with checks. Hours outside the capture are shaded.'],
  races:['Discovery races','Who reached a new tool first?',
    'The clock starts when the catalogue check first spots a new tool, which can be after launch. We rank the earliest observed successful homepage GET for each name in the dates shown through the selected day. Equal times share a place. Missing days and earlier visits can change the order.']
};
const today=()=>new Date().toISOString().slice(0,10);
const stamp=s=>new Date(s).toISOString().slice(0,19).replace('T',' ');
const minutes=n=>n==null?'No interval':number(n)+' min';
const sum=(bots,key)=>bots.reduce((n,b)=>n+b[key],0);
const pct=(value,total)=>total?number(value/total*100)+'%':'—';
const byVolume=(a,b)=>b.requests-a.requests || a.family.localeCompare(b.family);
const matching=(row,family)=>(row?.bots || []).filter(b=>!family || family===b.family).sort(byVolume);

function el(tag,text,cls) {
  const node=document.createElement(tag);
  if (text!=null) node.textContent=text;
  if (cls) node.className=cls;
  return node;
}
function card(title,detail) {
  const box=el('div',null,'cb-card');
  box.append(el('h4',title));
  if (detail) box.append(el('p',detail));
  return box;
}
function bar(box,label,value,total,secondary=false) {
  const row=el('div',null,'cb-bar');
  const line=el('div',null,'cb-track');
  line.setAttribute('aria-hidden','true');
  const fill=el('span');
  fill.style.width=total?100*value/total+'%':'0%';
  if (value) fill.style.minWidth='2px';
  line.append(fill);
  if (secondary) line.classList.add('cb-secondary');
  row.append(el('span',label),el('b',number(value)+' · '+pct(value,total)),line);
  box.append(row);
}
function responses(bot) {
  const box=card(bot.family,number(bot.requests)+(bot.requests===1?' request':' requests')+' · '+bytes(bot.bytes));
  bar(box,'Successful GETs',bot.success,bot.requests);
  bar(box,'Redirects',bot.redirects,bot.requests,true);
  box.append(el('small',Object.entries(bot.status).map(([code,n])=>'HTTP '+code+' × '+number(n)).join(' · ')));
  return box;
}
function files(bot) {
  const box=card(bot.family,number(bot.success)+' successful GETs');
  for (const [key,label] of Object.entries(formats)) {
    if (bot.formats[key]) bar(box,label,bot.formats[key],bot.success,key!=='html');
  }
  return box;
}
function directory(bot,key,c,study,sampled) {
  const ref=directories[key];
  const box=card(bot.family,ref.title);
  if (study==='gaps') {
    const label=gapLabel(key,c);
    if (label) box.append(el('strong',label,'cb-flag'));
    bar(box,'Listed · '+number(ref.listed)+' pages',c.listed,ref.listed);
    bar(box,'Outside · '+number(ref.unlisted)+' pages',c.unlisted,ref.unlisted,true);
  } else {
    box.append(el('b',number(c.distinct)+' distinct · '+number(c.repeats)+(sampled?' estimated repeats':' repeats')));
    if (c.returning==null) box.append(el('p','Yesterday’s overlap unavailable'));
    else bar(box,'Also seen yesterday',c.returning,c.distinct);
    box.append(el('small','Median return interval · '+minutes(c.medianReturn)));
  }
  return box;
}
function feed(bot,key,f,row) {
  const box=card(bot.family,feeds[key]+' · '+number(f.checks)+(f.checks===1?' check':' checks'));
  const plot=el('div',null,'cb-hours');
  plot.setAttribute('aria-hidden','true');
  const peak=Math.max(1,...f.bins);
  const counts=[];
  f.bins.forEach((value,i)=>{
    const start=Date.parse(row.day)+i*3600000;
    const cell=el('span');
    const label=String(i).padStart(2,'0')+':00';
    if (start>=Date.parse(row.through) || start+3600000<=Date.parse(row.from)) {
      cell.className='cb-outside';
      cell.title=label+' · outside capture';
    } else {
      cell.title=label+' · '+number(value);
      if (value) {
        const fill=el('i');
        fill.style.height='max(2px,'+100*value/peak+'%)';
        cell.append(fill);
        counts.push(cell.title);
      }
    }
    plot.append(cell);
  });
  const details=el('details');
  details.append(el('summary','Hours with checks (UTC)'),el('p',counts.join('  /  ')));
  box.append(el('b','Median interval · '+minutes(f.median)),plot,el('small','00:00 – 23:59 UTC · Peak '+number(peak)+' per hour'),details);
  return box;
}
function cards(study,days,family,bots) {
  if (study==='races') return firstVisits(days,family).map(r=>{
    const box=card(r.tool,'Catalogue · '+stamp(r.since)+' UTC');
    box.append(el('b','#'+r.place+' · '+r.family+' · '+minutes(r.minutes)));
    return box;
  });
  const row=days.at(-1);
  if (study==='redirects') return bots.map(responses);
  if (study==='formats') return bots.map(files);
  if (study==='feeds') return bots.flatMap(bot=>Object.entries(bot.feeds)
    .filter(([,f])=>f.checks).map(([key,f])=>feed(bot,key,f,row)));
  return bots.flatMap(bot=>Object.entries(bot.directories).filter(([,c])=>c.distinct)
    .map(([key,c])=>({bot,key,c}))).sort((a,b)=>b.c.distinct-a.c.distinct)
    .map(({bot,key,c})=>directory(bot,key,c,study,row.sampled));
}

export function initializeBehaviour(session) {
  const $=id=>document.getElementById('cb-'+id);
  const date=$('date'),names=$('name'),results=$('results'),studyBox=$('study');
  let days=[],serial=0,study='redirects';
  date.min=firstDay;
  date.max=date.value=today();
  function render() {
    const family=names.value;
    const row=days.find(d=>d.day===date.value);
    const bots=matching(row,family);
    const period=days.filter(d=>d.day<=date.value);
    for (const [index,button] of [...$('days').children].entries()) {
      const day=days[index];
      button.setAttribute('aria-pressed',String(day===row));
      const count=sum(matching(day,family),'requests');
      button.lastChild.textContent=day.missing?'Missing':number(count)+(count===1?' request':' requests');
    }
    for (const b of $('studies').children) b.setAttribute('aria-pressed',String(b.value===study));
    const [,title,guide]=studies[study];
    const scope=study==='races'?period[0].day+' to '+row.day:row.day;
    $('status').textContent=row.missing?'No capture for '+row.day+' UTC. A missing capture is not zero traffic.':
      [row.closed?'Closed':'Provisional',row.partial?'Partial coverage':'',row.sampled?'Sampled':'',
       stamp(row.from)+' to before '+stamp(row.through)+' UTC','Saved '+stamp(row.captured)+' UTC'].filter(Boolean).join(' · ');
    const boxes=cards(study,period,family,bots);
    const requests=sum(bots,'requests');
    const totals=study==='races'?number(boxes.length)+' placed · '+period.filter(d=>!d.missing).length+' of '+period.length+' dates captured':
      row.missing?'No capture':number(bots.length)+(bots.length===1?' name':' names')+' · '+number(requests)+(requests===1?' request':' requests')+' · '+bytes(sum(bots,'bytes'));
    $('summary').textContent=[studies[study][0],family || 'All names',scope+' UTC',totals].join(' · ');
    studyBox.replaceChildren(el('h3',title),el('p',guide));
    if (row.sampled && study!=='races') studyBox.append(el('p',study==='returns'?
      'Cloudflare can give one sampled request the weight of several. A repeat estimate can include this extra weight even when we saw only one visit to a page.':
      'Cloudflare sampled this capture. Totals are estimates and individual pages or checks can be missing.','cb-warning'));
    if (study==='races' && period.some(d=>d.missing || d.sampled || d.partial || !d.closed))
      studyBox.append(el('strong','Incomplete coverage. Treat ranks as provisional.'));
    const grid=el('div',null,'cb-grid');
    grid.append(...boxes);
    if (boxes.length) studyBox.append(grid);
    else if (!row.missing || study==='races') studyBox.append(el('p',study==='races'?
      'No new tool homepage visits recorded for this selection.':'No matching requests in this study. Try another date or name.'));
  }
  for (const [key,[label]] of Object.entries(studies)) {
    const button=el('button',label);
    button.type='button';
    button.value=key;
    button.onclick=()=>{ study=key; render(); };
    $('studies').append(button);
  }
  async function load(end) {
    const request=++serial;
    const family=names.value;
    date.max=today();
    date.value=end;
    results.hidden=true;
    names.disabled=true;
    $('status').textContent='Reading private crawler captures…';
    try {
      const range=weekEnding(end);
      const response=await privateRequest('/admin/behaviour?'+new URLSearchParams(range),session);
      if (request!==serial || session.signal.aborted) return;
      days=calendar(response,range);
      const options=new Set(days.flatMap(d=>[...(d.bots || []),...(d.races || [])].map(b=>b.family)));
      names.replaceChildren(new Option('All names',''),...[...options].sort().map(s=>new Option(s,s)));
      if (options.has(family)) names.value=family;
      names.disabled=false;
      $('days').replaceChildren(...days.map(d=>{
        const button=el('button');
        button.type='button';
        button.value=d.day;
        button.append(el('b',d.day),el('span'));
        button.onclick=()=>{ date.value=d.day; render(); };
        return button;
      }));
      render();
      results.hidden=false;
    } catch (error) {
      if (request!==serial || session.signal.aborted) return;
      if ([401,403].includes(error.status)) return session.lock();
      $('status').textContent=error.status===429?'Reporting limit reached. Retry shortly.':'Could not read the private crawler archive. Refresh to try again.';
    }
  }
  names.onchange=render;
  date.onchange=()=>{ if (date.validity.valid) load(date.value); };
  $('range').onsubmit=e=>{ e.preventDefault(); load(date.value); };
  $('today').onclick=()=>load(today());
  $('panel').addEventListener('toggle',()=>{
    if ($('panel').open && !serial) load(today());
  },{signal:session.signal});
  session.signal.addEventListener('abort',()=>{
    days=[];
    results.hidden=true;
    for (const field of [names,$('days'),$('summary'),$('status'),studyBox]) field.replaceChildren();
  },{once:true});
}
