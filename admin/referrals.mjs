// The owner only receives day, category, reduced public domain and count.
const labels = {
  external:'From other sites', internal:'Within CoolCode', reload:'Refreshes',
  history:'Back or forward', unknown:'Unknown source'
};
const number = n=>n.toLocaleString('en-CA');
const share = (n,d)=> d ? (n/d).toLocaleString('en-CA',{style:'percent',maximumFractionDigits:1}) : '—';
const domainName = /^(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z0-9-]{2,63}$/;

export function sourceSummary(m, selected='') {
  if (!Array.isArray(m.sources)||!Array.isArray(m.daily))return null;
  const dates=new Map(), seen=new Set(), sites=new Map();
  const totals=Object.fromEntries(Object.keys(labels).map(id=>[id,0]));
  let measured=0,views=0,other=0;
  for(const row of m.daily){
    if(!/^\d{4}-\d\d-\d\d$/.test(row?.day)||dates.has(row.day)||
       !Number.isSafeInteger(row.views)||row.views<0)return null;
    dates.set(row.day,{day:row.day,views:row.views,measured:0,...totals});
    if(!selected||selected===row.day)views+=row.views;
  }
  if(selected&&!dates.has(selected))return null;
  for(const r of m.sources){
    const day=dates.get(r?.day);
    if(!day||!Number.isSafeInteger(r.views)||r.views<=0)return null;
    const kind=r.kind==='other'?'external':r.kind;
    if(!Object.hasOwn(totals,kind)||typeof r.domain!=='string'||
       (r.kind==='external'?(r.views<3||r.domain.length>253||!domainName.test(r.domain)):r.domain!==''))return null;
    const key=[r.day,r.kind,r.domain].join('/');
    if(seen.has(key))return null;
    seen.add(key);
    day.measured+=r.views;
    if(day.measured>day.views)return null;
    day[kind]+=r.views;
    if(selected&&selected!==day.day)continue;
    measured+=r.views;
    totals[kind]+=r.views;
    if(r.kind==='external')sites.set(r.domain,(sites.get(r.domain)||0)+r.views);
    if(r.kind==='other')other+=r.views;
  }
  return {measured,views,other,totals,dates:[...dates.values()].sort((a,b)=>b.day.localeCompare(a.day)),
    sites:[...sites].sort(([a,x],[b,y])=>y-x||a.localeCompare(b))};
}

function el(tag,text,cls){
  const e=document.createElement(tag);
  if(text!==undefined)e.textContent=text;
  if(cls)e.className=cls;
  return e;
}

export function renderReferrals(root,m) {
  const box=el('section',undefined,'referral-report');
  box.append(el('h4','Which sites sent traffic to CoolCode?'),
    el('p','A referrer is the previous site reported by the browser. A bot can report a referrer too.'));
  root.append(box);
  if(m.hours){
    box.append(el('p','Choose Today or a range of days. We only count referrers by day (UTC).'));
    return;
  }
  const all=sourceSummary(m);
  if(!all) {
    box.append(el('p','Referrer totals are unavailable for this report. Pageview counts are separate.'));
    return;
  }
  const day=el('select'), label=el('label','Filter by date (UTC) ');
  label.append(day);
  day.add(new Option('All selected days',''));
  for(const row of all.dates)day.add(new Option(row.day+(row.measured?'':' · no data'),row.day));
  const body=el('div');
  body.setAttribute('aria-live','polite');
  if(m.days!==1)box.append(label);
  box.append(body);
  const info=el('details');
  info.append(el('summary','What can a referrer tell me?'),
    el('p','If someone goes from Google to GitHub to CoolCode, the browser may report github.com. A Google referrer alone can’t tell you if someone clicked a search result.'),
    el('p','We keep daily totals for all of CoolCode. We leave out full links, search terms, visitor IDs and which tool opened. Each page load counts once at most. Refreshes and back or forward visits get their own category when the browser identifies them.'),
    el('p','We group sites beyond the first 256 distinct referring sites each day under “Other external sites”.'));
  const experiment=el('a','Test a referral from GitHub');
  experiment.href='https://github.com/jsdyer/jsdyer.github.io/blob/main/docs/referrer-test.md';
  experiment.target='_blank';
  experiment.rel='noopener noreferrer';
  info.append(experiment);
  box.append(info);
  function draw() {
    const v=day.value?sourceSummary(m,day.value):all;
    const {views,measured,totals,sites,other}=v;
    body.replaceChildren();
    if(!views){
      body.append(el('p','No recorded pageviews for these dates.'));
      return;
    }
    const gap=views-measured;
    const coverage=el('div',undefined,'referral-coverage');
    coverage.append(el('strong',number(measured)+' of '+number(views)+' pageviews covered · '+share(measured,views)),
      el('span',number(gap)+' without a source measurement · '+number(totals.unknown)+' measured with an unknown source'));
    if(gap)coverage.append(el('small','Some reports arrive without source data, including reports from older scripts. We leave these out of the breakdown. Neither group proves someone typed the address.'));
    body.append(coverage);
    if(!measured)return;
    body.append(el('h5',number(totals.external)+(totals.external===1?' view':' views')+' from other sites'));
    const rows=other?[...sites,['Other external sites',other]]:sites;
    if(rows.length){
      const list=el('ol',undefined,'referral-list');
      list.setAttribute('aria-label','Referring sites, views and share of views from other sites');
      for(const [domain,count] of rows){
        const row=el('li');
        const bar=el('span',undefined,'referral-bar');
        const fill=el('span');
        fill.style.width=(100*count/totals.external)+'%';
        bar.append(fill);
        bar.setAttribute('aria-hidden','true');
        row.append(el('span',domain),bar,el('strong',number(count)+' · '+share(count,totals.external)));
        list.append(row);
      }
      body.append(list,
        el('p','Each percentage is a share of views from other sites. We only name a site on days it sends at least 3 views (UTC). Smaller daily counts go into “Other external sites”.','referral-note'));
    }else body.append(el('p','No browser reported an outside site for these views.','referral-note'));
    body.append(el('h5','How the '+number(measured)+' measured '+(measured===1?'pageview':'pageviews')+' started'));
    const stack=el('div',undefined,'referral-stack'), key=el('div',undefined,'referral-key');
    stack.setAttribute('aria-hidden','true');
    for(const [kind,label] of Object.entries(labels)){
      const segment=el('span',undefined,'ref-'+kind);
      segment.style.flexGrow=String(totals[kind]);
      stack.append(segment);
      const item=el('div',undefined,'ref-'+kind);
      item.append(el('span',label),el('strong',number(totals[kind])),el('small',share(totals[kind],measured)));
      key.append(item);
    }
    body.append(stack,key,
      el('p','“Unknown source” means the browser gave us no usable site name. A typed address, bookmark, app or privacy setting can all look the same.','referral-note'));
  }
  day.addEventListener('change',draw);
  draw();
}
