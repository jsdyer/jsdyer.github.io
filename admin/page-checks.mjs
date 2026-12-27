import {sampleDetail} from './report-time.mjs';

const site = 'https://coolcode.ca';
const time = date => new Date(date).toISOString().slice(0,16).replace('T',' ') + ' UTC';

export function pageCoverage(index, report) {
  if (!index?.kinds || !Array.isArray(index.experiences) || !index.experiences.length)
    throw Error('Missing Explore index');
  const groups = new Map(Object.entries(index.kinds).map(([key,title]) => [key, {title, items:[]}]));
  const checks = new Map(report?.checks.map(row => [row.id,row]));
  const ids = new Set();
  let failed = 0, pending = 0;
  for (const {id,name,href,parent,kind} of index.experiences) {
    const group = groups.get(kind);
    if (!group || !id || ids.has(id) || !name || typeof href !== 'string' ||
        !/^(?:\/[a-zA-Z0-9_-]+)+\/$/.test(href)) throw Error('Invalid Explore entry');
    ids.add(id);
    // An older report may have the right ID but an earlier public path.
    const sample = checks.get(id);
    const row = sample?.url === site + href && sample.tool === parent ? sample : undefined;
    if (!row) pending++;
    else if (!row.ok) failed++;
    group.items.push({id,name,href,parent,row});
  }
  return {groups:[...groups.values()].filter(g=>g.items.length), total:ids.size, pending, failed};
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

function render(target, index, report, tools, filters) {
  const {groups,total,pending,failed}=pageCoverage(index,report);
  const header=node('h4','Explore activities');
  const counts=node('p',report ? total+' pages · '+(total-pending-failed)+' passed · '+failed+' failed · '+pending+' awaiting a sample' :
    total+' pages · No sample report available');
  counts.append(' · ',pageLink('Open Explore','/explore/'));
  const toolbar=node('div'), search=node('input'), status=node('select'), reset=node('button','Clear filters');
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
  for (const [text,input] of [['Find an activity',search],['Page status',status]]) {
    const label=node('label',text);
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
    const rows=items.map(({id,name,href,parent,row})=>{
      const item=node('li');
      item.className=!row?'pending':row.ok?'passed':'failed';
      const label=node('strong',!row?'Waiting':row.ok?'Passed':'Failed');
      const description=node('div');
      description.append(pageLink(name,href));
      const tool=parents.get(parent);
      if (tool) description.append(' · '+tool);
      description.append(' · ',node('code',id));
      if (row) {
        const count=row.consecutive+(row.consecutive===1?' check':' checks');
        const previous=row.ok ? row.last_failure : row.last_ok;
        const result=row.ok && row.detail==='Passed' ? 'HTTP '+row.status : sampleDetail(row);
        description.append(node('small',result+' · '+Math.round(row.ms)+' ms · '+count+' since '+time(row.since)));
        if (previous) description.append(node('small',(row.ok?'Last failure · ':'Last success · ')+time(previous)));
      } else description.append(node('small',report?'No matching page in the latest report.':'No current report available.'));
      item.append(label,description);
      list.append(item);
      return {item, text:searchText([title,id,name,href,parent,tool].join(' '))};
    });
    fold.append(summary,list);
    results.append(fold);
    return {title,fold,summary,rows};
  });
  function update() {
    filters.query=search.value;
    filters.status=status.value;
    const words=searchText(search.value).split(' ').filter(Boolean);
    const active=words.length>0 || Boolean(status.value);
    let count=0;
    for (const {title,fold,summary,rows} of panels) {
      const visible=rows.filter(({item,text})=>{
        item.hidden=(status.value && item.className!==status.value) || !words.every(word=>text.includes(word));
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
    reset.disabled=!search.value && !status.value;
  }
  reset.addEventListener('click',()=>{ search.value=status.value=''; update(); search.focus(); });
  search.addEventListener('input',update);
  status.addEventListener('change',update);
  update();
  target.replaceChildren(header,counts,toolbar,matches,results);
}

// Opening Admin or Live errors must never fan out to the individual pages.
// Read a single public index on the first visit to Service status.
export function initializePageChecks(signal, tools) {
  const panel=document.getElementById('service-panel');
  const target=document.getElementById('page-checks');
  if (!panel || !target) return ()=>{};
  const filters={query:'',status:''};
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
