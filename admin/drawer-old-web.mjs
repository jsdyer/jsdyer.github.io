// Private, aggregate interaction counts. This reader never sends a pageview or a choice.
import {number} from './drawer-model.mjs';

const experiences=new Map([
  ['explorer','Old Web Explorer'], ['canada','Canada by Year'], ['evening','An Evening Online']
]);
const validDate=s=>typeof s==='string' && /^\d{4}-\d\d-\d\d$/.test(s) &&
  Number.isFinite(Date.parse(s)) && new Date(s).toISOString().slice(0,10)===s;
const qty=(n,term)=>number(n)+' '+term+(n===1?'':'s');
const count=n=>Number.isSafeInteger(n) && n>=0;
const order=(a,b)=>b.value-a.value || a.label.localeCompare(b.label,'en-CA');
const fold=s=>s.trim().normalize('NFD').replace(/\p{M}/gu,'').toLocaleLowerCase('en-CA');
function check(ok) {
  if (!ok) throw Error('The Old Web report did not match the requested period or format. Try refreshing.');
}

export async function oldWebReport(data,days,signal,read=fetch) {
  check(data && [7,30,90,365].includes(days) && data.days===days);
  const {from,through,availableFrom}=data;
  check(validDate(from) && validDate(through) && Date.parse(through)-Date.parse(from)===(days-1)*86400000);
  check(availableFrom===null || (validDate(availableFrom) && availableFrom<=through));
  check(Array.isArray(data.experiences) && Array.isArray(data.years) && Array.isArray(data.cities));
  // Retain only the fields needed for the signed-in tab, including in its short-lived cache.
  const totals=new Map();
  for (const r of data.experiences) {
    check(r && experiences.has(r.id) && !totals.has(r.id) && count(r.opens));
    totals.set(r.id,r.opens);
  }
  const cards=Array.from(experiences,([id,label])=>({id,label,value:totals.get(id)??0})).sort(order);
  function choices(rows,field) {
    const seen=new Set(),out=[];
    for (const r of rows) {
      check(r && experiences.has(r.experience) && count(r.count));
      const id=r[field];
      if (field==='year') check(Number.isInteger(id) && id>=(r.experience==='evening'?1984:1948) && id<=2026);
      else check(r.experience!=='explorer' && typeof id==='string' && /^city[a-z0-9]{3,70}$/.test(id));
      const key=r.experience+'|'+id;
      check(!seen.has(key));
      seen.add(key);
      if (r.count) out.push({experience:r.experience,id,label:String(id),value:r.count});
    }
    return out;
  }
  const years=choices(data.years,'year'),cities=choices(data.cities,'city');
  let missingLabels=false;
  if (cities.length) {
    // This public dictionary has no selection data. Never send a city or owner credentials with this request.
    let labels;
    try {
      const response=await read('/assets/old-web/data/choice-cities.json',{
        credentials:'omit',referrerPolicy:'no-referrer',redirect:'error',cache:'no-cache',
        signal:AbortSignal.any([signal,AbortSignal.timeout(8000)])
      });
      if (response.ok) labels=await response.json();
    } catch {
      signal.throwIfAborted();
    }
    for (const row of cities) {
      const label=labels?.[row.id];
      if (typeof label==='string' && label.trim()) row.label=label;
      else missingLabels=true;
    }
  }
  return {from,through,days,availableFrom,cards,years,cities,missingLabels};
}

// The dimensions are independent. Never infer a popular year in a particular city.
export function choiceRanks(rows,scope='') {
  const totals=new Map();
  for(const {experience,id,label,value} of rows) {
    if (scope && scope!==experience) continue;
    const n=(totals.get(id)?.value||0)+value;
    check(count(n));
    totals.set(id,{label,value:n});
  }
  return Array.from(totals.values()).sort(order);
}

function el(tag,text,cls) {
  const node=document.createElement(tag);
  if (text!==undefined) node.textContent=text;
  if (cls) node.className=cls;
  return node;
}
function button(label,fn) {
  const node=el('button',label);
  node.type='button';
  node.onclick=fn;
  return node;
}
function bar(value,max) {
  const node=el('span','','dd-bar');
  node.style.setProperty('--fill',100*value/Math.max(1,max)+'%');
  node.setAttribute('aria-hidden','true');
  return node;
}
function ranking(title,term,rows,empty='No '+term+' choices recorded.') {
  const card=el('div',undefined,'dd-ow-rank');
  const sum=rows.reduce((n,row)=>n+row.value,0);
  const heading=el('h5',title);
  card.append(heading);
  if (!sum) {
    card.append(el('p',empty,'dd-ow-note'));
    return card;
  }
  const search=el('input');
  search.type='search';
  search.autocomplete='off';
  search.placeholder=term==='year'?'Find a year':'Find a place';
  search.setAttribute('aria-label',search.placeholder);
  const status=el('p',undefined,'dd-ow-note');
  status.setAttribute('role','status');
  const list=el('ol',undefined,'dd-ranks');
  list.setAttribute('aria-label',title);
  const actions=el('div',undefined,'dd-actions');
  const size=8;
  let page=0;
  const prev=button('Previous',()=>draw(page-1)),next=button('Next',()=>draw(page+1));
  actions.setAttribute('role','group');
  actions.setAttribute('aria-label',title+' pages');
  actions.append(prev,next);
  function draw(index=0) {
    page=index;
    const q=fold(search.value);
    const matches=q?rows.filter(r=>fold(r.label).includes(q)):rows;
    const start=index*size,batch=matches.slice(start,start+size);
    const extent=matches.length>size?number(start+1)+'–'+number(start+batch.length)+' of ':'';
    status.textContent=matches.length?extent+qty(matches.length,term)+(q?' matching':''):'No matches.';
    list.start=start+1;
    list.replaceChildren(...batch.map(r=>{
      const line=el('li');
      line.append(el('span',r.label),bar(r.value,rows[0].value),el('strong',number(r.value)));
      return line;
    }));
    actions.hidden=matches.length<=size;
    prev.disabled=page===0;
    next.disabled=start+size>=matches.length;
  }
  search.oninput=()=>draw();
  card.append(el('p',qty(sum,'choice'),'dd-ow-total'),search,status,list,actions);
  draw();
  return card;
}

export function renderOldWeb(model) {
  const panel=el('div',undefined,'dd-paper');
  panel.id='dd-old-web-report';
  panel.append(el('p',model.from+' to '+model.through+' UTC · Today is partial','dd-kicker'),
    el('h4','Which Old Web experiences do people use?'),
    el('p','Each experience counts once per page load when used. Switching experiences adds no pageviews.','dd-ow-note'));
  const {availableFrom}=model;
  const coverage=availableFrom?'Collection started '+availableFrom+' UTC.':'The collection start date is unavailable.';
  panel.append(el('p',coverage+(availableFrom>model.from?' Earlier days have no coverage.':''),'dd-ow-note'));
  const cards=el('div',undefined,'dd-ow-cards');
  cards.setAttribute('role','group');
  cards.setAttribute('aria-label','Filter rankings by experience');
  const heading=el('div',undefined,'dd-row');
  const scope=el('strong');
  scope.setAttribute('role','status');
  const reset=button('Show all',()=>choose(''));
  heading.append(scope,reset);
  const ranks=el('div',undefined,'dd-ow-grid');
  function choose(id) {
    for (const b of cards.children) b.setAttribute('aria-pressed',String(b.dataset.experience===id));
    scope.textContent='Choices · '+(experiences.get(id)||'All experiences');
    reset.disabled=!id;
    const note=id==='explorer'?'The archive search has a year filter. Choose Canada by Year or An Evening Online to see places.':undefined;
    ranks.replaceChildren(ranking('Years','year',choiceRanks(model.years,id)),
      ranking('Cities and communities','place',choiceRanks(model.cities,id),note));
  }
  for(const {id,label,value} of model.cards) {
    const tile=button('',()=>choose(tile.getAttribute('aria-pressed')==='true'?'':id));
    tile.dataset.experience=id;
    tile.append(el('span',label),el('strong',qty(value,'use')),bar(value,model.cards[0].value));
    cards.append(tile);
  }
  panel.append(cards,el('p','Select an experience to filter both rankings. Each year or place counts once per experience on a page.','dd-ow-note'),heading,ranks);
  if(model.missingLabels) panel.append(el('p','Some place names could not be loaded. Their public IDs are shown until you refresh.','dd-ow-note'));
  const details=el('details',undefined,'dd-notes');
  details.append(el('summary','Sources and counting rules'),
    el('p','Deliberate selections and direct links count. Defaults, automatic playback and passive page loads add no choices. One reader can try all three experiences and several years.'),
    el('p','Years and places are separate totals. A place is a selection in the archive. The report collects neither visitor locations nor search text.'),
    el('p','Counts exclude detected automation. This private report uses UTC dates. Earlier activity cannot be reconstructed.'));
  panel.append(details);
  choose('');
  return panel;
}
