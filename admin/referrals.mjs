// The owner only receives day, category, reduced public domain and count.
const labels = {
  external:'From other sites', internal:'Within CoolCode', reload:'Reloads',
  history:'Back or forward', unknown:'No usable referrer'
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
  box.append(el('h4','Where did pageviews come from?'));
  root.append(box);
  if(m.hours){
    box.append(el('p','Choose Today or a report in days for the source breakdown. Source totals are kept by UTC day only.'));
    return;
  }
  const all=sourceSummary(m);
  if(!all||!all.measured) {
    box.append(el('p',all?'No source measurements yet. Earlier pageviews cannot be attributed retroactively.':'Source totals are unavailable for this report. Pageview counts are separate.'));
    return;
  }
  const day=el('select'), label=el('label','Source breakdown · UTC ');
  label.append(day);
  day.add(new Option('All selected days',''));
  for(const row of all.dates)day.add(new Option(row.day+(row.measured?'':' · no coverage'),row.day));
  const body=el('div');
  body.setAttribute('aria-live','polite');
  box.append(label,body);
  const info=el('details');
  info.append(el('summary','How to interpret the sources'),
    el('p','One load can add one count. The browser reports only the immediately preceding site when available. A visit through Google to GitHub and then here can appear under github.com. A Google domain alone does not prove a search click.'),
    el('p','Email, bookmarks, apps and privacy settings can leave the referrer blank. CoolCode links can hide it too. Reloads and history navigations are separated when the browser identifies them. These figures can include automated loads.'),
    el('p','The browser strips paths, queries and subdomains. A domain appears after three loads on one UTC day. Smaller groups and any domains beyond the daily limit are combined. These totals have no visitor IDs or tool breakdown.'));
  const experiment=el('a','Test a referral from GitHub');
  experiment.href='https://github.com/jsdyer/jsdyer.github.io/blob/main/docs/referrer-test.md';
  experiment.target='_blank';
  experiment.rel='noopener noreferrer';
  box.append(info,experiment);
  function draw() {
    const v=day.value?sourceSummary(m,day.value):all;
    const {views,measured,totals,sites,other}=v;
    body.replaceChildren(el('p',number(measured)+' of '+number(views)+' pageviews covered'+(views?' · '+share(measured,views):'')+'. Unmeasured views are excluded.'));
    if(!measured)return;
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
    body.append(stack,key,el('h5','Referring sites · share of external views'));
    const list=el('ol',undefined,'referral-list');
    const rows=other?[...sites,['Other external sites',other]]:sites;
    if(!rows.length)body.append(el('p','No external referrer was identified.'));
    else{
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
      body.append(list);
    }
  }
  day.addEventListener('change',draw);
  draw();
}
