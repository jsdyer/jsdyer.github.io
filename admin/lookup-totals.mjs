// The historical error log only has success timestamps. All rates use the
// separately counted population, including successes for failure-free routes.
const fmt=n=>n.toLocaleString('en-CA');
const date=stamp=>stamp.slice(0,16).replace('T',' ')+' UTC';
const node=(tag,text)=>{const n=document.createElement(tag);if(text!==undefined)n.textContent=text;return n;};
export function validTotals(rows){
  return Array.isArray(rows)&&rows.length<=6000&&rows.every(r=>r&&typeof r.route==='string'&&/^\/api\/[a-z0-9-]+\/[a-z0-9-]+$/.test(r.route)&&
    typeof r.code==='string'&&[0,1].includes(r.sample)&&Number.isInteger(r.status)&&r.status>=200&&r.status<=599&&
    Number.isSafeInteger(r.hits)&&r.hits>0&&Number.isSafeInteger(r.elapsed_ms)&&r.elapsed_ms>=0&&
    /^\d{4}-\d\d-\d\d$/.test(r.day)&&typeof r.first_at==='string'&&r.first_at.startsWith(r.day+'T')&&Number.isFinite(Date.parse(r.first_at)));
}
export function sumLookups(rows){
  const out={hits:0,ok:0,failed:0,samples:0,elapsed:0,first:null};
  for(const r of rows){
    out.hits+=r.hits;
    if(r.status===200)out.ok+=r.hits;else out.failed+=r.hits;
    if(r.sample)out.samples+=r.hits;
    out.elapsed+=r.elapsed_ms;
    if(!out.first||r.first_at<out.first)out.first=r.first_at;
  }
  return out;
}
const percent=t=>!t.hits?'—':t.ok===0?'0%':t.failed===0?'100%':t.ok/t.hits>0.999?'>99.9%':t.ok/t.hits<0.001?'<0.1%':(100*t.ok/t.hits).toFixed(1)+'%';
const mean=t=>t.hits?fmt(Math.round(t.elapsed/t.hits))+' ms':'—';

export function trafficNote(records,row){
  const subset=records.filter(r=>r.status===row.status&&r.code===row.code);
  const t=sumLookups(subset);
  if(!t.hits||t.hits>row.count)return '';
  return fmt(t.samples)+(t.samples===1?' marked sample · ':' marked samples · ')+fmt(t.hits-t.samples)+' unmarked'+
    (row.count>t.hits?' · '+fmt(row.count-t.hits)+' without a breakdown':'');
}

function trend(records,days,at) {
  const box=node('details');box.append(node('summary','Daily results in UTC'));
  const table=node('table');table.className='lookup-trend';
  const head=table.createTHead().insertRow();
  for(const label of ['Day','Successful','Failed','Mean time'])head.append(node('th',label));
  const body=table.createTBody();
  for(let i=0;i<days;i++){
    const day=new Date(Date.parse(at)-i*86400000).toISOString().slice(0,10);
    const t=sumLookups(records.filter(r=>r.day===day));
    const tr=body.insertRow(),title=node('th',day.slice(5));title.scope='row';tr.append(title);
    if(!t.hits){const empty=tr.insertCell();empty.colSpan=3;empty.textContent='No recorded requests';continue;}
    const rate=tr.insertCell();rate.textContent=percent(t)+' · '+fmt(t.ok)+' of '+fmt(t.hits);
    const bar=node('span');bar.className='rate-bar';bar.setAttribute('aria-hidden','true');
    const fill=node('span');fill.style.width=100*t.ok/t.hits+'%';bar.append(fill);rate.append(bar);
    tr.insertCell().textContent=fmt(t.failed);tr.insertCell().textContent=mean(t);
  }
  box.append(table);
  return box;
}

export function renderTraffic(root,data,title){
  root.replaceChildren();
  const rows=data.daily;
  if(data.daily_truncated){root.append(node('p','Too many daily entries for a complete rate. Choose a shorter period.'));return;}
  if(!validTotals(rows)||!rows.length){
    root.append(node('p','No complete request counts are available for this period. Earlier logs kept only the last success time, so a success rate cannot be calculated.'));
    return;
  }
  const heading=node('h4','Measured requests');
  const filters=node('div');filters.className='stats-toolbar';
  const route=node('select'),source=node('select');
  const routes=Array.from(new Set(rows.map(r=>r.route))).sort();
  route.add(new Option('All measured routes',''));
  for(const path of routes)route.add(new Option(title({route:path})+' · '+path,path));
  for(const [v,name] of [['','All requests'],['1','Marked service samples'],['0','Other requests']])source.add(new Option(name,v));
  for(const [label,field] of [['Request route',route],['Traffic',source]]){
    const l=node('label',label);field.setAttribute('aria-label',label);l.append(field);filters.append(l);
  }
  const result=node('div');result.setAttribute('aria-live','polite');
  const scope=node('p','Rates use counted successes and logged failures only. The traffic filters apply to these measurements only. A successful HTTP response can be cached or contain incomplete data. The mean measures Worker response preparation, excluding delivery to the browser.');
  const origin=node('p','The service monitor marks its samples. Other traffic can include automated requests. The marker identifies a request type only. No search terms or visitor identifiers are recorded here.');
  const help=node('details');help.append(node('summary','What the numbers cover'),scope,origin);
  function render(){
    const records=rows.filter(r=>(!route.value||r.route===route.value)&&(source.value===''||String(r.sample)===source.value));
    const t=sumLookups(records);
    if(!t.hits){result.replaceChildren(node('p','No measured requests match this selection.'));return;}
    const line=node('dl');line.className='lookup-metrics';
    for(const [label,value] of [['Counted requests',fmt(t.hits)],['HTTP success',percent(t)],['Failed',fmt(t.failed)],['Mean time',mean(t)]]){
      const item=node('div');item.append(node('dt',label),node('dd',value));line.append(item);
    }
    result.replaceChildren(line,node('p','Counting for this selection starts at '+date(t.first)+'. '+fmt(t.ok)+' succeeded. '+fmt(t.samples)+' marked service samples and '+fmt(t.hits-t.samples)+' other requests. Earlier failures stay in the log below and do not enter this rate.'),trend(records,data.days,data.generated_at));
  }
  route.addEventListener('change',render);source.addEventListener('change',render);
  root.append(heading,filters,result,help);render();
}
