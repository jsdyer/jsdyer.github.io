// A visit has one counter. Group at read time so earlier IDs, stored totals
// and period filters all have the same meaning on both sides of a move.
import {catalogueLink} from './tool-link.mjs';

export function families(tools) {
  const map = new Map();
  for (const {id,parent} of tools.values()) {
    // Community Directory is measured as a site page, separately from tools.
    if (!parent || parent === id || !tools.has(parent)) continue;
    if (!map.has(parent)) map.set(parent,[parent]);
    map.get(parent).push(id);
  }
  return map;
}

// The repository comparison uses the same parent as the product ranking.
// Selecting a section explicitly still shows that section's own traffic.
export function comparisonViews(id, catalog, rows) {
  const tools=new Map(catalog.map(tool=>[tool.id,tool]));
  const ids=families(tools).get(id) ?? [id];
  const views=new Map(rows.map(r=>[r.tool,r.views]));
  return {total:ids.reduce((n,key)=>n+(views.get(key)||0),0),main:views.get(id)||0,count:ids.length};
}

export function sectionTitle(tool, tools) {
  const owner=tools.get(tool.parent);
  if (!owner) return tool.title;
  const suffix=' · '+owner.title;
  return tool.title.endsWith(suffix) ? tool.title.slice(0,-suffix.length) : tool.title;
}

export function productRows(rows, tools, key, combine) {
  const byId=new Map(rows.map(row=>[row[key],row]));
  for(const [parent,ids] of families(tools)){
    const members=ids.map(id=>byId.get(id)).filter(Boolean);
    if(!members.length)continue;
    const sections=ids.map(id=>({
      id, name:id===parent?'Main section':sectionTitle(tools.get(id),tools),
      row:byId.get(id)
    }));
    const meta=tools.get(parent);
    const product={...combine(members),[key]:parent,title:meta.title,sections};
    for(const id of ids)byId.delete(id);
    byId.set(parent,product);
  }
  return [...byId.values()];
}

export function matchesName(row, query) {
  return !query || [row.title,row.id||row.tool,...(row.sections||[]).flatMap(s=>[s.id,s.name])]
    .some(text=>text?.toLocaleLowerCase('en-CA').includes(query));
}

export const sum=(rows,key)=>rows.reduce((total,row)=>total+(row[key]??0),0);

// A section without opens can still have an action in this time window.
export function addActions(rows) {
  const covered=rows.filter(r=>r.actionSignals!=null);
  if (!covered.length) return {};
  const active=covered.filter(r=>r.actionSignals>0);
  const out={actionOpens:sum(covered,'actionOpens'),actionSignals:sum(covered,'actionSignals'),
    actionIps:active.length===1?active[0].actionIps:active.length?null:covered[0].actionIps};
  if(covered.some(r=>r.weekCovered!==undefined))out.weekCovered=sum(covered,'weekCovered');
  return out;
}
export function addReview(active) {
  if(!active.length || active.some(r=>r.kept==null))return {};
  return {held:sum(active,'held'),kept:sum(active,'kept'),
    keptIps:active.length===1?active[0].keptIps:null,
    keptActionIps:active.length===1?active[0].keptActionIps:null};
}

// Combine only minute series whose coverage has already been validated.
export function mergeMinutes(series) {
  const minutes={};
  for(const values of series)for(const [k,v] of Object.entries(values))minutes[k]=(minutes[k]||0)+v;
  return minutes;
}

// Daily peaks, active date counts and address estimates cannot be added.
export function combineTraffic(rows, metrics, minutePulse) {
  const active=rows.filter(r=>r.views);
  const first=active[0]||rows[0], multiple=active.length>1;
  const views=sum(rows,'views');
  const out={...first,views,measured:sum(rows,'measured'),subject:rows[0].subject,
    inputs:rows.some(r=>r.inputs!=null)?sum(rows,'inputs'):null,
    ...addActions(rows)};
  if(rows.some(r=>r!==first && r.actionSignals>0))out.keptActionIps=null;
  if(!multiple)return out;
  Object.assign(out,{estimate:null,perIp:null,overlap:undefined,peak:null,outsidePeak:null,
    pulse:null,minutes:undefined,activeMinutes:null,minutePeak:null,fiveViews:null,outsideFive:null,
    held:null,kept:null,keptIps:null,keptActionIps:null,...addReview(active)});
  const paired=active.every(r=>r.delta!=null);
  for(const key of ['earlier','later','delta'])out[key]=paired?sum(active,key):null;
  if(active.every(r=>r.pulse && r.minutes)){
    const minutes=mergeMinutes(active.map(r=>r.minutes));
    const pulse=minutePulse(minutes,views,metrics);
    if(pulse) Object.assign(out,{minutes,pulse,activeMinutes:pulse.active,
      peak:Math.max(...Object.values(minutes)),fiveViews:pulse.five,
      outsidePeak:pulse.covered>5 && pulse.five!=null ? views-pulse.five:null});
  }
  return out;
}

export function combineEvidence(rows,selected='opens') {
  if(rows.length===1)return {...rows[0]};
  const active=rows.filter(r=>r.opens);
  const result={detail:rows.every(r=>r.detail),signals:rows.flatMap(r=>r.signals),
    activeDays:active.length>1?null:active[0]?.activeDays??0,
    outsidePeak:active.length===1?active[0].outsidePeak:null,
    ...addActions(rows),...addReview(active)};
  for(const k of ['recorded','screened','flagged','known','opens','reloads','interactions'])result[k]=sum(rows,k);
  result.clear=result.screened?result.screened-result.flagged:null;
  // Coverage counts views. IP estimates are distinct within just one
  // section and follow the selected filter, independently of opens.
  const viewed=rows.filter(r=>r[selected]>0);
  const covered=sum(viewed,'viewCovered');
  if(covered){
    result.viewCovered=covered;
    result.viewIps=viewed.length===1?viewed[0].viewIps:null;
  }
  if(rows.some(r=>r!==active[0] && r.actionSignals>0))result.keptActionIps=null;
  if(active.length===1)for(const k of ['activeMinutes','minutePeak','fiveViews','outsideFive'])result[k]=active[0][k];
  return result;
}

export const sectionNote='Tool totals include all their sections, including earlier traffic under the original names. Switch to sections for individual counts. Unique IP estimates and peak periods stay separate when they cannot be combined.';

export function breakdown(row,tools,key,unit) {
  const box=document.createElement('details'),summary=document.createElement('summary');
  box.className='tool-sections';
  summary.textContent=row.sections.length+' sections';
  summary.setAttribute('aria-label',row.title+' · '+summary.textContent);
  box.append(summary);
  const list=document.createElement('ul');
  for(const s of row.sections){
    const li=document.createElement('li'),meta=tools.get(s.id);
    const value=s.row ? s.row[key] : 0;
    // The product name immediately above already links to its main page.
    const label=s.id===(row.id||row.tool)?s.name:catalogueLink({...meta,title:s.name},s.name);
    const count=document.createElement('strong');
    count.textContent=value==null?'—':value.toLocaleString('en-CA');
    count.title=unit;
    li.append(label,' ',count);
    list.append(li);
  }
  box.append(list);
  return box;
}

// Use the same identities for concentration charts and subject leaders.
export function productViews(catalog, views) {
  const tools=new Map(catalog.map(t=>[t.id,t]));
  const values=new Map(views);
  for(const [parent,ids] of families(tools)){
    values.set(parent,ids.reduce((n,id)=>n+(values.get(id)||0),0));
    for(const id of ids.slice(1)){tools.delete(id);values.delete(id);}
  }
  return {tools:[...tools.values()],values};
}
