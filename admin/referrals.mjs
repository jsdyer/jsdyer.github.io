import {sharingList} from './sharing.mjs';

// The original daily counter only includes the site, category and count.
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

export function renderReferrals(root,m,tools) {
  const box=el('section',undefined,'referral-report');
  root.append(box);
  const all=sourceSummary(m);
  const day=el('select'), label=el('label','Filter by date (UTC) ');
  label.append(day);
  day.add(new Option('All selected days',''));
  const dates=new Set(all?.dates.map(d=>d.day));
  for(let t=Date.parse(m.through);t>=Date.parse(m.from)&&dates.size<366;t-=86400000)dates.add(new Date(t).toISOString().slice(0,10));
  for(const date of [...dates].sort().reverse())day.add(new Option(date,date));
  const body=el('div'),list=el('div');
  if(m.days!==1)box.append(label);
  box.append(el('p','Expand a domain for source and landing links. Counter views and Cloudflare estimates can overlap.'),list,body);
  const update=sharingList(list,m,tools);
  let report;
  const info=el('details');
  info.append(el('summary','What can a referrer tell me?'),
    el('p','If someone goes from Google to GitHub to CoolCode, the browser may report github.com. A Google referrer alone can’t tell you if someone clicked a search result.'),
    el('p','The counter groups sitewide pageviews by the previous site. The percentage is its share of external views. Cloudflare separately estimates browser loads by referring site and landing path. Sampling, blocked scripts, automation and refreshes can affect both. A dash means no named data in that series.'),
    el('p','A source needs three reports on a UTC day to appear by name. The Cloudflare sample also shows smaller counts for known public CoolCode project links on GitHub. Only available public paths are shown. We remove queries and may withhold sensitive paths. Facebook often supplies the domain alone. A referring URL can be a feed, and does not establish which post someone clicked.'),
    el('p','AI assistants shows a separate count of opens. It skips owner sign-in browsers, marked browsers, active address rules and detected automation. The referrer and UTM tag can agree or appear separately. A copied link can retain its tag. A referral cannot show what someone asked an assistant.'),
    el('p','AI country and page estimates from Cloudflare can include small sources and your own visits. They overlap the general sample. Earlier country, tool and referrer totals cannot be matched to your settings or to later actions.'),
    el('p','The comparison uses the last three to seven consecutive complete UTC days. New means no named loads in that baseline. A spike needs at least six estimated loads and three times the daily average. Unnamed days count as zero. Missing days break the baseline.'),
    el('p','Links with a # fragment normally show only the landing page. A separate count can identify Postmark Places offices with at least three opens for the same site and record on a UTC day. Older fragments cannot be reconstructed.'),
    el('p','We group sites beyond the first 256 distinct referring sites each day under “Other external sites”.'));
  const experiment=el('a','Test a referral from GitHub');
  experiment.href='https://github.com/jsdyer/jsdyer.github.io/blob/main/docs/referrer-test.md';
  experiment.target='_blank';
  experiment.rel='noopener noreferrer';
  info.append(experiment);
  box.append(info);
  function draw() {
    const v=day.value?sourceSummary(m,day.value):all;
    update(v,report,day.value);
    body.replaceChildren();
    if(!v){
      body.append(el('p','The sitewide counter is unavailable for these dates.'));
      return;
    }
    const {views,measured,totals,other}=v;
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
    if(other)body.append(el('p','Other external sites · '+number(other)+' counter views · '+share(other,totals.external)+' of external views.','referral-note'));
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
  return archive=>{report=archive;draw();};
}
