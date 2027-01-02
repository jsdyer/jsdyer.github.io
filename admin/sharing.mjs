import {providers} from './ai-referrals.mjs';
import {catalogueLink} from './tool-link.mjs';
import {groupSharing,publicLink} from './sharing-model.mjs';

const number=n=>n.toLocaleString('en-CA',{maximumFractionDigits:1});
function el(tag,text,cls) {
  const e=document.createElement(tag);
  if(text!==undefined)e.textContent=text;
  if(cls)e.className=cls;
  return e;
}
function link(value,domain) {
  const href=publicLink(value,domain);
  if(!href)return el('span','Path withheld');
  const a=el('a',value);
  a.href=href;
  a.setAttribute('aria-label',(domain?'Referring URL ':'Landed on ')+value);
  a.target='_blank';
  a.rel='noopener noreferrer';
  a.referrerPolicy='no-referrer';
  return a;
}
const dateText=r=>r.day+(r.partial?' · partial':'');

function routeItem(route,domain,record) {
  const row=el('div',undefined,'sharing-route');
  const origin=el('div'), target=el('div');
  if(!record){
    origin.append(route.url?link(route.url,domain):el('span',route.status==='domain'?
      'Domain only':'Source path withheld','sharing-unknown'));
    row.append(origin);
  }
  target.append(route.path?link(route.path):el('span','Landing path withheld','sharing-unknown'));
  row.append(target,amounts(route));
  return row;
}
function amounts(route,unit) {
  const amount=el('div');
  if(unit)amount.dataset.unit=unit;
  amount.append(el('strong',number(route.views)));
  const dates=route.days;
  if(dates.length===1)amount.append(el('span',dateText(dates[0])));
  else {
    const fold=el('details'), list=el('div',undefined,'sharing-dates');
    fold.append(el('summary',number(dates.length)+' days'),list);
    for(const day of dates)list.append(el('span',dateText(day)+' · '+number(day.views)));
    amount.append(fold);
  }
  return amount;
}

function routes(parent,rows,domain,record) {
  if(!rows.length)return;
  if(record){
    parent.append(el('h5','Record opens'),
      el('p','Separate count of #office links with at least three opens from this domain to the same office in a UTC day. These opens can overlap Cloudflare estimates.'));
  }
  const group=el('div',undefined,record?'sharing-routes sharing-records':'sharing-routes');
  const head=el('div',undefined,'sharing-route sharing-head');
  if(!record)head.append(el('span','Referring URL'));
  head.append(el('span',record?'Record opened':'Landed on'),el('span',record?'Opens · UTC':'Est. loads · UTC'));
  group.append(head);
  let limit=0;
  const more=el('button','Show more');
  more.type='button';
  function append(){
    for(const row of rows.slice(limit,limit+12))group.append(routeItem(row,domain,record));
    limit+=12;
    more.hidden=limit>=rows.length;
    if(!more.hidden)more.textContent='Show more '+(record?'records':'pages')+' · '+number(rows.length-limit)+' left';
  }
  more.onclick=append;
  append();
  parent.append(group,more);
}

// An assistant can have a source tag with no referring page, or an archived
// source with no recorded action coverage. Each column keeps its own unit.
const countries=Intl.DisplayNames&&new Intl.DisplayNames('en-CA',{type:'region'});
const country=code=>code==='XX'?'Unknown':countries?.of(code)||code;
const conversion=a=>a.eligible?number(a.actions)+' of '+number(a.eligible)+' · '+
  number(a.actions*100/a.eligible)+'%':'No eligible opens';
function placeRows(parent,places,sample){
  const box=el('div',undefined,'share-places');
  const head=el('div',undefined,'share-pair share-labels');
  head.append(el('span','Country'),el('span','Landing page'),el('span',sample?'Est. loads':'Opens'));
  box.append(head);
  const more=el('button','More countries and pages');
  more.type='button';
  let offset=0;
  const append=()=>{
    for(const place of places.slice(offset,offset+8)){
      const row=el('div',undefined,'share-pair');
      row.append(el('span',country(place.country)),
        place.path?link(place.path):el('span','Path withheld','sharing-unknown'),
        amounts(place,sample?'Est. loads':'Opens'));
      box.append(row);
    }
    offset+=8;
    more.hidden=offset>=places.length;
  };
  more.onclick=append;
  append();
  parent.append(box,more);
}

function assistantDetails(parent,ai,tools,availability){
  const {opens,views,service}=ai;
  const box=el('div',undefined,'share-ai');
  box.append(el('h5',providers[service]+' · Your traffic excluded'));
  if(opens){
    const stats=el('div',undefined,'share-signals');
    for(const [name,n] of [['Opens',opens],['Referrer only',ai.ref],['UTM only',ai.tag],['Both',ai.both]]){
      const field=el('div');
      field.append(el('strong',number(n)),el('span',name));
      stats.append(field);
    }
    box.append(stats);
    box.append(el('p','Each open counts once. A copied link can keep its UTM tag.'));
    const heading=el('div',undefined,'share-tool share-labels');
    heading.append(el('span','Tool'),el('span','Opens'),el('span','First actions / eligible'));
    const list=el('div',undefined,'share-tools');
    for(const tool of ai.tools){
      const row=el('div',undefined,'share-tool');
      const label=el('span');
      label.append(catalogueLink(tools?.get(tool.id),tool.id==='site'?'Site pages':tool.id));
      row.append(label,el('span',number(tool.opens)),el('span',conversion(tool)));
      list.append(row);
    }
    box.append(heading,list,el('p','First meaningful action within 30 minutes · '+conversion(ai)+
      '. Only opens with measurable tool controls qualify. A page can answer a question without a click.'));
    box.append(el('h5','Where did people land?'));
    placeRows(box,ai.landings,false);
  }else box.append(el('p',availability));
  if(views){
    const archive=el('details',undefined,'share-sample');
    archive.open=!opens;
    archive.append(el('summary','Cloudflare sample · '+number(views)+' estimated '+(views===1?'load':'loads')),
      el('p','Includes possible owner traffic. These referrer estimates can overlap both the general sample and the opens above. They can include small sources. Earlier actions and owner exclusions cannot be reconstructed.'));
    placeRows(archive,ai.sample,true);
    box.append(archive);
  }
  parent.append(box);
}

function aiCoverage(report,days,selected,range){
  const first=selected||range.from, last=selected||range.through;
  const n=Math.round((Date.parse(last)-Date.parse(first))/86400000)+1;
  const sampled=days.filter(d=>Array.isArray(d.aiSample));
  const partial=sampled.filter(d=>d.samplePartial).length;
  const current=report?.aiFirst;
  const missing=report?.aiUnavailable?'Some AI data is unavailable. Try Refresh referrers.':
    !current?'Waiting for the first AI open with owner filtering.':
    current>last?'First recorded open '+current+' UTC.':'No matching opens after owner filtering.';
  const until=sampled[0]?.aiSampleUntil;
  const cutoff=until&&Date.parse(until)<Date.parse(sampled[0].day)+86400000?
    ' · through '+new Date(until).toISOString().slice(0,16).replace('T',' ')+' UTC':'';
  const sample='Cloudflare AI sample · '+sampled.length+' of '+n+' UTC dates'+
    (partial?' · '+partial+' partial':'')+cutoff+'.';
  const note=report?.aiUnavailable||!current||current>last?missing:'First recorded open '+current+' UTC. The first day can be partial.';
  return {missing,sample,note,started:!!current&&current<=last&&!report?.aiUnavailable};
}

function aiOverview(groups,coverage,searching){
  const box=el('div',undefined,'share-overview');
  const counts=groups.reduce((total,{ai})=>{
    for(const key of ['opens','actions','eligible','views'])total[key]+=ai[key];
    return total;
  },{opens:0,actions:0,eligible:0,views:0});
  if(searching)box.append(el('p','Showing totals for matching assistants across all their pages and countries.'));
  if(coverage.started||counts.opens)box.append(
    el('strong',number(counts.opens)+(counts.opens===1?' open':' opens')+' · Your traffic excluded'),
    el('div','First meaningful actions · '+conversion(counts)));
  else box.append(el('strong','Owner-filtered opens unavailable for these dates'));
  box.append(el('p',coverage.note+' We skip browsers used for Admin sign-in, marked browsers, active address rules and detected automation.'));
  if(counts.views)box.append(el('div',number(counts.views)+' estimated '+(counts.views===1?'load':'loads')+
    ' including possible owner traffic','share-sample-count'));
  box.append(el('p',coverage.sample+' Opens and estimated loads can overlap.'));
  return box;
}

function domainDetails(parent,item,state,tools,availability) {
  const {domain,signals}=item;
  if(signals.length){
    const alerts=el('div',undefined,'sharing-alerts');
    if(item.ai)alerts.append(el('div','General domain sample · may include your visits'));
    for(const s of signals){
      const note=s.kind==='spike'?'Spike · '+number(s.views)+' estimated loads, up from '+number(s.baseline)+' per day over '+s.days+' days':
        'New · no named loads in the previous '+s.days+' days';
      alerts.append(el('div',dateText(s)+' · '+note));
    }
    parent.append(alerts);
  }
  if(item.ai&&state==='ready'){
    assistantDetails(parent,item.ai,tools,availability);
    if(item.routes.length)parent.append(el('h5','General domain sample · can include your visits'));
  }
  if(item.routes.length){
    routes(parent,item.routes,domain,false);
    if(item.routes.some(r=>r.status==='domain'))parent.append(el('p',
      '“Domain only” means the browser gave no specific source page. That does not establish a homepage visit.'));
  } else if(state==='ready'){
    if(!item.ai)parent.append(el('p','No qualifying Cloudflare rows for this site in the selected dates.'));
  } else parent.append(el('p',state==='loading'?'Loading page details…':'Page details are unavailable.'));
  routes(parent,item.records,domain,true);
}

function makeRow(item,total,state,opened,tools,aiMode,availability) {
  const {domain,views,loads,signals}=item;
  const fold=el('details',undefined,'sharing-site'), summary=el('summary');
  const site=el('span',domain,'sharing-name');
  for(const [kind,label] of [['spike','Spike'],['new','New']]) {
    const flag=signals.find(s=>s.kind===kind);
    if(flag)site.append(el('span',label,'sharing-flag '+kind));
  }
  if(item.ai){
    const suffix=aiMode?providers[item.ai.service]:item.ai.opens?
      number(item.ai.opens)+(item.ai.opens===1?' AI open':' AI opens')+' excluding yours':'AI';
    site.append(el('span',suffix,'sharing-flag assistant'));
  }
  const detail=el('div',undefined,'sharing-detail');
  const counter=el('span',views?number(views)+' · '+(views/total).toLocaleString('en-CA',{style:'percent',maximumFractionDigits:1}):'—');
  const estimate=el('span',loads?number(loads):'—');
  counter.className='sharing-count';
  estimate.className='sharing-est';
  if(aiMode){
    counter.textContent=item.ai.opens?number(item.ai.opens):'—';
    estimate.textContent=item.ai.views?number(item.ai.views):'—';
  }
  summary.append(site,counter,estimate);
  summary.setAttribute('aria-label',[domain,...Array.from(site.children,el=>el.textContent),
    aiMode?'AI opens excluding yours '+counter.textContent:views?'Counter views and share '+counter.textContent:'No named counter views',
    aiMode?'Cloudflare sample including yours '+estimate.textContent:loads?number(loads)+' estimated loads':'No named Cloudflare loads'].join(', '));
  if(views&&!aiMode)summary.style.setProperty('--bar',100*views/total+'%');
  fold.append(summary,detail);
  function populate(){
    if(fold.open&&!detail.hasChildNodes()) domainDetails(detail,item,state,tools,availability);
  }
  fold.ontoggle=()=>{
    if(fold.open)opened.add(domain);
    else opened.delete(domain);
    populate();
  };
  if(opened.has(domain)) { fold.open=true; populate(); }
  return fold;
}

function coverage(days,selected,start,end,first) {
  days=days.filter(d=>!d.missing);
  const dates=selected?1:Math.round((Date.parse(end)-Date.parse(start))/86400000)+1;
  const ago=selected||start, through=selected||end;
  if(!days.length)return first && first>through?'Sharing archive begins '+first+' UTC.':
    'No Cloudflare snapshots for these dates. Missing days are unknown.';
  let total=0,other=0,partial=0;
  for(const d of days) { total+=d.total;other+=d.other;partial+=Number(d.partial); }
  const missing=dates-days.length;
  const endDay=days[0];
  const cutoff=new Date(Date.parse(endDay.until)).toISOString().slice(11,16);
  const span=(days.length===1?'':days.at(-1).day+' to ')+endDay.day+
    (Date.parse(endDay.until)<Date.parse(endDay.day)+86400000?' '+cutoff:'');
  return number(total)+' estimated external loads · '+span+' UTC'+(partial?' · '+partial+' partial':'')+
    (missing?' · '+number(missing)+(missing===1?' day':' days')+' unavailable':'')+
    (other?' · '+number(other)+' grouped under smaller sources':'')+
    (first && first>ago?' · Archive starts '+first:'');
}

// There is only one domain list. The existing percentage always uses the
// counter's external total, even when a domain appears only in the sample.
export function sharingList(root,range,tools) {
  const head=el('div',undefined,'sharing-tools');
  const label=el('label','Find a site, landing page or record');
  const search=el('input');
  search.type='search';
  search.autocomplete='off';
  search.placeholder='Domain, URL, record ID or AI country';
  search.maxLength=510;
  label.append(search);
  const buttons=el('div',undefined,'sharing-filters'), status=el('p',undefined,'sharing-status');
  const result=el('div',undefined,'sharing-results');
  status.setAttribute('role','status');
  head.append(label,buttons);
  root.append(status,head,result);
  const panel=root.closest('.source-window');
  const aiFilter=['AI assistants',d=>!!d.ai];
  const filters=[
    ['All',()=>true],aiFilter,['Spikes',d=>d.signals.some(s=>s.kind==='spike')],
    ['New',d=>d.signals.some(s=>s.kind==='new')],['Source URLs',d=>d.routes.some(r=>r.url)],
    ['Records',d=>d.records.length>0]
  ];
  const opened=new Set();
  let mode=panel?.dataset.ai==='1'?filters.indexOf(aiFilter):0,groups=[],total=0,state='loading',limit=20;
  let aiWindow={};
  function draw(){
    const term=search.value.toLowerCase().trim().replace(/^https?:\/\/coolcode\.ca\//,'/');
    const aiMode=filters[mode]===aiFilter;
    status.hidden=aiMode&&state==='ready';
    const aiMatch=ai=>ai&&(
      providers[ai.service].toLowerCase().includes(term)||ai.service.includes(term)||
      ai.tools.some(t=>t.id.includes(term)||tools?.get(t.id)?.title?.toLowerCase().includes(term))||
      [...ai.landings,...ai.sample].some(r=>country(r.country).toLowerCase().includes(term)||
        r.country.toLowerCase()===term||r.path.toLowerCase().includes(term)));
    const matches=groups.filter(d=>!term||d.domain.includes(term)||aiMatch(d.ai)||[...d.routes,...d.records]
      .some(r=>[r.path,r.url].some(s=>s?.toLowerCase().includes(term))));
    const selected=matches.filter(filters[mode][1]);
    for(const [i,button] of [...buttons.children].entries()){
      button.textContent=filters[i][0]+' · '+number(matches.filter(filters[i][1]).length);
      button.setAttribute('aria-pressed',String(i===mode));
    }
    result.classList.toggle('share-ai-mode',aiMode);
    result.replaceChildren();
    if(aiMode&&state==='ready'){
      selected.sort((a,b)=>b.ai.opens-a.ai.opens||b.ai.views-a.ai.views);
      result.append(aiOverview(selected,aiWindow,!!term));
    }
    if(!selected.length){
      result.append(el('p',groups.length?'No matching domains. Try All or clear the search.':'No named sites in this period.'));
      return;
    }
    const top=el('div',undefined,'sharing-header');
    if(aiMode)top.append(el('span','AI assistant'),el('span','Opens excluding yours'),el('span','Sample incl. yours'));
    else top.append(el('span','Referring site'),el('span','Counter · share'),el('span','Est. loads'));
    const list=el('ol');
    list.setAttribute('aria-label',aiMode?'AI assistants, opens excluding yours and estimated loads including yours':'Referring sites, counter views, share of external views and estimated loads');
    result.append(top,list);
    for(const item of selected.slice(0,limit)){
      const li=el('li');
      li.append(makeRow(item,total,state,opened,tools,aiMode,aiWindow.missing));
      list.append(li);
    }
    if(selected.length>limit){
      const more=el('button','More domains · '+number(selected.length-limit)+' left');
      more.type='button';
      more.onclick=()=>{
        const prior=limit;
        limit+=20;
        draw();
        result.querySelectorAll('.sharing-site > summary')[prior]?.focus();
      };
      result.append(more);
    }
  }
  search.oninput=()=>{limit=20;draw();};
  filters.forEach((_,i)=>{
    const b=el('button');
    b.type='button';
    if(filters[i]===aiFilter)b.dataset.ai='1';
    b.onclick=()=>{
      mode=i;
      if(panel)panel.dataset.ai=filters[i]===aiFilter?'1':'0';
      limit=20;
      draw();
    };
    buttons.append(b);
  });
  return (summary,report,selected)=>{
    const days=(report?.days??[]).filter(d=>!selected||d.day===selected);
    aiWindow=aiCoverage(report,days,selected,range);
    groups=groupSharing(summary?.sites??[],days);
    total=summary?.totals.external??0;
    state=report===null?'failed':report?'ready':'loading';
    status.textContent=state==='loading'?'Reading the Cloudflare sharing archive…':state==='failed'?
      'Cloudflare page details are unavailable. Try Refresh referrers.':
      coverage(days,selected,range.from,range.through,report.first);
    draw();
  };
}
