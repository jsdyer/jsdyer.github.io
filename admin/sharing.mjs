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
  const origin=el('div'), target=el('div'), amount=el('div');
  if(!record){
    origin.append(route.url?link(route.url,domain):el('span',route.status==='domain'?
      'Domain only':'Source path withheld','sharing-unknown'));
    row.append(origin);
  }
  target.append(route.path?link(route.path):el('span','Landing path withheld','sharing-unknown'));
  amount.append(el('strong',number(route.views)));
  row.append(target,amount);
  const dates=route.days;
  if(dates.length===1)amount.append(el('span',dateText(dates[0])));
  else {
    const fold=el('details'), list=el('div',undefined,'sharing-dates');
    fold.append(el('summary',number(dates.length)+' days'),list);
    for(const day of dates)list.append(el('span',dateText(day)+' · '+number(day.views)));
    amount.append(fold);
  }
  return row;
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

function domainDetails(parent,item,state) {
  const {domain,signals}=item;
  if(signals.length){
    const alerts=el('div',undefined,'sharing-alerts');
    for(const s of signals){
      const note=s.kind==='spike'?'Spike · '+number(s.views)+' estimated loads, up from '+number(s.baseline)+' per day over '+s.days+' days':
        'New · no named loads in the previous '+s.days+' days';
      alerts.append(el('div',dateText(s)+' · '+note));
    }
    parent.append(alerts);
  }
  if(item.routes.length){
    routes(parent,item.routes,domain,false);
    if(item.routes.some(r=>r.status==='domain'))parent.append(el('p',
      '“Domain only” means the browser gave no specific source page. That does not establish a homepage visit.'));
  } else if(state==='ready'){
    parent.append(el('p','No qualifying Cloudflare rows for this site in the selected dates.'));
  } else parent.append(el('p',state==='loading'?'Loading page details…':'Page details are unavailable.'));
  routes(parent,item.records,domain,true);
}

function makeRow(item,total,state,opened) {
  const {domain,views,loads,signals}=item;
  const fold=el('details',undefined,'sharing-site'), summary=el('summary');
  const site=el('span',domain,'sharing-name');
  for(const [kind,label] of [['spike','Spike'],['new','New']]) {
    const flag=signals.find(s=>s.kind===kind);
    if(flag)site.append(el('span',label,'sharing-flag '+kind));
  }
  const detail=el('div',undefined,'sharing-detail');
  const counter=el('span',views?number(views)+' · '+(views/total).toLocaleString('en-CA',{style:'percent',maximumFractionDigits:1}):'—');
  const estimate=el('span',loads?number(loads):'—');
  counter.className='sharing-count';
  estimate.className='sharing-est';
  summary.append(site,counter,estimate);
  summary.setAttribute('aria-label',[domain,...Array.from(site.children,el=>el.textContent),
    views?'Counter views and share '+counter.textContent:'No named counter views',
    loads?number(loads)+' estimated loads':'No named Cloudflare loads'].join(', '));
  if(views)summary.style.setProperty('--bar',100*views/total+'%');
  fold.append(summary,detail);
  function populate(){
    if(fold.open&&!detail.hasChildNodes()) domainDetails(detail,item,state);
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
export function sharingList(root,range) {
  const head=el('div',undefined,'sharing-tools');
  const label=el('label','Find a site, landing page or record');
  const search=el('input');
  search.type='search';
  search.autocomplete='off';
  search.placeholder='Domain, URL or ID';
  search.maxLength=510;
  label.append(search);
  const buttons=el('div',undefined,'sharing-filters'), status=el('p',undefined,'sharing-status');
  const result=el('div',undefined,'sharing-results');
  status.setAttribute('role','status');
  head.append(label,buttons);
  root.append(status,head,result);
  const filters=[
    ['All',()=>true],['Spikes',d=>d.signals.some(s=>s.kind==='spike')],
    ['New',d=>d.signals.some(s=>s.kind==='new')],['Source URLs',d=>d.routes.some(r=>r.url)],
    ['Records',d=>d.records.length>0]
  ];
  const opened=new Set();
  let mode=0,groups=[],total=0,state='loading',limit=20;
  function draw(){
    const term=search.value.toLowerCase().trim().replace(/^https?:\/\/coolcode\.ca\//,'/');
    const matches=groups.filter(d=>!term||d.domain.includes(term)||[...d.routes,...d.records]
      .some(r=>[r.path,r.url].some(s=>s?.toLowerCase().includes(term))));
    const selected=matches.filter(filters[mode][1]);
    for(const [i,button] of [...buttons.children].entries()){
      button.textContent=filters[i][0]+' · '+number(matches.filter(filters[i][1]).length);
      button.setAttribute('aria-pressed',String(i===mode));
    }
    result.replaceChildren();
    if(!selected.length){
      result.append(el('p',groups.length?'No matching domains. Try All or clear the search.':'No named sites in this period.'));
      return;
    }
    const top=el('div',undefined,'sharing-header');
    top.append(el('span','Referring site'),el('span','Counter · share'),el('span','Est. loads'));
    const list=el('ol');
    list.setAttribute('aria-label','Referring sites, counter views, share of external views and estimated loads');
    result.append(top,list);
    for(const item of selected.slice(0,limit)){
      const li=el('li');
      li.append(makeRow(item,total,state,opened));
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
    b.onclick=()=>{mode=i;limit=20;draw();};
    buttons.append(b);
  });
  return (summary,report,selected)=>{
    const days=(report?.days??[]).filter(d=>!selected||d.day===selected);
    groups=groupSharing(summary?.sites??[],days);
    total=summary?.totals.external??0;
    state=report===null?'failed':report?'ready':'loading';
    status.textContent=state==='loading'?'Reading the Cloudflare sharing archive…':state==='failed'?
      'Cloudflare page details are unavailable. Try Refresh referrers.':
      coverage(days,selected,range.from,range.through,report.first);
    draw();
  };
}
