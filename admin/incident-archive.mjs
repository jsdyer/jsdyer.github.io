// Private, aggregate reports. Keep the selected incident in this tab only.
// Sitewide context and per-incident numbers have independent coverage.
import {crawlerReport,renderCrawlerRows} from './agent-report.mjs';
const n = value => value.toLocaleString('en-CA');
const units = (value, word) => n(value)+' '+word+(value===1?'':'s');
const stamp = minute => new Date(minute*60000).toISOString().slice(0,16).replace('T',' ');
const count = value => Number.isSafeInteger(value) && value >= 0;
const time = minute => count(minute) && minute < 4_000_000_000;
const total = rows => rows.reduce((v,r)=>v+r.views,0);
const signals = ['measured','checked','verified','declared','automated'];
const labels = {
  agents:'User agents', reasons:'Automation signals', browsers:'Browser families',
  networks:'Networks (ASN)', navigation:'How pages opened', tools:'Tools', errors:'Unusual requests across the site',
  checks:'Crawler network checks'
};
const dimensions = Object.keys(labels);
const title = (tool,tools) => tool==='*'?'Across tools':tool==='!'?'Unusual requests':
  tool==='site'?'Site pages':tools.get(tool)?.title || tool;
const validCounts = r => count(r?.views) && count(r.screened) && count(r.flagged) &&
  r.flagged<=r.screened && r.screened<=r.views && (r.estimate==null || count(r.estimate));
function validItem(item) {
  return validCounts(item) && typeof item.id==='string' && !!item.id && typeof item.tool==='string' &&
    time(item.first) && time(item.last) && item.first<=item.last && item.last-item.first<60 &&
    count(item.peak) && count(item.unusual);
}

// Silent minutes stay on the time axis. Never fill a missing IP estimate
// with a zero or add estimates from individual minutes to get a total.
export function incidentMinutes({item,minutes}={}) {
  if (!validItem(item) || !Array.isArray(minutes) || !minutes.length) return null;
  const byTime = new Map();
  for (const entry of minutes) {
    // Older snapshots have no check series. Missing checks are never inferred
    // from the software names or Cloudflare's independent sitewide totals.
    const r=entry?.checks===undefined?{...entry,checks:[]}:entry;
    if (!validCounts(r) || !time(r.minute) || r.minute<item.first || r.minute>item.last ||
        byTime.has(r.minute) || !count(r.allTools) ||
        (r.interactions!=null && !count(r.interactions)) ||
        !signals.every(key=>count(r.signals?.[key])) ||
        !dimensions.every(key=>Array.isArray(r[key]) && r[key].every(x=>typeof x?.label==='string' &&
          !!x.label && x.label.length<=160 && count(x.views) && x.views>0))) return null;
    if (total(r.checks)>r.views || !incidentChecks(r.checks))return null;
    byTime.set(r.minute,r);
  }
  const sum = key => minutes.reduce((v,r)=>v+r[key],0);
  if (!count(minutes.reduce((v,r)=>v+(r.interactions??0),0)))return null;
  if (sum('views')!==item.views || sum('screened')!==item.screened || sum('flagged')!==item.flagged ||
      minutes.reduce((v,r)=>v+total(r.errors),0)!==item.unusual) return null;
  return Array.from({length:item.last-item.first+1},(_,i)=>{
    const minute = item.first+i;
    return byTime.get(minute) || {minute,views:0,screened:0,flagged:0,estimate:null,allTools:0,
      signals:Object.fromEntries(signals.map(key=>[key,0])),
      ...Object.fromEntries(dimensions.map(key=>[key,[]]))};
  });
}

// Interactions belong to the minute of the press, independently of opens.
// An absent minute or a historical record is not a measured zero.
export function incidentInteractions(item,rows) {
  if (item.tool==='!' || item.tool==='site')return null;
  const measured=rows.filter(r=>count(r.interactions));
  if (!measured.length)return null;
  const presses=measured.reduce((sum,r)=>sum+r.interactions,0);
  return units(presses,'first interaction')+(item.tool==='*'?' across eligible tools':' on this tool')+
    '. Interaction counts cover '+n(measured.length)+' of '+units(rows.length,'minute')+'. '+
    'A press anywhere on the page counts, even the start of a swipe or pressing Tab. Opens and first presses can fall in different minutes. '+
    'The two totals are recorded separately. Even equal totals cannot prove every open led to a press or that a person made it.';
}

export function incidentGroups(rows,key) {
  const sums = new Map();
  for (const r of rows) for (const {label,views} of r[key]??[]) sums.set(label,(sums.get(label)||0)+views);
  return Array.from(sums,([label,views])=>({label,views})).sort((a,b)=>b.views-a.views || a.label.localeCompare(b.label));
}

export function incidentChecks(groups) {
  if (!Array.isArray(groups)) return null;
  const rows=[];
  let pooled=0;
  for (const entry of groups) {
    if (typeof entry?.label!=='string') return null;
    const {label,views}=entry;
    if (label==='Others combined') {
      if (pooled || !count(views) || !views)return null;
      pooled=views;
      continue;
    }
    const parts=label.split(' · ');
    if (parts.length!==2)return null;
    rows.push({family:parts[0],status:parts[1],views});
  }
  const report=crawlerReport(rows);
  return report?{...report,pooled}:null;
}

// Export only named aggregate columns, never the server object. Label counts
// are independent lists. Do not invent a browser-to-network relationship.
function csvCell(value) {
  if (typeof value==='number') return String(value);
  let s = String(value??'').replace(/[\p{Cc}\p{Zl}\p{Zp}]/gu,' ');
  if (/^[\s\p{Cf}]*[=+@-]/u.test(s.normalize('NFKC'))) s="'"+s;
  return '"'+s.replaceAll('"','""')+'"';
}
export function incidentCsv(item,rows) {
  const data = [['Scope','Minute UTC','Views','Screened','Flagged','Estimated IPs this minute',
    'All tool views','All tools measured','All tools checked by Cloudflare','All tools verified bots',
    'All tools declared crawlers or previews','All tools other automation',...Object.values(labels),'First interactions']];
  for (const row of rows) {
    data.push([item.tool,stamp(row.minute),row.views,row.screened,row.screened?row.flagged:null,row.estimate,
      row.allTools,...signals.map(key=>row.signals[key]),
      ...dimensions.map(key=>(row[key]??[]).map(r=>r.label+' ('+r.views+')').join(' | ')),
      count(row.interactions)?row.interactions:null]);
  }
  return data.map(line=>line.map(csvCell).join(',')).join('\r\n')+'\r\n';
}
function download(item,rows) {
  const file = new Blob(['\uFEFF',incidentCsv(item,rows)],{type:'text/csv;charset=utf-8'});
  const link = el('a');
  link.download='coolcode-incident-'+item.first+'-'+item.tool.replace(/[^a-z0-9_-]/gi,'group')+'.csv';
  link.href=URL.createObjectURL(file);
  try { link.click(); } finally { setTimeout(()=>URL.revokeObjectURL(link.href),1000); }
}

function el(tag,text,cls) {
  const node=document.createElement(tag);
  if (cls) node.className=cls;
  if (text!==undefined) node.textContent=text;
  return node;
}
function button(text,run) {
  const node=el('button',text);
  node.type='button';
  node.onclick=run;
  return node;
}
function choice(parent,label,options) {
  const field=el('label',label);
  const input=el('select');
  for (const [key,name] of options) input.add(new Option(name,key));
  field.append(input);
  parent.append(field);
  return input;
}
const reason = value => value==='clear'?'No automation signal':value;
function explain(key,value,tools) {
  if (key==='tools') return title(value,tools);
  if (key==='reasons') return reason(value);
  if (key==='navigation') return ({navigate:'Page opened',history:'Back or forward',reload:'Refresh',unknown:'Unknown'})[value] || value;
  return value;
}

function context(rows) {
  const box=el('div',undefined,'ia-context');
  const s=Object.fromEntries(signals.map(key=>[key,rows.reduce((sum,r)=>sum+r.signals[key],0)]));
  const views=rows.reduce((sum,r)=>sum+r.allTools,0);
  box.append(el('h5','What happened across all tools at the same time?'));
  if (!s.measured) {
    box.append(el('p','No sitewide automation measurements are available for this time.'));
    return box;
  }
  box.append(el('p',n(s.measured)+' of '+units(views,'tool view')+' measured. '+n(s.declared)+
    ' flagged by crawler or link preview names. '+n(s.automated)+' flagged by scripts or browser automation.'));
  box.append(el('p',s.checked ? 'Cloudflare supplied a verdict for '+units(s.checked,'view')+' and marked '+n(s.verified)+' as bots.' :
    'No independent bot verdict was available from Cloudflare.'));
  box.append(el('small','These counts span all tools. They cannot identify the software responsible for any one tool’s traffic.'));
  return box;
}

function breakdown(box,item,rows,tools) {
  const unusual=item.tool==='!';
  const controls=el('div',undefined,'ia-fields');
  const keys=unusual?['errors']:dimensions.filter(key=>key!=='tools');
  if (item.tool==='*') keys.unshift('tools');
  const scope=choice(controls,'Time range',[['all','Whole incident'],['minute','Selected minute']]);
  const field=choice(controls,'Compare by',keys.map(key=>[key,labels[key]]));
  field.disabled=unusual;
  const body=el('div',undefined,'ia-data');
  body.setAttribute('aria-live','polite');
  box.append(controls,body);
  let selected=0;
  function draw() {
    const group=scope.value==='minute'?[rows[selected]]:rows;
    const key=field.value, data=incidentGroups(group,key);
    const when=scope.value==='minute' ? stamp(rows[selected].minute)+' UTC' : 'Whole incident';
    const shown=total(data);
    body.replaceChildren(el('h5',labels[key]+' · '+when));
    if (key==='checks') {
      const report=incidentChecks(data);
      if (!shown) body.append(el('p','No crawler checks were saved for this selection. The views may predate checks or have no reported crawler name.'));
      if (report?.reported) {
        body.append(el('p','These counts compare the connections in this selection with the address lists published for the claimed crawler names.'));
        renderCrawlerRows(body,report);
      }
      if (report?.pooled) body.append(el('p',units(report.pooled,'additional load')+' grouped together without individual names or results.'));
    } else if (key==='errors') {
      body.append(el('p',units(shown,'recorded request')+' across the site. This includes selected visitor API errors. Older incidents can include browser 404 reports, which ended on December 25, 2026. These requests are counted separately from pageviews.'));
    } else if (!total(group)) {
      body.append(el('p','No recorded views in this minute.'));
    } else if (!shown) {
      body.append(el('p',key==='agents' ?
        'No user agent names were saved for these views. Collection may have started later. Earlier software names cannot be recovered from daily totals.' :
        'No saved breakdown for these views. Some counts predate the collection of these details.'));
    } else {
      body.append(el('p','This breakdown covers '+n(shown)+' of '+units(total(group),'view')+'.'+
        (key==='agents'?' A user agent is how software introduces itself. We keep recognised names and major versions when available. A program can imitate a browser.':
         key==='networks'?' An ASN is a network number. One network can serve many customers.':
         key==='reasons'?' Software can claim a crawler name. A verified bot signal confirms bot status only.':'')));
    }
    if (key==='agents' && group.some(r=>r.flagged && r.reasons.length)) {
      body.append(el('small','Choose Automation signals to see why views were flagged.'));
    }
    if (key!=='checks' && !unusual) {
      const recorded=total(incidentGroups(group,'checks'));
      if (recorded) {
        const jump=button('Show crawler network checks · '+units(recorded,'claim'),()=>{
          field.value='checks';
          field.focus({preventScroll:true});
          draw();
        });
        jump.className='ia-checks';
        body.append(jump);
      }
    }
    if (data.length && key!=='checks') {
      const list=el('ol',undefined,'ia-groups');
      for (const {label,views} of data) {
        const bar=el('i');
        bar.style.setProperty('--ia-share',100*views/data[0].views+'%');
        bar.setAttribute('aria-hidden','true');
        const li=el('li');
        li.append(el('span',explain(key,label,tools)),bar,el('b',n(views)));
        list.append(li);
      }
      body.append(list);
    }
    body.append(context(group));
  }
  scope.onchange=field.onchange=draw;
  return index=>{
    selected=index;
    if (scope.value==='minute'||!body.childElementCount) draw();
  };
}

function minuteChart(container,item,rows,selectTime) {
  const unusual=item.tool==='!';
  const amount=r=>unusual?total(r.errors):r.views;
  const peak=rows.reduce((best,r,i)=>amount(r)>amount(rows[best])?i:best,0);
  const ceiling=Math.max(1,amount(rows[peak]));
  const chart=el('figure',undefined,'ia-chart');
  const caption=el('figcaption');
  caption.append(el('b',unusual?'Unusual requests per minute':'Views per minute'));
  const colours=unusual?['Requests']:['Flagged','Screened, no flag','Unscreened'];
  for (const [i,label] of colours.entries()) caption.append(el('span',label,'ia-colour-'+i));
  const plot=el('div',undefined,'ia-plot');
  plot.style.setProperty('--minute',100/rows.length+'%');
  const bars=rows.map(r=>{
    const bar=el('div');
    bar.setAttribute('aria-hidden','true');
    const bands=unusual?[amount(r)]:[r.flagged,r.screened-r.flagged,r.views-r.screened];
    for (const [i,value] of bands.entries()) {
      const part=el('i',undefined,'ia-colour-'+i);
      part.style.height=100*value/ceiling+'%';
      bar.append(part);
    }
    plot.append(bar);
    return bar;
  });
  const times=el('div',undefined,'ia-times');
  times.append(el('span',stamp(item.first).slice(11)+' UTC'));
  if (rows.length>1) times.append(el('span',stamp(item.last).slice(11)+' UTC'));
  const read=el('p');
  read.setAttribute('aria-live','polite');
  const slider=el('input');
  Object.assign(slider,{type:'range',min:'0',max:String(rows.length-1),step:'1'});
  slider.setAttribute('aria-label','Explore incident by minute');
  const show=index=>{
    bars.forEach((bar,i)=>bar.classList.toggle('ia-current',i===index));
    slider.value=String(index);
    const r=rows[index];
    let text=stamp(r.minute)+' UTC · '+units(amount(r),unusual?'request':'view');
    if (!unusual && r.views) {
      text+=r.screened?' · '+n(r.flagged)+' flagged out of '+n(r.screened)+' screened':' · No screening data';
      if (r.estimate!=null) text+=' · ≈'+units(r.estimate,'IP');
    }
    if (!unusual && item.tool!=='site' && count(r.interactions))text+=' · '+units(r.interactions,'first interaction');
    read.textContent=text;
    slider.setAttribute('aria-valuetext',text);
    selectTime(index);
  };
  slider.oninput=()=>show(slider.valueAsNumber);
  chart.append(caption,plot,times,read);
  if (rows.length>1) {
    plot.append(slider);
    chart.append(button('Show busiest minute',()=>{show(peak);slider.focus();}));
  }
  container.append(chart);
  show(peak);
}

function renderItem(parent,output,tools) {
  const rows=incidentMinutes(output);
  if (!rows) throw Error('Invalid incident');
  const {item}=output;
  const unusual=item.tool==='!';
  const heading=el('div',undefined,'ia-head');
  heading.append(el('h4',title(item.tool,tools)),el('span',stamp(item.first)+
    (item.last!==item.first?' to '+stamp(item.last).slice(stamp(item.first).slice(0,10)===stamp(item.last).slice(0,10)?11:0):'')+' UTC'));
  const cards=el('div',undefined,'ia-facts');
  const figures=unusual?[[n(item.unusual),'Unusual requests'],[n(rows.length),'Minutes']]:
    [[n(item.views),'Recorded views'],[n(item.peak),'Peak in five minutes'],
      [item.screened?n(item.flagged):'—','Flagged views'],[item.estimate==null?'—':'≈'+n(item.estimate),'Distinct IPs']];
  for (const [amount,text] of figures) {
    const card=el('div');
    card.append(el('strong',amount),el('span',text));
    cards.append(card);
  }
  parent.replaceChildren(heading,cards);
  if (!unusual) {
    const note=item.screened?n(item.flagged)+' of '+units(item.screened,'screened view')+' showed signs of automation. '+
      (item.screened<item.views?units(item.views-item.screened,'view')+' had no screening result. ':'') :
      'These views have no direct screening result. The all-tool comparison below gives indirect evidence only. ';
    const lead=incidentGroups(rows,'reasons').find(r=>r.label!=='clear' && r.label!=='Others combined');
    const evidence=lead?'The most common flag was “'+lead.label+'” ('+units(lead.views,'view')+'). ':'';
    parent.append(el('p',note+evidence+'A crawler can use many addresses. A burst alone cannot establish a DDoS attack or an outage.'));
  }
  const interactions=incidentInteractions(item,rows);
  if (interactions)parent.append(el('p',interactions));
  const detail=el('div',undefined,'ia-detail');
  minuteChart(parent,item,rows,breakdown(detail,item,rows,tools));
  const fold=el('details'), table=el('table');
  fold.append(el('summary','Show the minute totals'));
  table.append(el('caption','All minutes · UTC'));
  const header=table.createTHead().insertRow();
  const columns=unusual?['Minute','Unusual requests']:['Minute','Views','Screened','Flagged','Est. IPs'];
  if (interactions)columns.push('First interactions');
  for (const label of columns) {
    const th=el('th',label);
    th.scope='col';
    header.append(th);
  }
  const body=table.createTBody();
  for (const r of rows) {
    const row=body.insertRow(), th=el('th',stamp(r.minute));
    th.scope='row';
    row.append(th);
    const cells=unusual?[total(r.errors)]:[r.views,r.screened,r.screened?r.flagged:null,r.estimate];
    if (interactions)cells.push(r.interactions);
    for (const value of cells) {
      row.insertCell().textContent=value==null?'—':n(value);
    }
  }
  // The table has its own horizontal scroll area on small screens.
  table.tabIndex=0;
  fold.append(table);
  if (!unusual) fold.append(el('small','A dash means no measurement. Adding the IP column can count an address more than once.'));
  parent.append(fold,detail,button('Download incident CSV',()=>download(item,rows)),
    el('small','Private minute totals and grouped labels. Keep this export private.','ia-foot'));
}

export function initializeIncidents(root,session,request,tools) {
  const panel=el('div',undefined,'incident-archive');
  const guide=el('details');
  guide.append(el('summary','What gets saved and how do we recognise bots?'),
    el('p','In any five minutes, 10 views on one tool or on the combined site pages, 20 views across at least five tools, or 10 recorded visitor API errors trigger a record. Older records can include browser 404 reports. Bursts that cross the hour appear in parts. Some records overlap, so avoid adding them together.'),
    el('p','The counter checks the user agent, the name a program reports, before discarding the full text. It also checks for browser automation and Cloudflare’s bot verdict when available. An unflagged view can still be automated.'),
    el('p','Choose Crawler network checks under Compare by to see whether a connection matched the named crawler’s published address list. This uses only the selected incident or minute. The separate Cloudflare comparison covers all tools.'),
    el('p','The archive keeps grouped counts for these incidents. It stores no exact IPs. A shared address can represent several people. A network and a software name are separate totals.'));
  const status=el('p',undefined,'ia-status'), pages=el('div',undefined,'ia-head');
  status.setAttribute('role','status');
  const refresh=button('Refresh archive',()=>load([]));
  const newer=button('Newer incidents',()=>load(stack.slice(0,-1)));
  const older=button('Older incidents',()=>load([...stack,next]));
  const controls=el('div',undefined,'ia-fields'), detail=el('div',undefined,'ia-incident');
  const state=el('p');
  state.setAttribute('role','status');
  pages.append(refresh,newer,older);
  older.hidden=newer.hidden=true;
  panel.append(el('p','Ordinary minute counts expire after 48 hours. The site automatically saves bursts here for long-term study, even if you never sign in. This archive includes flagged views and refreshes regardless of your current filter.'),guide,pages,status,controls,state,detail);
  root.append(panel);
  let serial=0,started=false,stack=[],next=null;
  const current=ticket=>ticket===serial && !session.signal.aborted;
  function failed(error,ticket,target) {
    if (!current(ticket)) return;
    if (error.status===401 || error.status===403) return session.lock();
    target.textContent='This archive reading is unavailable. Use Refresh archive to try again.';
  }
  async function inspect(id) {
    const ticket=++serial;
    detail.replaceChildren();
    state.textContent='Loading minute totals…';
    try {
      const data=await request('/admin/incidents?id='+encodeURIComponent(id),session);
      if (!current(ticket)) return;
      if (data?.item?.id!==id) throw Error('Unexpected incident');
      renderItem(detail,data,tools);
      state.textContent='';
    } catch(error) { failed(error,ticket,state); }
  }
  async function load(cursors) {
    if (session.signal.aborted) return;
    const ticket=++serial;
    started=true;
    controls.replaceChildren();
    detail.replaceChildren();
    state.textContent='';
    status.textContent='Checking the incident archive…';
    refresh.disabled=true;
    newer.hidden=older.hidden=true;
    try {
      const data=await request('/admin/incidents'+(cursors.length?'?before='+encodeURIComponent(cursors.at(-1)):''),session);
      if (!current(ticket)) return;
      const {items,checked,through,first,gaps}=data;
      if (!Array.isArray(items) || !items.every(validItem) || ![checked,through,first].every(v=>v===null || time(v)) ||
          !count(gaps) || !(data.next===null || typeof data.next==='string')) throw Error('Unexpected archive');
      stack=cursors;
      next=data.next;
      newer.hidden=!stack.length;
      older.hidden=!next;
      status.textContent=(checked==null?'Waiting for the first scan.':'Last check '+stamp(checked)+' UTC.')+
        (through==null?'':' Scanned '+(first==null?'':'from '+stamp(first)+' ')+'through '+stamp(through-1)+' UTC.')+
        (gaps?' '+units(gaps,'gap')+' in scan coverage. Some incidents may be missing.':'');
      if (!items.length) {
        state.textContent='No saved incidents here yet.';
        return;
      }
      const choiceBox=choice(controls,'Saved incident · UTC',items.map(r=>[r.id,
        stamp(r.first)+' · '+title(r.tool,tools)+' · '+(r.tool==='!'?units(r.unusual,'request'):units(r.views,'view'))]));
      choiceBox.onchange=()=>inspect(choiceBox.value);
      refresh.disabled=false;
      return inspect(choiceBox.value);
    } catch(error) { failed(error,ticket,status); }
    finally { if (current(ticket)) refresh.disabled=false; }
  }
  return ()=>{if (!started) return load([]);};
}
