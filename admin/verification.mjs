import {providerRows} from './provider-health.mjs';
import {catalogueLink} from './tool-link.mjs';

const stages = {
  source:['Publisher','Compare the original release with the edition in the tool. Check that the period, units and scope match.'],
  collect:['Collection','Review the source dates and the download step. A successful site build can skip collection.'],
  import:['Import','Reconcile the selected fields with the original records before accepting a new baseline.'],
  publish:['Publication','Compare the published dates with the last successful collection and the deployment.'],
  page:['Page load','Open the exact route and check its title, content and destination.'],
  render:['Rendering','Check startup, visible content and horizontal scrolling on both screens. Repeat with external resources enabled if a dependency was blocked.'],
  visitor:['Visitor task','Repeat the example on phone and desktop. Check the answer against the original evidence.']
};
const states = {failed:['×','Failed'], review:['!','Review'], limited:['◐','Partial'],
  unknown:['?','No evidence'], pass:['✓','Passed'], na:['–','Not applicable']};
const keys = Object.keys(stages);
const when = at => Number.isFinite(Date.parse(at)) ? new Date(at).toISOString().slice(0,16).replace('T',' ')+' UTC' : 'No date';
const plain = s => String(s).normalize('NFD').replace(/\p{M}/gu,'').toLowerCase();
function resultLabel(stage,status) {
  if(stage==='publish' && status==='failed')return 'Data issue';
  return states[status][1];
}
const severity = ['New','24 h+','72 h+','7 days+'];
function node(tag, text, cls) {
  const n=document.createElement(tag);
  if (text!=null) n.textContent=text;
  if (cls) n.className=cls;
  return n;
}
function link(label, path) {
  const a=node('a',label);
  a.href=path; a.rel='noopener noreferrer'; a.target='_blank'; a.referrerPolicy='no-referrer';
  return a;
}
function evidenceLink(url) {
  return /^https:\/\/(?:coolcode\.ca|raw\.githubusercontent\.com\/jsdyer|www\.cga\.cw|www150\.statcan\.gc\.ca|open\.alberta\.ca|open\.canada\.ca)\/[a-zA-Z0-9_./?&=%-]+$/.test(url);
}
export function verificationData(report,catalog) {
  let data=report?.verification;
  if(data?.version!==1 || !data.checked_at || data.checked_at!==report.checked_at ||
    !Number.isFinite(Date.parse(data.checked_at)) || !data.tools || !data.samples || !data.editions || !data.delivery ||
    !Array.isArray(data.open) || !Array.isArray(data.recovered) || !Array.isArray(report.integrity?.tools) ||
    !Array.isArray(report.rows)) return null;
  // A catalogue change and a scheduled observation can publish independently.
  // Validate every saved row before projecting it onto exact current IDs.
  const index=new Map(catalog.map(t=>[t.id,t]));
  const saved=Object.keys(data.tools);
  if(!index.size || index.size!==catalog.length || Array.isArray(data.tools) ||
    !catalog.every(t=>typeof t.id==='string' && t.id && typeof t.title==='string' && t.title) ||
    !saved.some(id=>index.has(id)))return null;
  // The first reports predate the render rotation. Do not infer a pass.
  if(!Object.hasOwn(data,'renders')){
    const tools={...data.tools};
    for(const id of saved)if(tools[id] && !Object.hasOwn(tools[id],'render'))
      tools[id]={...tools[id],render:index.get(id)?.access==='install'?'na':'unknown'};
    data={...data,tools,renders:{}};
  }
  if(!data.renders || typeof data.renders!=='object' || Array.isArray(data.renders) ||
    !Object.values(data.renders).every(item=>item && Number.isFinite(Date.parse(item.checked_at)) &&
      typeof item.detail==='string' && ['360','1280'].every(w=>
      ['load','task','layout','timeout','unavailable','retry','pass'].includes(item.screens?.[w]))))return null;
  if(!saved.every(id=>keys.every(k=>Object.hasOwn(states,data.tools[id]?.[k])) &&
    [data.editions[id]??[],data.samples[id]??[]].every(rows=>Array.isArray(rows)&&rows.every(r=>r && typeof r==='object'))))return null;
  if (![...data.open,...data.recovered].every(i=>i&&Object.hasOwn(stages,i.stage)&&
    typeof i.tool==='string'&&typeof i.detail==='string'&&[0,1,2,3].includes(i.tier)&&
    Number.isInteger(i.observations)&&i.observations>0&&Number.isFinite(Date.parse(i.since))&&
    Number.isFinite(Date.parse(i.last))&&Date.parse(i.last)>=Date.parse(i.since))) return null;
  if(data.open.some(i=>!Object.hasOwn(data.tools,i.tool)||!['failed','review'].includes(data.tools[i.tool][i.stage])))return null;
  const missing=new Set(catalog.filter(t=>!Object.hasOwn(data.tools,t.id)).map(t=>t.id));
  const retired=saved.filter(id=>!index.has(id)).length;
  const tools=Object.fromEntries(catalog.map(({id})=>[id,missing.has(id)?
    Object.fromEntries(keys.map(k=>[k,'unknown'])):data.tools[id]]));
  const open=data.open.filter(i=>index.has(i.tool));
  const excluded=data.open.length-open.length;
  const alignment=retired||missing.size?
    (index.size-missing.size)+' of '+index.size+' current tools matched. '+
    [missing.size && missing.size+' awaiting a report',retired && retired+' former '+(retired===1?'ID':'IDs')+' excluded',
      excluded && excluded+(excluded===1?' finding':' findings')+' on former IDs'].filter(Boolean).join(' · ')+'.':'';
  return {...data,index,tools,open,missing,alignment,
    recovered:data.recovered.filter(i=>index.has(i.tool)&&!missing.has(i.tool))};
}

export function verificationSummary(data,now=Date.now()) {
  const age=now-Date.parse(data.checked_at);
  const stale=age>7200000||age< -300000;
  const warning=[stale && 'Saved checks are overdue or ahead of this clock. Current results are unknown.',
    data.alignment].filter(Boolean).join(' ');
  const count=new Set(data.open.map(i=>i.tool)).size;
  const week=new Set(data.open.filter(i=>i.tier===3).map(i=>i.tool)).size;
  const examples=[...new Set(data.open.map(i=>data.index.get(i.tool).title))].slice(0,3);
  const noTask=Object.values(data.tools).filter(r=>r.visitor==='unknown').length;
  return {level:stale?'review':week?'urgent':count||warning?'review':'quiet',
    label:stale?'Unknown':!count&&warning?'Partial':count+' to review',
    text:(week?week+' tools with findings open at least a week. ':'')+(examples.join(' · ')||'No open findings in the checks that ran.'),
    note:data.index.size+' tools · '+noTask+' without current visitor evidence · '+when(data.checked_at),warning};
}
function line(container, title, text, href, label) {
  const row=node('div',null,'v-evidence');
  row.append(node('b',title),node('span',text));
  if (href && evidenceLink(href)) row.append(link(label||'Evidence ↗',href));
  container.append(row);
  return row;
}
function incident(box,i) {
  const li=node('li');
  li.dataset.state=i.unconfirmed?'review':i.state;
  li.append(node('b',stages[i.stage][0]+' · '+i.detail),
    node('span',(i.unconfirmed?'Awaiting confirmation · ':'')+severity[i.tier]+' · First seen '+when(i.since)+
       ' · '+i.observations+' observation'+(i.observations===1?'':'s')+' · Last seen '+when(i.last)));
  box.append(li);
}
function evidence(container, stage, entry, data, report, guide) {
  const {id}=entry.tool, rows=entry.workflows;
  const status=entry.steps[stage];
  const heading=node('div',null,'v-cap');
  heading.append(node('h4',stages[stage][0]),node('span',resultLabel(stage,status)));
  container.dataset.state=status;
  container.replaceChildren(heading);
  if(data.missing.has(id)){
    container.append(node('p','This tool has no matching entry in the saved report. Check again after the next monitor run.'));
    return;
  }
  if(stage==='source'){
    if(guide?.detail)container.append(node('p',guide.detail));
    const providers=(Array.isArray(data.credentials)?data.credentials:[]).filter(k=>k.tool===id);
    for(const check of providerRows(providers, Date.parse(data.checked_at))){
      const row=line(container,check.label+' · '+check.key,
        check.detail+' Last attempt '+when(check.checkedAt)+' · Last success '+when(check.lastSuccessAt));
      const action=node('a','Review API keys →'); action.href='#api-keys'; row.append(action);
    }
    for (const check of data.editions[id]||[]) {
      line(container,check.label,'Publisher '+(check.current||'unknown')+' · CoolCode '+(check.published||'unknown')+
        ' · '+when(check.checked_at)+(check.state==='behind'?' · Newer edition available.':' · '+check.detail),check.url,'Original ↗');
    }
    for (const sample of data.samples[id]||[]) {
      line(container,sample.name,(sample.ok?'Sample passed':'Sample failed')+' · '+when(sample.checked_at)+' · HTTP '+(sample.status??'unavailable'));
    }
    if(!data.editions[id]?.length && status!=='na')container.append(node('p','No independent edition comparison for this tool. A working lookup covers only its sample.'));
    if(status==='na')container.append(node('p','Local inputs or installed software. There is no recurring publisher comparison.'));
    if(guide?.policy)container.append(node('p',guide.policy));
  }
  if(stage==='collect'||stage==='publish'){
    if(stage==='publish'){
      const warning=entry.reading?.directory || report.integrity.directory_warning;
      line(container,'Catalogue',warning || (entry.reading?'The directory matched this tool’s registered name, route, repository and access type.':'No directory reading.'));
    }
    for(const r of rows) {
      const ex=r.execution, last=ex.latest, out=r.output;
      const base='https://github.com/'+r.repo+'/actions/runs/';
      const row=line(container,r.workflow,stage==='collect'?
        ('Last collection step · '+(ex.collection_result||'no separate result')+' · Latest run · '+(last?.conclusion||last?.status||'unknown')):
        (out.status.replaceAll('_',' ')+(out.run_alignment?' · '+out.run_alignment.replaceAll('_',' '):'')));
      if(last)row.append(link('Run ↗',base+last.id));
      if(stage==='collect'){
        if(ex.latest_collection && ex.latest_collection.id!==last?.id)row.append(link('Collection ↗',base+ex.latest_collection.id));
        if(last)for(const job of ex.failed_jobs||[])row.append(link('Failed job ↗',base+last.id+'/job/'+job.id));
        for(const reason of r.reasons)container.append(node('p',reason));
        for(const p of out.paused_sources||[]){
          line(container,p.name,'Checks paused since '+p.since+' · Last register check '+when(p.register_checked_at)+
            ' · Last warning list check '+p.warnings_checked_at+' · Historical copies preserved');
        }
        for(const check of out.retained_checks||[]){
          const direct=check.independent_checked_at;
          line(container,check.area,(direct===check.checked_at&&direct?'Independent full check ':'Last full check ')+when(check.checked_at)+
            (direct&&direct!==check.checked_at?' · Independent check '+when(direct):'')+
            (check.partial_review_at?' · Partial review '+when(check.partial_review_at):'')+
            (check.indexed_review_at?' · Indexed copy reviewed '+when(check.indexed_review_at):''));
        }
        for(const s of out.sources||[])line(container,s.name,s.detail);
        for(const s of ex.failed_steps||[])line(container,'Failed step',s);
      }else{
        if(ex.passed_deploy_job&&last&&Number.isSafeInteger(ex.passed_deploy_job))row.append(link('Deploy passed ↗',base+last.id+'/job/'+ex.passed_deploy_job));
        for(const c of out.checks)line(container,c.label,(c.timestamp||'Unavailable')+' · '+c.status,c.url,'Status ↗');
        if(out.run_alignment==='date_only')container.append(node('p','A date alone cannot identify the run that published this file.'));
      }
    }
    if(stage==='collect' && status==='limited')container.append(node('p','Workflow evidence is available for this stage. Individual downloads have limited verification.'));
    if(!rows.length && stage==='collect')container.append(node('p',guide?.policy||'No scheduled workflow is attached to this tool. Check its manual or on-demand process.'));
    if(!rows.length && stage==='publish')container.append(node('p','Directory evidence only. No separate deployment receipt is available.'));
  }
  if(stage==='import'){
    const checks=entry.reading?.checks||[];
    if(!checks.length)container.append(node('p','No monitored file comparison. Local calculations and on-demand results need their own tests.'));
    for(const c of checks){
      const value=pair=>pair? [pair[0],pair[1]===null?'':pair[1]?.toLocaleString('en-CA')+' '+(c.unit||'')].filter(Boolean).join(' · ') : 'Unavailable';
      const row=line(container,c.label,(value(c.observed)||'No reading')+' · '+(c.scope||'Date or count only'),c.url,'File ↗');
      if(c.issues)row.append(node('span','Baseline · '+(value(c.baseline)||'None')+' · '+c.issues.join(' · ')));
      if(c.notice)row.append(node('span',c.notice));
    }
  }
  if(stage==='page'){
    const p=data.delivery[id];
    line(container,'Public route',p?p.detail+' · '+when(p.checked_at):'No reading available.');
    container.append(node('p','The page check reads the initial HTML. It cannot confirm a calculation or an interactive result.'));
  }
  if(stage==='render'){
    const sample=data.renders[id];
    if(sample){
      container.append(node('p',sample.detail));
      for(const [width,label] of [['360','Phone'],['1280','Desktop']])
        line(container,label+' · '+width+' px',sample.screens[width]+' · '+when(sample.checked_at));
      if(status==='unknown')container.append(node('p','This sample is incomplete or older than 30 hours.'));
    }else container.append(node('p',status==='na'?'This project has no first-party tool page.':'Waiting for a browser sample. Each report checks up to 24 tools, oldest first.'));
    if(status!=='na')container.append(node('p','Chromium requests only first-party resources. This check does not exercise controls or verify results.'));
  }
  if(stage==='visitor'){
    const test=report.visitor_checks?.cases?.[id];
    if(test){
      container.append(node('p',test.task));
      line(container,'Phone · 360 px',test.screens['360']+' · '+when(report.visitor_checks.checked_at));
      line(container,'Desktop · 1280 px',test.screens['1280']+' · '+when(report.visitor_checks.checked_at));
    } else container.append(node('p',entry.tool.access==='install'?'Installation and execution require a separate review.':'No recurring browser task recorded. Try a known example on both screens.'));
    if(guide?.review)line(container,'Earlier review · '+guide.review.date+' · '+guide.review.result,
      guide.review.task+' '+guide.review.observed);
  }
  if(['visitor','page','render'].includes(stage) && status==='limited')container.append(node('p','The observation predates a later workflow or required a retry. Recheck the current page.'));
  if(status!=='na')container.append(node('p',stages[stage][1],'v-action'));
  const history=data.recovered.filter(i=>i.tool===id && i.stage===stage);
  for(const h of history.slice(0,4))line(container,'Cleared '+when(h.cleared),h.detail);
}

function makeEntries(data, report, catalog) {
  const readings=new Map(report.integrity.tools.map(t=>[t.id,t]));
  return catalog.map(tool=>{
    const steps=data.tools[tool.id], findings=data.open.filter(i=>i.tool===tool.id);
    if(data.missing.has(tool.id))return {tool,steps,findings,workflows:[],query:plain([tool.title,tool.id,tool.genre].join(' '))};
    const workflows=report.rows.filter(r=>r.tool_ids?.includes(tool.id));
    const query=plain([tool.title,tool.id,tool.genre,...findings.map(i=>i.detail),
      ...(Array.isArray(data.credentials)?data.credentials:[]).filter(i=>i.tool===tool.id).map(i=>i.key+' '+i.label),
      ...(data.editions[tool.id]||[]).map(i=>i.label),...workflows.map(w=>w.reasons.join(' '))].join(' '));
    return {tool,steps,findings,workflows,query,reading:readings.get(tool.id)};
  }).sort((a,b)=>(b.findings[0]?.tier??-1)-(a.findings[0]?.tier??-1)||
    (a.findings[0]?.since||'').localeCompare(b.findings[0]?.since||'')||a.tool.title.localeCompare(b.tool.title));
}

export function initializeVerification(session,catalog,notify) {
  const el=id=>document.getElementById('v-'+id);
  const search=el('search'), filter=el('filter'), select=el('tool'), path=el('path');
  let data, report, entries=[], options=[], guide={}, current=new URL(location.href).searchParams.get('tool');
  let stage, previousId;
  const filters=[
    ['all','All tools',()=>true],
    ['issues','Open findings',r=>r.findings.length],
    ['week','7 days or longer',r=>r.findings.some(i=>i.tier===3)],
    ['three','At least 72 hours',r=>r.findings.some(i=>i.tier>=2)],
    ['day','At least 24 hours',r=>r.findings.some(i=>i.tier>=1)],
    ...keys.map(k=>[k,stages[k][0]+' findings',r=>r.findings.some(i=>i.stage===k)]),
    ['gaps','Missing evidence',r=>Object.values(r.steps).includes('unknown')],
    ['unrendered','No current render check',r=>r.steps.render==='unknown'],
    ['unverified','No visitor evidence',r=>r.steps.visitor==='unknown'],
    ['cleared','Recently cleared',r=>data.recovered.some(i=>i.tool===r.tool.id)]
  ];
  function showDetails(entry,k) {
    stage=k;
    for(const b of path.children)b.setAttribute('aria-pressed',String(b.dataset.stage===k));
    evidence(el('detail'),k,entry,data,report,guide[entry.tool.id]);
  }
  function draw(write=false) {
    if(session.signal.aborted || !data)return;
    const index=options.findIndex(r=>r.tool.id===current);
    el('prev').disabled=index<=0; el('next').disabled=index<0||index>=options.length-1;
    el('match').textContent=index<0?'No tools match these filters.':(index+1)+' of '+options.length;
    el('selected').hidden=index<0;
    if(index<0)return;
    const entry=options[index], {tool,steps,findings}=entry;
    select.value=tool.id;
    if(write) {
      const url=new URL(location.href);
      url.searchParams.set('tool',tool.id);url.hash='verification';history.replaceState(history.state,'',url);
    }
    const heading=el('heading'), title=node('div');
    title.append(node('h3',tool.title),node('span',tool.genre+' · '+(guide[tool.id]?.mode||entry.reading?.mode||tool.access)));
    const links=node('div');
    if(tool.access==='browser'){
      const route=catalogueLink(tool,'Open tool');
      if(route.tagName==='A'){route.textContent='Open tool';links.append(route);}
    }
    if(/^https:\/\/github\.com\/jsdyer\/[\w./-]+$/.test(tool.source))links.append(link('Code ↗',tool.source));
    heading.replaceChildren(title,links);
    path.replaceChildren();
    keys.forEach((k,i)=>{
      const b=node('button'), state=steps[k], [icon]=states[state];
      b.type='button'; b.dataset.state=state;b.dataset.stage=k;b.setAttribute('aria-controls','v-detail');
      b.append(node('small','0'+(i+1)),node('strong',stages[k][0]),node('span',icon+' '+resultLabel(k,state)));
      b.onclick=()=>showDetails(entry,k);path.append(b);
    });
    const pane=el('findings');
    pane.replaceChildren();
    if(findings.length){
      const list=node('ul');
      for(const finding of findings)incident(list,finding);
      pane.append(node('h4','Open findings · '+findings.length),list);
    }else pane.append(node('p',data.missing.has(tool.id)?'Awaiting the first matching report.':
      'No open findings in the checks that ran. Select any stage to inspect coverage.'));
    showDetails(entry,previousId===current&&stage?stage:findings[0]?.stage||
      (filter.value==='cleared'&&data.recovered.find(i=>i.tool===current)?.stage)||keys.find(k=>steps[k]==='unknown')||'source');
    previousId=current;
  }
  function render(write=false){
    if(!data||session.signal.aborted)return;
    const include=filters.find(f=>f[0]===filter.value)?.[2]||filters[0][2], q=plain(search.value.trim());
    options=entries.filter(r=>include(r)&&r.query.includes(q));
    select.replaceChildren(...options.map(({tool,findings})=>new Option(tool.title+(findings.length?' · '+findings.length:''),tool.id)));
    select.disabled=!options.length;
    if(!options.some(r=>r.tool.id===current))current=options[0]?.tool.id;
    draw(write);
  }
  function queue() {
    const list=el('queue'); list.replaceChildren();
    const todo=entries.filter(r=>r.findings.length);
    el('queue-count').textContent='All open findings · '+todo.length+' tools';
    for(const {tool,findings} of todo){
      const first=findings[0], b=node('button');b.type='button';
      b.append(node('b',tool.title),node('span',stages[first.stage][0]+' · '+first.detail),node('small',severity[first.tier]));
      b.onclick=()=>{filter.value='all';search.value='';current=tool.id;stage=first.stage;render(true);
        path.querySelector('[aria-pressed=true]').focus();el('heading').scrollIntoView({block:'start'});};
      list.append(b);
    }
  }
  function clock(){
    if(!data||session.signal.aborted)return;
    const status=verificationSummary(data);
    el('health').textContent=[status.label,status.warning,status.note].filter(Boolean).join(' · ');
    el('health').dataset.warning=String(!!status.warning);
  }
  const ticker=setInterval(clock,60000);
  session.signal.addEventListener('abort',()=>clearInterval(ticker),{once:true});
  search.oninput=()=>render(true);filter.onchange=()=>{stage=null;render(true);};
  select.onchange=()=>{current=select.value;draw(true);};
  for(const [id,step] of [['prev',-1],['next',1]])el(id).onclick=()=>{
    current=options[select.selectedIndex+step]?.tool.id;draw(true);
  };
  fetch('./verification-guide.json',{signal:session.signal,credentials:'omit',cache:'no-store',redirect:'error'})
    .then(r=>r.ok?r.json():{}).then(g=>{guide=g;draw();}).catch(()=>{});
  return {choose(id){
    if(!catalog.some(t=>t.id===id))return;
    current=id;stage=null;search.value='';filter.value='all';render();
  },update(next){
    report=next;
    try {data=verificationData(next,catalog);}catch{data=null;}
    notify(data);
    el('board').hidden=!data;
    if(!data){
      el('health').textContent='No matching verification report. Check the monitor run and catalogue version. The other reports remain available.';
      return;
    }
    entries=makeEntries(data,next,catalog);
    const selected=filter.value||'all';
    filter.replaceChildren(...filters.map(([id,label,test])=>new Option(label+' ('+entries.filter(test).length+')',id)));
    filter.value=selected;
    clock();queue();render();
  }};
}
