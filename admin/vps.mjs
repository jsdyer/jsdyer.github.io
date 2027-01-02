// Only the history tab requests additional owner-authorized samples.
// Filtering by database and reading chart values stay local.
const quarter=900000,day=86400000, databases=['reports','inbox'];
const fields=['statements','rowsReturned','rowsChanged','errors'];
const names=['SQL statements','Rows returned','Rows changed','SQL errors'];
const format=new Intl.NumberFormat('en-CA');
const number=n=>Number.isFinite(n)?format.format(n):'—';
const size=n=>!Number.isFinite(n)||n<0?'—':n>=2**30?(n/2**30).toFixed(1)+' GiB':n>=2**20?(n/2**20).toFixed(1)+' MiB':Math.ceil(n/1024)+' KiB';
const date=t=>new Date(t).toISOString().slice(0,10);
const clock=t=>new Date(t).toISOString().slice(11,16);
const stamp=t=>t?date(t)+' '+clock(t)+' UTC':'—';
const duration=s=>s>=86400?Math.floor(s/86400)+'d '+Math.floor(s/3600%24)+'h':s>=3600?Math.floor(s/3600)+'h '+Math.floor(s/60%60)+'m':Math.floor(s/60)+'m';
const selected=id=>id==='both'?databases:[id];
const $=id=>document.getElementById('vp-'+id);
function el(tag,cls='',text=''){
  const node=document.createElement(tag);
  if(cls)node.className='vp-'+cls;
  node.textContent=text;
  return node;
}
function action(name,cls,fn){
  const btn=el('button',cls,name);
  btn.type='button';
  btn.addEventListener('click',fn);
  return btn;
}
function sum(row,db,field){
  const values=(Array.isArray(db)?db:selected(db)).map(name=>row?.[name]?.[field]);
  return values.every(n=>Number.isSafeInteger(n)&&n>=0)?values.reduce((a,b)=>a+b,0):null;
}
// Query meters cover only reports and inbox. Operations adds current
// storage and tables without changing version 1 workload history.
export function storageTotals(files,db){
  const operations=db==='both'&&Object.hasOwn(files,'operations');
  const names=operations?[...databases,'operations']:selected(db);
  const bytes=sum(files,names,'bytes'),logs=sum(files,names,'walBytes');
  return {bytes:bytes===null||logs===null?null:bytes+logs,tables:sum(files,names,'tables'),
    operations,atImport:operations&&files.operations?.atImport===true};
}
export function series(report,db,range){
  const w=report.workload,now=report.asOf;
  const daily=range==='7'||range==='30';
  const step=daily?day:quarter,last=Math.floor(now/step)*step;
  const count=daily?Number(range):range==='today'?1+Math.floor((now%day)/step):96;
  const first=last-(count-1)*step;
  const byTime=new Map((w?.buckets||[]).map(b=>[b.start,b]));
  const points=Array.from({length:count},(_,i)=>{
    const time=first+i*step;
    const data=daily?w?.days?.[date(time)]:byTime.get(time);
    return {time,values:fields.map(k=>sum(data,db,k))};
  });
  const totals=fields.map((key,i)=>{
    // A daily total may survive a missing quarter-hour sample file.
    if(range==='today')return sum(w?.days?.[date(now)],db,key);
    const values=points.map(p=>p.values[i]).filter(n=>n!==null);
    return values.length?values.reduce((a,b)=>a+b):null;
  });
  return {points,totals,daily,step};
}
function status(text,tone='ok'){
  return el('span','state '+tone,text);
}
function spark(points,index){
  const values=points.map(p=>p.values[index]),max=Math.max(1,...values);
  const svg=document.createElementNS('http://www.w3.org/2000/svg','svg');
  svg.setAttribute('viewBox','0 0 160 24');
  svg.setAttribute('preserveAspectRatio','none');
  svg.setAttribute('aria-hidden','true');
  const path=document.createElementNS(svg.namespaceURI,'path');
  path.setAttribute('d',values.map((n,i)=>n===null?'':(i&&values[i-1]!==null?'L':'M')+
    (i*160/Math.max(1,values.length-1)).toFixed(2)+' '+(22-20*n/max).toFixed(2)).join(' '));
  svg.append(path);
  return svg;
}
function bars(panel,points,{name,val,label,detail,onSelect,start=points.length-1}){
  const info=el('div','readout');
  const max=Math.max(1,...points.map(p=>val(p)??0));
  const unit=10**Math.floor(Math.log10(max));
  const ceiling=Math.max(4,Math.ceil(max/unit*2)*unit/2);
  const top=Math.ceil(ceiling/4)*4;
  const ticks=el('div','ticks'),plot=el('div','plot'),area=el('div','area');
  const short=new Intl.NumberFormat('en-CA',{notation:'compact',maximumFractionDigits:1});
  for(let n=4;n>=0;n--)ticks.append(el('span','',short.format(top*n/4)));
  const labels=el('div','labels');
  let active=-1,pinned=false;
  function show(i){
    i=Math.min(points.length-1,Math.max(i,0));
    if(active===i)return;
    if(active>=0)plot.children[active].classList.remove('current');
    active=i;
    plot.children[active].classList.add('current');
    info.textContent=detail(i);
    onSelect?.(points[i]);
    plot.setAttribute('aria-valuenow',i+1);
    plot.setAttribute('aria-valuetext',info.textContent);
  }
  plot.tabIndex=0;
  plot.setAttribute('role','slider');
  plot.setAttribute('aria-label',name+' by time');
  plot.setAttribute('aria-valuemin','1');
  plot.setAttribute('aria-valuemax',points.length);
  plot.addEventListener('keydown',e=>{
    const target={ArrowRight:active+1,ArrowLeft:active-1,ArrowUp:active+1,ArrowDown:active-1,Home:0,End:points.length-1};
    if(!Object.hasOwn(target,e.key))return;
    e.preventDefault();
    pinned=!!onSelect;
    show(target[e.key]);
  });
  points.forEach((p,i)=>{
    const slot=el('div','slot');
    if(val(p)!==null){
      const bar=el('div','column');
      bar.style.height=val(p)?'max(2px,'+(100*val(p)/top)+'%)':'0';
      slot.append(bar);
    }else slot.classList.add('missing');
    slot.addEventListener('pointerenter',()=>{if(!pinned)show(i);});
    slot.addEventListener('click',()=>{
      // Keep the selected bar in place on the way to its drill-down button.
      pinned=!!onSelect&&!(pinned&&active===i);
      show(i);
    });
    plot.append(slot);
  });
  const labelCount=Math.min(points.length,5);
  for(let i=0;i<labelCount;i++)labels.append(el('span','',label(points[Math.round(i*(points.length-1)/Math.max(1,labelCount-1))])));
  show(start);
  area.append(ticks,plot,labels);
  panel.append(info,area);
}
function chart(data,index){
  const {points,daily,step}=data;
  const available=points.filter(p=>p.values[index]!==null);
  const panel=el('div','chart');
  const heading=el('div','chart-title');
  heading.append(el('strong','',names[index]),el('span','muted',daily?'Daily · UTC':'15 minutes · UTC'));
  panel.append(heading);
  if(!available.length){
    panel.append(el('p','empty','No workload samples for this period.'));
    return panel;
  }
  const val=p=>p.values[index];
  const label=p=>daily?date(p.time).slice(5):clock(p.time);
  const detail=i=>{
    const p=points[i];
    return (daily?date(p.time):date(p.time)+' · '+clock(p.time)+'–'+clock(p.time+step))+
      ' UTC'+(i===points.length-1?' so far':'')+'   ·   '+(val(p)===null?'No sample':number(val(p))+' '+names[index].toLowerCase());
  };
  bars(panel,points,{name:names[index],val,label,detail});
  const note=el('div','foot');
  note.append(el('span','',available.length+' of '+points.length+' periods measured'+
    (available.length<points.length?' · Stripes mark gaps':'')+' · Last period in progress'));
  const table=el('details','data');
  table.append(el('summary','','View numbers'));
  table.addEventListener('toggle',()=>{
    if(!table.open||table.children.length>1)return;
    const grid=el('table');
    const head=grid.createTHead().insertRow();
    for(const text of ['UTC',...names])head.append(el('th','',text));
    const body=grid.createTBody();
    for(const p of points.slice().reverse()){
      const row=body.insertRow();
      row.insertCell().textContent=daily?date(p.time):stamp(p.time).slice(0,-4);
      for(const n of p.values)row.insertCell().textContent=number(n);
    }
    table.append(grid);
  });
  note.append(table);
  panel.append(note);
  return panel;
}
function block(name,rows){
  const card=el('div','box');
  card.append(el('h3','',name));
  for(const [label,value] of rows){
    const row=el('div','row');
    row.append(el('span','',label),typeof value==='string'?el('strong','',value):value);
    card.append(row);
  }
  return card;
}
function intakeView(data){
  const wrap=el('div','traffic');
  if(!data){
    wrap.append(el('p','empty','The VPS has no request summary yet. This view needs the RobotWatch reporting update.'));
    return wrap;
  }
  const {end,local,visitor}=data;
  const start=end-3600000;
  const when=stamp(start)+' to '+(date(start)===date(end)?clock(end)+' UTC':stamp(end));
  const header=el('div','foot');
  header.append(el('strong','','Last 60 complete minutes'),el('span','',when));
  wrap.append(header);
  if(!visitor&&!local){
    wrap.append(el('p','empty','No observations yet. The first minute can be partial.'));
    return wrap;
  }
  const charts=el('div','traffic-charts');
  const draw=(title,series,subtitle,scope)=>{
    const chart=el('div','chart');
    const head=el('div','chart-title');
    head.append(el('strong','',title),el('strong','traffic-num',number(series?.calls)));
    chart.append(head);
    if(!series){
      chart.append(el('p','empty','No measurements in this window.'));
      return chart;
    }
    const points=series.minutes.map((value,i)=>({value,time:start+i*60000,
      partial:!!series.masks&&series.masks[i]!==63}));
    const detail=i=>{
      const p=points[i];
      return clock(p.time)+' UTC · '+(p.value===null?'No count available':
        number(p.value)+' '+(p.value===1?'call':'calls')+(p.partial?' · partial minute':''));
    };
    const busiest=points.reduce((best,p,i)=>(p.value??-1)>(points[best].value??-1)?i:best,0);
    if(points.some(p=>p.value!==null)){
      bars(chart,points,{name:title,val:p=>p.value,label:p=>clock(p.time),detail,start:busiest});
      const slots=chart.querySelectorAll('.vp-slot');
      points.forEach((p,i)=>{if(p.partial&&p.value!==null)slots[i].classList.add('partial');});
    }else chart.append(el('p','empty','No measured counts yet.'));
    chart.append(el('div','note',subtitle),el('div','traffic-explain',scope));
    return chart;
  };
  const complete=local?.masks.filter(n=>n===63).length;
  const peak=local?.peakAt?' · Peak '+number(local.peak)+' in one second at '+
    new Date(local.peakAt).toISOString().slice(11,19)+' UTC':'';
  charts.append(draw('Public VPS requests',local,number(complete)+' of 60 minutes fully sampled'+peak,
    'Only requests that reached the reporting service. Stripes mark missing counts. Gold marks partial minutes.'),
    draw('Visitor Worker samples',visitor,visitor?.legacy?number(visitor.legacy)+' of '+number(visitor.calls)+
      ' at the older /event route ('+(100*visitor.legacy/visitor.calls).toFixed(1)+'%)':'No older /event calls sampled.',
      'Calls here have already reached Cloudflare. Sampling can miss calls. Stripes mean no sample.'));
  wrap.append(charts,el('p','traffic-method','Each chart uses its own scale. A report can appear at several steps, so keep the totals separate. Privacy opt-outs are excluded from public request samples.'));
  const boxes=el('div','boxes');
  if(visitor?.hosts){
    const {hosts}=visitor;
    const measured=Object.values(hosts).reduce((total,x)=>total+x.calls,0);
    wrap.append(el('p','traffic-method','Hostname recorded for '+number(measured)+' of '+number(visitor.calls)+
      ' Worker samples. Both addresses reach the same Worker. Times refer to this hour only.'));
    for(const [id,label] of [['api','api.coolcode.ca'],['original','Original · workers.dev'],['other','Other hostnames']]){
      const h=hosts[id];
      if(!h&&id==='other')continue;
      const box=block(label,h?[
        ['All sampled calls',number(h.calls)],['Singapore network',number(h.sg)],
        ['Reports · POST /event',number(h.posts)],['Checks · OPTIONS /event',number(h.checks)],
        ['Fallback · POST /event-backup',number(h.backups)]
      ]:[]);
      box.append(el('div','note',h?'First sample '+clock(h.first)+' · Last '+clock(h.last)+' UTC'+
        (h.lastEvent?' · Last /event '+clock(h.lastEvent)+' UTC':' · No /event sampled'):
        'No samples for this address. Activity is unknown.'));
      boxes.append(box);
    }
  }else if(visitor){
    wrap.append(el('p','traffic-method','No hostname samples in this hour. Older records only identify the route.'));
  }
  if(local){
    boxes.append(block('What reached the VPS?',[
      ['Reports · POST /event',number(local.events)],['Permission checks · OPTIONS',number(local.checks)],
      ['Counter reads · GET /total',number(local.totals)],['Poll reads · GET /poll',number(local.polls)],
      ['Other public calls',number(local.other)],['Singapore network',number(local.sg)],
      ['HTTP 4xx or 5xx',number(local.errors)],['Closed before reply',number(local.closed)]
    ]));
  }
  if(visitor){
    const rows=[['Reports · POST',number(visitor.posts)],['Permission checks · OPTIONS',number(visitor.checks)],
      ['Singapore network',number(visitor.sg)],['Singapore data centre',number(visitor.sin)]];
    if(visitor.types)rows.push(['Pageview reports',number(visitor.types.views)],['Suggestion reports',number(visitor.types.suggestions)]);
    const older=block('Older route · /event across hosts',rows);
    older.append(el('div','note','Location counts overlap. Report types cover successful 204 samples. Showing a suggestion can trigger a report without a click.'));
    boxes.append(older);
  }
  if(local){
    const relay=block('Server work · separate counts',[
      ['Internal endpoint requests',number(local.bridge)],['Health checks',number(local.health)],
      ['Poll refreshes sent to Worker',number(local.refresh)],['Refreshes without HTTP 200',number(local.refreshErrors)]
    ]);
    relay.append(el('div','note','Many public poll reads can share one refresh. Internal requests include monitoring and admin work.'));
    boxes.append(relay);
  }
  if(visitor){
    const backup=block('Emergency Worker · /event-backup',[
      ['Delivery attempts · POST',number(visitor.fallbackPosts)],['Permission checks · OPTIONS',number(visitor.fallbackChecks)]
    ]);
    backup.append(el('div','note','A permission check alone sends no report. See Cloudflare queue above for reports waiting to be delivered.'));
    boxes.append(backup);
  }
  wrap.append(boxes,el('div','note','Observation only. A VPS firewall cannot prevent a call made directly to the Worker. Use the Cloudflare panel for the account total.'));
  return wrap;
}
function server(report,edge){
  const wrap=el('div','boxes');
  const {disk,host,process}=report;
  const fresh=host&&report.asOf-host.at<720000&&host.at<=report.asOf+60000;
  const items=[['Disk free',size(disk.free)+' of '+size(disk.total)],['Reporting memory',size(process.rss)],['Reporting uptime',duration(process.uptime)]];
  if(fresh)items.push(['RAM available',size(host.ramFree)+' of '+size(host.ramTotal)],['Load · 1 minute',host.load.toFixed(2)+' on '+host.cores+' CPUs'],['Host uptime',duration(host.uptime)]);
  wrap.append(block('Resources',items));
  const services=[['apache','Apache'],['docker','Docker'],['watchdog','Watchdog timer'],['sources','Source checks timer']].map(([key,name])=>{
    const active=fresh?host.services[key]:null;
    return [name,active==null?'Unknown':active?status('Active'):status('Inactive','warn')];
  });
  wrap.append(block('Services',[...services,['Host check',stamp(host?.at)],['Last local backup',stamp(host?.backup)]]));
  wrap.append(block('Deliveries',[['Waiting on VPS',number(report.pending)],['Waiting on Cloudflare',number(edge?.pending)],['Oldest on Cloudflare',stamp(edge?.oldest)],['Applied',number(report.applied)],['Retries ignored',number(report.duplicates)],['Rate-limited today · UTC',number(report.throttledToday)]]));
  wrap.append(block('Reporting',[['Raw pageviews',number(report.raw)],['Last delivery',stamp(report.lastDelivery)],['Last review',stamp(report.lastReview)],['Reports file',size(report.databases.reports.bytes)],['Inbox file',size(report.databases.inbox.bytes)],['Reports + Inbox logs',size(sum(report.databases,'both','walBytes'))]]));
  const ops=report.databases.operations;
  if(ops)wrap.append(block('Operations · SQLite',[
    ['Database file',size(ops.bytes)],['Write-ahead log',size(ops.walBytes)],
    [ops.atImport?'Tables at import':'Tables',number(ops.tables)],['Total storage',size(ops.bytes+ops.walBytes)]
  ]));
  const bots=report.botActivity;
  if(bots){
    const card=el('div','box'),header=el('div','chart-title'),body=el('div','row');
    card.classList.add('vp-bots');
    header.append(el('strong','','Bot signals · Last 60 complete minutes'),el('span','muted','Ending '+stamp(bots.end)));
    body.append(el('strong','',bots.views?number(bots.flagged)+' of '+number(bots.views)+' pageviews flagged':'No pageviews recorded'));
    if(bots.top.length)body.append(el('span','',bots.top.map(item=>item.family+' '+number(item.views)).join(' · ')));
    card.append(header,body,el('div','note','Software labels can be spoofed. Unflagged traffic can still include bots.'));
    wrap.append(card);
  }
  return wrap;
}
// Only the approved fields in the signed summary can reach this view.
// Keep the full period totals visible when filtering the list of top issues.
function browserErrors(report,filter){
  const box=el('div','box');
  const diagnostics=report.browserErrors;
  const period=diagnostics?.ranges?.[$('error-range').value];
  if(!period||!Array.isArray(period.rows)){
    box.append(el('p','empty',diagnostics===undefined?
      'Install the reporting update on the VPS to see browser errors.':
      'Browser error data is unavailable. Refresh to try again.'));
    return box;
  }
  const counts=el('div','error-counts');
  for(const [label,n] of [['Reports',period.events],['Distinct issues',period.groups],['Flagged as automated',period.automated]]){
    const cell=el('div');
    cell.append(el('span','',label),el('strong','',number(n)));
    counts.append(cell);
  }
  const end=Math.floor(report.asOf/day)*day;
  const days=Number($('error-range').value)||1;
  const header=el('div','chart-title');
  header.append(el('strong','','All tools'),el('span','muted',
    (days>1?date(end-(days-1)*day)+' to ':'')+stamp(report.asOf)));
  box.append(header,counts);
  if(period.rows.length){
    const title=el('div','chart-title'),search=el('input','tool-filter');
    search.type='search';
    search.autocomplete='off';
    search.placeholder='Filter by tool';
    search.setAttribute('aria-label','Filter browser errors by tool');
    search.value=filter.tool;
    title.append(el('strong','','Most frequent issues'),search);
    const result=el('div','issue-result');
    result.setAttribute('role','status');
    const grid=el('table','issues');
    grid.setAttribute('aria-label','Browser errors by frequency');
    const headings=['Tool and error','Source','First seen · UTC','Last seen · UTC','Reports'];
    const head=grid.createTHead().insertRow();
    for(const text of headings)head.append(el('th','',text));
    const body=grid.createTBody();
    function info(row,primary,secondary){
      const cell=row.insertCell();
      cell.append(el('strong','',primary),el('span','muted',secondary));
    }
    function seen(row,when,label){
      const cell=row.insertCell();
      const mobile=el('span','mobile-label',label+' · UTC');
      mobile.setAttribute('aria-hidden','true');
      cell.append(mobile,el('span','',date(when)),el('span','muted',new Date(when).toISOString().slice(11,19)));
    }
    for(const item of period.rows){
      const row=body.insertRow();
      info(row,item.tool,item.kind+(item.via==='rejection'?' · Promise rejection':''));
      info(row,item.source,item.line?'Line '+item.line+(item.column?' · Col '+item.column:''):'Line unknown');
      seen(row,item.first,'First seen');
      seen(row,item.last,'Last seen');
      info(row,number(item.events),number(item.automated)+' automated · '+number(item.events-item.automated)+' other');
    }
    const truncated=period.groups>period.rows.length;
    function update(){
      filter.tool=search.value;
      const term=filter.tool.trim().toLowerCase();
      let shown=0;
      period.rows.forEach((item,i)=>{
        const match=item.tool.toLowerCase().includes(term);
        body.rows[i].hidden=!match;
        if(match)shown++;
      });
      grid.hidden=!shown;
      result.textContent=(shown?number(shown)+(shown===1?' issue':' issues')+' shown':'No matching issues')+
        (truncated?' · Filter covers the top '+number(period.rows.length)+' of '+number(period.groups)+' issues':'');
    }
    search.addEventListener('input',update);
    update();
    box.append(title,result,grid);
  }else box.append(el('p','empty','No browser errors reported for this period.'));
  const note=el('div','note');
  note.append(el('span','','Only opted-in tabs send reports, up to three distinct issues per page. Automation flags are estimates.'),
    el('span','','Reports omit error messages, URLs, form values and full stacks.'));
  if(diagnostics.since)note.append(el('span','','Earliest retained report · '+stamp(diagnostics.since)));
  box.append(note);
  return box;
}
const precise=t=>new Date(t).toISOString().slice(0,19).replace('T',' ');
const utcMinute=t=>new Date(t).toISOString().slice(0,16);
const avgFormat=new Intl.NumberFormat('en-CA',{maximumFractionDigits:2});
const avgLabel=n=>!Number.isFinite(n)?'—':n>0&&n<0.01?'<0.01':avgFormat.format(n);

// A combined peak is a single observed second. Adding separate database
// peaks would overstate the load whenever they happened at different times.
export function historySeries(history,db){
  const {start,end,step,rows}=history;
  const count=Math.ceil((end-start)/step);
  if(!Number.isSafeInteger(count)||count<0||count>2000||step<1000)throw Error('Invalid history bounds');
  function stats(row){
    const metric=row?.[db==='both'?'combined':db];
    const seconds=row?.seconds??0;
    const exact=metric?.exactStatements??(!row?.legacy?metric?.statements:null);
    return {seconds,legacy:!!row?.legacy,statements:metric?.statements??null,
      rowsReturned:metric?.rowsReturned,rowsChanged:metric?.rowsChanged,errors:metric?.errors,
      average:seconds&&exact!=null?exact/seconds:null,peak:seconds?metric?.peak??null:null,
      peakAt:metric?.peakAt??null};
  }
  const byStart=new Map(rows.map(r=>[r.start,r]));
  return {step,totals:stats(history.totals),points:Array.from({length:count},(_,i)=>{
    const time=start+step*i;
    return {time,...stats(byStart.get(time))};
  })};
}

function historyView(history,db,jump){
  const {totals,points,step}=historySeries(history,db);
  const seconds=step===1000;
  const title=seconds?'SQL statements per second':'Peak SQL statements per second';
  const unit=seconds?'Each second':step===60000?'Each minute':step===quarter?'Every 15 minutes':
    step===3600000?'Hourly':step===day?'Daily':number(step/day)+' days per bar';
  const view=el('div','history');
  if(db==='both')view.append(el('div','note','Combined SQL history covers Reports and Inbox only.'));
  const cards=el('div','history-cards');
  const card=(label,value,sub)=>{
    const box=el('div','box');
    box.append(el('span','',label),el('strong','',value),el('small','muted',sub));
    cards.append(box);
  };
  const {peak,peakAt,average,statements}=totals;
  card('Peak QPS',number(peak),peakAt==null?'No timed samples':precise(peakAt)+' UTC');
  card('Average QPS',avgLabel(average),number(totals.seconds)+' seconds measured');
  card('SQL statements',number(totals.seconds||totals.legacy?statements:null),totals.legacy?'Includes older totals':'Across measured seconds');
  const panel=el('div','chart');
  const head=el('div','chart-title');
  const first=step>=day?date(history.start):precise(history.start).slice(0,16);
  const last=step>=day?date(history.end-1):date(history.end)===date(history.start)?clock(history.end):precise(history.end).slice(0,16);
  head.append(el('strong','',title),el('span','muted',unit+' · '+first+(first===last?'':' – '+last)+' UTC'));
  panel.append(head);
  view.append(cards,panel);
  const foot=el('div','foot');
  if(points.some(p=>p.peak!==null)){
    let target;
    const open=action('','explore',()=>jump(target));
    const onSelect=p=>{
      open.hidden=seconds||p.peakAt==null;
      if(open.hidden)return;
      const minute=utcMinute(p.peakAt);
      if(step>=day){
        target=minute.slice(0,10);
        open.textContent='View day · '+target;
      }else if(step>=quarter){
        target=minute.slice(0,13);
        open.textContent='View hour · '+minute.slice(11,13)+':00';
      }else{
        target=minute;
        open.textContent='View seconds · '+minute.slice(11);
      }
    };
    const label=p=>seconds?precise(p.time).slice(14):step>=day?date(p.time).slice(5):
      step===3600000?date(p.time).slice(5)+' '+clock(p.time).slice(0,2)+'h':clock(p.time);
    const detail=i=>{
      const p=points[i];
      const when=seconds?precise(p.time):step>=day?date(p.time):date(p.time)+' '+clock(p.time);
      return when+' UTC · '+(p.peak===null?(p.legacy?'Older total only':'No timed sample'):
        seconds?number(p.peak)+' statements':
        'Peak '+number(p.peak)+' QPS · Average '+avgLabel(p.average)+' QPS · '+number(p.seconds)+'s measured');
    };
    const start=points.findIndex(p=>peakAt>=p.time&&peakAt<p.time+step);
    bars(panel,points,{name:title,val:p=>p.peak,label,detail,onSelect:seconds?null:onSelect,start:start<0?points.length-1:start});
    if(!seconds){
      const controls=el('div','history-drill');
      controls.append(open);
      if(peakAt!=null&&step>60000)controls.append(action('Peak second','peak',()=>jump(utcMinute(peakAt))));
      foot.append(controls);
    }
  }else panel.append(el('p','empty',totals.legacy?
    'Only totals were saved for this period. No per-second history is available.':'No timed samples for this period.'));
  if(points.some(p=>p.statements!==null)){
    const table=el('details','data');
    table.append(el('summary','','View numbers'));
    table.addEventListener('toggle',()=>{
      if(!table.open||table.children.length>1)return;
      const grid=el('table');
      const header=grid.createTHead().insertRow();
      const columns=seconds?['Time · UTC','Statements']:['From · UTC','Peak QPS','Average QPS','Statements','Seconds measured'];
      for(const name of [...columns,...names.slice(1)])
        header.append(el('th','',name));
      const body=grid.createTBody();
      for(const p of points.slice().reverse()){
        const row=body.insertRow();
        row.insertCell().textContent=seconds?precise(p.time).slice(11):step>=day?date(p.time):stamp(p.time).slice(0,-4);
        if(!seconds){
          row.insertCell().textContent=number(p.peak);
          row.insertCell().textContent=avgLabel(p.average);
        }
        row.insertCell().textContent=number(p.statements);
        if(!seconds)row.insertCell().textContent=number(p.seconds);
        for(const field of fields.slice(1))row.insertCell().textContent=number(p[field]);
      }
      table.append(grid,el('small','','Rows returned count query results. Changes can include rolled-back work.'));
    });
    foot.append(table);
  }
  if(foot.childElementCount)panel.append(foot);
  const note=el('div','note');
  note.append(el('span','','QPS counts successful prepared SQL statements the reporting service runs each second, including background work.'),
    el('span','','Striped periods have no timed samples. Gaps and older totals are excluded from rates.'));
  if(history.exactSince)note.append(el('span','','Per-second history began '+precise(history.exactSince)+' UTC. Updated '+precise(history.updated)+' UTC.'));
  view.append(note);
  return view;
}

export function initializeVps(session,request,initial=null){
  const panel=document.getElementById('vps-panel');
  if(!panel)return;
  const tabs=panel.querySelectorAll('[data-vp-tab]');
  const filter={tool:''};
  let sample=initial,tab='overview',metric=0,loading=false;
  const output=$('content'),notice=$('status');
  const period=$('history-range'),calendar=$('history-date'),minute=$('history-time'),back=$('history-back');
  let history=null,historyRange='1h',historyLoading=false,historyError='';
  const trail=[];
  function syncRange(){
    const custom=historyRange.includes('-');
    period.value=custom?'custom':historyRange;
    calendar.value=custom?historyRange.slice(0,10):date(history?.updated??sample?.checked??Date.now());
    calendar.max=date(Math.max(Date.now(),history?.updated??sample?.checked??0));
    minute.value=custom&&historyRange.length===16?historyRange.slice(11):'';
    back.hidden=!trail.length;
  }
  async function readHistory(range,push=true){
    if(historyLoading)return;
    if(push&&range!==historyRange)trail.push(historyRange);
    historyRange=range;
    historyLoading=true;
    history=null;
    historyError='';
    syncRange();
    render();
    try{
      const data=await request('/admin/vps?history='+encodeURIComponent(range),session);
      if(session.signal.aborted)return;
      if(data.version!==1||data.range!==range||!Array.isArray(data.rows)||!data.totals)
        throw Error('History unavailable');
      historySeries(data,$('db').value);
      history=data;
    }catch(error){
      if(session.signal.aborted)return;
      if([401,403].includes(error.status))return session.lock();
      historyError=error.status===400?'Select a valid UTC date and time.':
        'SQL history is unavailable. Check the VPS update and refresh to try again.';
    }finally{
      historyLoading=false;
      if(!session.signal.aborted&&panel.isConnected&&tab==='history'){
        syncRange();
        render();
      }
    }
  }
  period.onchange=()=>{trail.length=0;void readHistory(period.value,false);};
  $('history-jump').onsubmit=event=>{
    event.preventDefault();
    if(calendar.value)void readHistory(calendar.value+(minute.value?'T'+minute.value:''));
  };
  back.onclick=()=>{if(trail.length)void readHistory(trail.pop(),false);};
  function render(refocus=false){
    output.replaceChildren();
    const report=sample?.report,edge=sample?.edge;
    const online=!!report;
    for(const button of tabs)button.setAttribute('aria-pressed',button.dataset.vpTab===tab);
    const historyTab=tab==='history';
    $('db').hidden=!online||(!historyTab&&tab!=='overview');
    $('range').hidden=tab!=='overview'||!online;
    $('history-jump').hidden=period.hidden=!historyTab||!online;
    period.disabled=historyLoading;
    for(const field of $('history-jump').elements)field.disabled=historyLoading;
    $('refresh').disabled=loading||(historyTab&&historyLoading);
    $('error-range').hidden=tab!=='errors'||!report?.browserErrors?.ranges;
    notice.replaceChildren();
    if(!online){
      const upgrade=sample?.state==='upgrade';
      notice.append(status(upgrade?'Upgrade needed':'VPS unavailable','warn'),
        el('span','',upgrade?'Install the reporting update on the VPS.':'Could not reach the reporting service.'),
        el('span','right','Cloudflare queue · '+(edge?number(edge.pending)+' waiting':'Unknown')));
      return;
    }
    const warning=report.receiverError||report.reviewError||report.phase!=='live';
    const low=report.disk.free<Math.max(report.disk.total*0.05,2*2**30);
    notice.append(status(warning?'Check reporting':'Reporting online',warning?'warn':'ok'),
      el('span','','VPS queue · '+number(report.pending)),
      el('span','','Cloudflare queue · '+(edge?number(edge.pending):'Unknown')),
      el('span','right','Updated '+clock(sample.checked)+' UTC'));
    const issues=[];
    if(low)issues.push('Low disk space. '+size(report.disk.free)+' free of '+size(report.disk.total)+'.');
    if(report.databases.operations===null)issues.push('Operations storage unavailable. Check the VPS import.');
    if(report.receiverError)issues.push('Check the reporting inbox.');
    if(report.reviewError||report.asOf-(report.lastReview||report.asOf)>1800000)issues.push('Check the scheduled review.');
    if(edge?.pending&&edge.oldest<sample.checked-1800000)issues.push('Cloudflare has been holding events for over 30 minutes.');
    if(report.host&&report.asOf-report.host.at>=720000)issues.push('Host status is stale.');
    else if(report.host&&Object.values(report.host.services).includes(false))issues.push('A service is inactive. Open Server for details.');
    if(issues.length)output.append(el('div','warning',issues.join(' ')));
    if(historyTab){
      if(history)output.append(historyView(history,$('db').value,readHistory));
      else{
        const state=el('p','empty',historyError||'Loading SQL history…');
        state.setAttribute('role','status');
        output.append(state);
      }
      return;
    }
    if(tab==='errors'){output.append(browserErrors(report,filter));return;}
    if(tab==='traffic'){output.append(intakeView(report.intake));return;}
    if(tab==='server'){output.append(server(report,edge));return;}
    const db=$('db').value,data=series(report,db,$('range').value);
    const cards=el('div','cards');
    const storage=storageTotals(report.databases,db);
    if(storage.operations){
      const scope=report.databases.operations?' Storage and tables also include Operations.':'';
      output.append(el('div','note','Combined SQL activity covers Reports and Inbox only.'+scope));
    }
    const values=[...data.totals.slice(0,3),storage.bytes,storage.tables];
    for(const [i,title] of [...names.slice(0,3),'Storage now','Tables'].entries()){
      const card=i<3?action('','card',()=>{metric=i;render(true);}):el('div','card');
      card.append(el('span','',title),el('strong','',i===3?size(values[i]):number(values[i])));
      if(i<3){
        card.setAttribute('aria-pressed',metric===i);
        card.append(spark(data.points,i));
      }else card.append(el('small','',i===3?'Includes logs':storage.atImport?'Operations at import':'Current count'));
      cards.append(card);
    }
    output.append(cards,chart(data,metric));
    const foot=el('div','foot');
    foot.append(el('span','','Rows returned count query results. Changes include rolled-back work.'),
      el('span','','SQL errors · '+number(data.totals[3])));
    output.append(foot);
    if(refocus)cards.children[metric].focus({preventScroll:true});
  }
  async function load(){
    if(loading)return;
    loading=true;
    $('refresh').disabled=true;
    notice.textContent='Checking VPS and delivery queues…';
    try{
      const data=await request('/admin/vps',session);
      if(session.signal.aborted)return;
      sample=data;
      if(tab==='history'&&data?.report)await readHistory(historyRange,false);
      else{
        history=null;
        render();
      }
    }catch(error){
      if(session.signal.aborted)return;
      if([401,403].includes(error.status))return session.lock();
      sample=null;
      history=null;
      for(const key of ['db','range','error-range','history-range','history-jump'])$(key).hidden=true;
      output.replaceChildren();
      notice.textContent='Could not check reporting. Refresh to try again.';
    }finally{
      loading=false;
      if(!session.signal.aborted&&panel.isConnected)$('refresh').disabled=false;
    }
  }
  for(const button of tabs)button.onclick=()=>{
    tab=button.dataset.vpTab;
    if(tab==='history'&&sample?.report&&!history&&!historyLoading&&!loading)void readHistory(historyRange,false);
    else if(sample)render();
  };
  $('refresh').onclick=load;
  $('error-range').onchange=$('range').onchange=$('db').onchange=()=>{if(sample)render();};
  if(sample)render();
  panel.addEventListener('toggle',()=>{if(panel.open&&!sample)void load();},{signal:session.signal});
}
