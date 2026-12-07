import {$,node,link,fold,read} from '/assets/record-ui.mjs';
const reportURL='https://raw.githubusercontent.com/jsdyer/jsdyer.github.io/collector-outcomes-log/collector-outcomes.json';
const labels={attention:'Needs attention',limited:'Limited checks',running:'Running',checked:'Checked',workflow_only:'Workflow only',none:'No matching job'};
let tools=[],jobs=null,limit=15;
const notice=p=>p.unavailable?'Evidence unavailable at the catalogue check':p.notice||'';
const statuses=t=>jobs===null?[]:jobs.get(t.id)?.map(r=>r.status)||['none'];
function card(t){
  const box=node('article'),head=node('h2');
  head.append(link(t.title,t.url));box.append(head,node('p',t.detail));
  if(jobs){
    if(!jobs.has(t.id))box.append(node('small',labels.none));
    for(const r of jobs.get(t.id)||[]){
      const row=node('p',undefined,'job '+r.status);
      row.append(node('strong',labels[r.status]+' · '),document.createTextNode(r.workflow+' · '+(r.reasons||[]).join(' ')));
      if(/^https:\/\/github\.com\/jsdyer\/[\w.-]+\/actions\/workflows\/[\w.-]+$/.test(r.workflow_url))row.append(' ',link('Check runs ↗',r.workflow_url));
      box.append(row);
    }
  }
  const list=node('dl');
  for(const p of t.probes){
    const dt=node('dt'),dd=node('dd');
    dt.append(link(p.label,p.url));
    dd.append(node('strong',String(p.value??'Unknown')+(p.end_value?' – '+p.end_value:'')));
    if(Number.isFinite(p.count))dd.append(node('small',p.count.toLocaleString('en-CA')+' '+p.unit));
    if(notice(p))dd.append(node('small',String(notice(p)),'warning'));
    list.append(dt,dd);
  }
  box.append(list,link('Link to this entry','?tool='+encodeURIComponent(t.id)));
  return box;
}
function render(reset=true){
  if(reset)limit=15;
  const words=fold($('query').value).split(' '),filter=$('filter').value;
  const matches=tools.filter(t=>words.every(w=>t.key.includes(w))&&
    (!filter||(filter==='notes'?t.probes.some(notice):statuses(t).includes(filter))));
  $('status').textContent=matches.length+' of '+tools.length+' tools · '+matches.reduce((n,t)=>n+t.probes.length,0)+' saved fields in this selection. Select a field label to open the evidence file.';
  $('records').replaceChildren(...matches.slice(0,limit).map(card));
  $('more').hidden=matches.length<=limit;
}
async function load(){
  $('load').disabled=true;
  $('checked').textContent='Reading the latest public report…';
  try{
    const report=await read(reportURL),stamp=Date.parse(report.checked_at);
    if(!Number.isFinite(stamp)||!Array.isArray(report.rows)||!report.rows.length)throw Error();
    const next=new Map();
    for(const row of report.rows){
      if(!Object.hasOwn(labels,row.status)||!Array.isArray(row.tool_ids)||!Array.isArray(row.reasons))throw Error();
      for(const id of row.tool_ids){
        if(!next.has(id))next.set(id,[]);
        next.get(id).push(row);
      }
    }
    jobs=next;
    const old=Date.now()-stamp>1000*(report.stale_after_seconds||10800);
    $('checked').textContent='Report observed '+new Date(stamp).toISOString().slice(0,16).replace('T',' ')+' UTC. '+(old?'This report is older than its expected update window. ':'')+'Counts cover listed tools. A tool with multiple jobs can appear in more than one group. Attention flags describe our checks and do not establish a publisher outage.';
    $('totals').replaceChildren();
    const previous=$('filter').value;
    $('filter').options.length=2;
    for(const [key,label] of Object.entries(labels)){
      const n=tools.filter(t=>statuses(t).includes(key)).length;
      $('filter').add(new Option(label+' ('+n+')',key));
      const b=node('button',label+' · '+n);
      b.onclick=()=>{$('filter').value=key;$('query').value='';render();};
      $('totals').append(b);
    }
    $('filter').value=previous;
    render();
  }catch{
    $('checked').textContent='The GitHub report could not be read. Saved catalogue dates remain available.'+(jobs?' The previous job results are still shown.':'');
  }finally{$('load').disabled=false;}
}
read('./registry.json').then(rows=>{
  tools=rows.map(t=>({...t,key:fold([t.id,t.title,t.detail,...t.probes.map(p=>p.label)].join(' '))}));
  const id=new URLSearchParams(location.search).get('tool');
  if(tools.some(t=>t.id===id))$('query').value=tools.find(t=>t.id===id).title;
  $('query').oninput=$('filter').onchange=()=>render();
  $('more').onclick=()=>{limit+=15;render(false);};
  $('load').disabled=false;$('load').onclick=load;
  render();
}).catch(()=>{$('status').textContent='Saved dates are unavailable. Retry or open Updates.';});
