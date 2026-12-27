import {sampleDetail} from './report-time.mjs';

const site = 'https://coolcode.ca';
const time = date => new Date(date).toISOString().slice(0,16).replace('T',' ') + ' UTC';

export function pageCoverage(index, report) {
  if (!index?.kinds || !Array.isArray(index.experiences) || !index.experiences.length)
    throw Error('Missing Explore index');
  const groups = new Map(Object.entries(index.kinds).map(([key,title]) => [key, {title, items:[]}]));
  const checks = new Map(report?.checks.map(row => [row.id,row]));
  const pages = new Map();
  let failed = 0, pending = 0;
  for (const {id,name,href,parent,kind} of index.experiences) {
    const group = groups.get(kind);
    if (!group || !id || pages.has(id) || !name || typeof href !== 'string' ||
        !/^(?:\/[a-zA-Z0-9_-]+)+\/$/.test(href)) throw Error('Invalid Explore entry');
    // An older report may have the right ID but an earlier public path.
    const sample = checks.get(id);
    const row = sample?.url === site + href && sample.tool === parent ? sample : undefined;
    if (!row) pending++;
    else if (!row.ok) failed++;
    const page={id,name,href,parent,row};
    pages.set(id,page);
    group.items.push(page);
  }
  // Older public indexes have only pages. Each stop in the directory
  // belongs to one ordered trail and uses its existing page sample.
  const trailIds=new Set();
  const trails=(index.trails ?? []).map(({id,name,stops})=>{
    if (typeof id!=='string' || !/^[a-z0-9-]+$/.test(id) || trailIds.has(id) ||
        typeof name!=='string' || !name.trim() || !Array.isArray(stops) || stops.length<2)
      throw Error('Invalid Explore trail');
    trailIds.add(id);
    const items=stops.map((key,i)=>{
      const page=pages.get(key);
      if (!page || page.stop) throw Error('Invalid Explore trail stop');
      page.stop={id,name,step:i+1,total:stops.length};
      return page;
    });
    return {id,name,items,failed:items.filter(p=>p.row && !p.row.ok).length,
      waiting:items.filter(p=>!p.row).length};
  });
  const rank=trail=>trail.failed?0:trail.waiting?1:2;
  trails.sort((a,b)=>rank(a)-rank(b) || a.name.localeCompare(b.name,'en-CA'));
  const directory=checks.get('explore-index');
  return {groups:[...groups.values()].filter(g=>g.items.length), total:pages.size, pending, failed,
    trails, members:[...pages.values()].filter(page=>page.stop).length,
    directory:directory?.url===site+'/explore/'?directory:undefined};
}

function node(tag,text) {
  const element=document.createElement(tag);
  if (text!==undefined) element.textContent=text;
  return element;
}

function pageLink(text,path) {
  const link=node('a',text);
  link.href=path;
  link.referrerPolicy='no-referrer';
  return link;
}

const searchText = value=>value.normalize('NFKD').toLowerCase().replace(/\p{M}/gu,'').replace(/[^\p{L}\p{N}]+/gu,' ').trim();

function trailOptions(select, {trails,members,total,directory}) {
  const failed=trails.filter(trail=>trail.failed).length;
  const waiting=trails.filter(trail=>!trail.failed && trail.waiting).length;
  const summary=node('div');
  summary.className='trail-status';
  summary.append(node('strong',trails.length+' trails'),
    ' · '+(trails.length-failed-waiting)+' passed every stop · '+failed+' with failures · '+waiting+' waiting',
    node('small',members+' of '+total+' pages in trails · Directory links '+(!directory?'awaiting a sample':directory.ok?'passed':'failed')));
  const option=(key,title)=>{
    const choice=node('option',title);
    choice.value=key;
    select.append(choice);
  };
  option('', 'All pages');
  option('member','In any trail ('+members+')');
  option('outside','Outside trails ('+(total-members)+')');
  for (const {id,name,failed,waiting,items} of trails) {
    const result=[failed && failed+' failed',waiting && waiting+' waiting'].filter(Boolean).join(' · ');
    option('trail-'+id, (result || items.length+' passed')+' · '+name);
  }
  return summary;
}

function showStops(target, trail) {
  target.hidden=!trail;
  if (!trail) return target.replaceChildren();
  const route=node('div');
  route.setAttribute('role','list');
  route.setAttribute('aria-label','Stops in order');
  for (const [index,{name,href,row}] of trail.items.entries()) {
    const stop=node('div');
    stop.setAttribute('role','listitem');
    stop.className=!row?'pending':row.ok?'passed':'failed';
    stop.append(node('strong',(index+1)+' · '+(!row?'Waiting':row.ok?'Passed':'Failed')),pageLink(name,href));
    route.append(stop);
  }
  target.replaceChildren(pageLink('Open trail · '+trail.name,'/explore/#trail-'+trail.id),route);
}

function render(target, index, report, tools, filters) {
  const coverage=pageCoverage(index,report);
  const {groups,total,pending,failed,trails}=coverage;
  const header=node('h4','Explore activities');
  const counts=node('p',report ? total+' pages · '+(total-pending-failed)+' passed · '+failed+' failed · '+pending+' awaiting a sample' :
    total+' pages · No sample report available');
  counts.append(' · ',pageLink('Open Explore','/explore/'));
  const toolbar=node('div'), search=node('input'), status=node('select'), reset=node('button','Clear filters');
  const trail=node('select'), route=node('div');
  route.className='trail-stops';
  const summary=trails.length?trailOptions(trail,coverage):node('div');
  trail.value=filters.trail;
  toolbar.className='stats-toolbar';
  search.type='search';
  search.autocomplete='off';
  search.placeholder='Name, ID, path or tool';
  search.value=filters.query;
  for (const [key,title] of [['','All results'],['failed','Failed'],['pending','Waiting'],['passed','Passed']]) {
    const option=node('option',title);
    option.value=key;
    status.append(option);
  }
  status.value=filters.status;
  reset.type='button';
  const controls=[['Find an activity',search]];
  if (trails.length) controls.push(['Trail',trail]);
  controls.push(['Page status',status]);
  for (const [text,input] of controls) {
    const label=node('label',text);
    if (input===trail) label.className='trail-filter';
    label.append(input);
    toolbar.append(label);
  }
  toolbar.append(reset);
  const matches=node('output'), results=node('div');
  const parents=new Map(tools.map(tool=>[tool.id,tool.title]));
  const panels=groups.map(({title,items})=>{
    const fold=node('details'), list=node('ul');
    const summary=node('summary');
    const order = item=>!item.row ? 1 : item.row.ok ? 2 : 0;
    items.sort((a,b)=>order(a)-order(b) || a.name.localeCompare(b.name,'en-CA'));
    const rows=items.map(({id,name,href,parent,row,stop})=>{
      const item=node('li');
      item.className=!row?'pending':row.ok?'passed':'failed';
      const label=node('strong',!row?'Waiting':row.ok?'Passed':'Failed');
      const description=node('div');
      description.append(pageLink(name,href));
      const tool=parents.get(parent);
      if (tool) description.append(' · '+tool);
      description.append(' · ',node('code',id));
      if (stop) description.append(node('small',stop.name+' · Stop '+stop.step+' of '+stop.total));
      if (row) {
        const count=row.consecutive+(row.consecutive===1?' check':' checks');
        const previous=row.ok ? row.last_failure : row.last_ok;
        const result=row.ok && row.detail==='Passed' ? 'HTTP '+row.status : sampleDetail(row);
        description.append(node('small',result+' · '+Math.round(row.ms)+' ms · '+count+' since '+time(row.since)));
        if (previous) description.append(node('small',(row.ok?'Last failure · ':'Last success · ')+time(previous)));
      } else description.append(node('small',report?'No matching page in the latest report.':'No current report available.'));
      item.append(label,description);
      list.append(item);
      return {item, stop, text:searchText([title,id,name,href,parent,tool,stop?.name].join(' '))};
    });
    fold.append(summary,list);
    results.append(fold);
    return {title,fold,summary,rows};
  });
  function update() {
    filters.query=search.value;
    filters.status=status.value;
    filters.trail=trail.value;
    showStops(route,trails.find(t=>'trail-'+t.id===trail.value));
    const words=searchText(search.value).split(' ').filter(Boolean);
    const active=words.length>0 || Boolean(status.value || trail.value);
    let count=0;
    for (const {title,fold,summary,rows} of panels) {
      const visible=rows.filter(({item,text,stop})=>{
        const belongs=!trail.value || (stop ? trail.value==='member' || trail.value==='trail-'+stop.id :
          trail.value==='outside');
        item.hidden=!belongs || (status.value && item.className!==status.value) || !words.every(word=>text.includes(word));
        return !item.hidden;
      });
      count+=visible.length;
      fold.hidden=!visible.length;
      const failures=visible.filter(({item})=>item.className==='failed').length;
      const waiting=visible.filter(({item})=>item.className==='pending').length;
      summary.textContent=title+' ('+visible.length+')';
      if (failures) summary.append(node('strong',' · '+failures+' failed'));
      if (waiting) summary.append(' · '+waiting+' waiting');
      fold.open=visible.length>0 && (active || failures>0);
    }
    matches.textContent=!active ? '' : count ? count+' of '+total+' pages' : 'No pages match. Try clearing the filters.';
    reset.disabled=!search.value && !status.value && !trail.value;
  }
  reset.addEventListener('click',()=>{ search.value=status.value=trail.value=''; update(); search.focus(); });
  search.addEventListener('input',update);
  status.addEventListener('change',update);
  trail.addEventListener('change',update);
  update();
  target.replaceChildren(header,counts,summary,toolbar,route,matches,results);
}

// Opening Admin or Live errors must never fan out to the individual pages.
// Read a single public index on the first visit to Service status.
export function initializePageChecks(signal, tools) {
  const panel=document.getElementById('service-panel');
  const target=document.getElementById('page-checks');
  if (!panel || !target) return ()=>{};
  const filters={query:'',status:'',trail:''};
  let index, report, loading=false;
  async function show() {
    if (!panel.open || loading || signal.aborted) return;
    loading=true;
    try {
      if (!index) {
        target.textContent='Loading the Explore list…';
        const response=await fetch('/explore/index.json',{
          credentials:'omit', referrerPolicy:'no-referrer', redirect:'error', cache:'no-cache',
          signal:AbortSignal.any([signal,AbortSignal.timeout(12000)]),
        });
        if (!response.ok) throw Error();
        index=await response.json();
      }
      if (!signal.aborted) render(target,index,report,tools,filters);
    } catch {
      index=undefined;
      if (!signal.aborted) target.textContent='Explore list unavailable. Open the sample report above for individual page results.';
    } finally {
      loading=false;
    }
  }
  panel.addEventListener('toggle',show,{signal});
  show();
  return next=>{report=next;show()};
}
