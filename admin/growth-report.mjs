// The two owner views share definitions, daily charts and coverage rules.
// Keep their periods independent of the pageview filter and the ranking window.
import {growthDays,searchDays,recentGrowth,incomplete,matchingGoogle,engines} from './growth-model.mjs';
import {loadSearchHistory} from './search-console.mjs';
import {actionExplanation,actionCoverage,burstScope} from './action-reach.mjs';

const number=new Intl.NumberFormat('en-CA',{maximumFractionDigits:1});
const fmt=n=>n==null?'—':number.format(n);
const units=(n,plural)=>fmt(n)+' '+(n===1?plural.slice(0,-1):plural);
const estimate=n=>n==null?'—':'≈'+fmt(n);
const short=new Intl.DateTimeFormat('en-CA',{month:'short',day:'numeric',timeZone:'UTC'});
const brief=d=>short.format(Date.parse(d));
const range=({start,end})=>start===end?brief(start):brief(start)+'–'+brief(end);
const growthMeasures={
  kept:['Opens','Filtered tool opens outside suspicious bursts'],
  actionIps:['Action IPs','Estimated daily IPs with a meaningful action outside suspicious bursts'],
  actionTools:['Tools used','Tools or sections with at least one meaningful action outside suspicious bursts']
};
const sourceMeasures={
  total:['Reports','Page reports from the selected hosts, including detected automation. Excludes known reloads and back or forward visits.'],
  opens:['Opens','Filtered opens from these hosts. Includes the homepage and public information pages as well as tools.'],
  actions:['Actions','First meaningful actions on referred tool opens, attributed to the original open date.']
};
function el(tag,text,cls){
  const node=document.createElement(tag);
  if(text!=null)node.textContent=text;
  if(cls)node.className=cls;
  return node;
}
function button(text,action){
  const b=el('button',text);
  b.type='button';
  b.onclick=action;
  return b;
}
function select(name,entries){
  const field=el('label',name+' '), pick=el('select');
  for(const [id,label] of entries)pick.add(new Option(label,id));
  field.append(pick);
  return {field,pick};
}
function disclosure(text,...children){
  const box=el('details');
  box.append(el('summary',text),...children);
  return box;
}
function table(caption,columns,rows){
  const wrap=el('div',null,'gr-table');
  wrap.tabIndex=0;
  wrap.setAttribute('role','region');
  wrap.setAttribute('aria-label',caption);
  const node=el('table');
  node.append(el('caption',caption));
  const head=node.createTHead().insertRow();
  for(const column of columns){
    const [name,help]=Array.isArray(column)?column:[column];
    const th=el('th',name);
    th.scope='col';
    if(help)th.title=help;
    head.append(th);
  }
  const body=node.createTBody();
  for(const [date,...cells] of rows){
    const tr=body.insertRow(), label=el('th',date);
    label.scope='row';
    tr.append(label,...cells.map(v=>el('td',v)));
  }
  wrap.append(node);
  return wrap;
}

function chart(rows,lines,zone,chosen,onChoose){
  const box=el('figure',null,'gr-chart');
  const legend=el('figcaption');
  const plot=el('div',null,'gr-plot'), readout=el('output',null,'gr-readout');
  const max=Math.max(1,...rows.flatMap(r=>lines.map(l=>l.value(r)??0)));
  for(const line of lines)legend.append(el('span',line.label));
  const bins=rows.map(row=>{
    const bin=el('span');
    bin.setAttribute('aria-hidden','true');
    for(const line of lines){
      const value=line.value(row);
      const mark=el('span');
      if(value==null)mark.className='gr-gap';
      else {
        mark.style.height=value/max*100+'%';
        if(value>0)mark.style.minHeight='2px';
        if(line.partial(row))mark.className='gr-partial';
      }
      bin.append(mark);
    }
    plot.append(bin);
    return bin;
  });
  const slider=el('input');
  Object.assign(slider,{type:'range',min:0,max:rows.length-1,step:1,disabled:rows.length<2});
  slider.setAttribute('aria-label','Inspect a daily value · '+zone);
  let active;
  function choose(i){
    const row=rows[i];
    active?.classList.remove('gr-selected');
    active=bins[i];
    active.classList.add('gr-selected');
    slider.value=String(i);
    const label=row.day+' '+zone+(row.current?' · today so far':'');
    const numbers=lines.map(l=>{
      const value=l.value(row);
      const formatted=value==null?(l.absent?.(row)??'No coverage'):(l.format??fmt)(value);
      return l.label+' '+formatted+(value!==null && l.partial(row) && !row.current?' (partial)':'');
    });
    slider.setAttribute('aria-valuetext',[label,...numbers].join(', '));
    readout.replaceChildren(el('strong',label),...numbers.map(n=>el('span',n)));
    onChoose(row);
  }
  slider.oninput=()=>choose(slider.valueAsNumber);
  plot.style.setProperty('--day-width',100/rows.length+'%');
  plot.append(slider);
  const axis=el('div',null,'gr-axis');
  axis.append(el('span',brief(rows[0].day)),el('span','0 to '+fmt(max)),el('span',brief(rows.at(-1).day)));
  const index=rows.findIndex(r=>r.day===chosen);
  choose(index<0?rows.length-1:index);
  box.append(legend,plot,axis,readout);
  return box;
}
const growthLabel=(r,k)=>r.current?'Today':incomplete(r,k)?'Partial':'Complete';
function dailyGrowth(rows){
  return disclosure('Daily growth figures and coverage',
    table('Daily tool counts · UTC', ['Day', 'Opens', ['Set aside','Opens in flagged minutes'], 'Outside bursts',
      ['Covered','Filtered opens with action tracking, before burst exclusions'], 'First actions', 'Actions outside bursts',
      'Action IPs outside bursts','Tools used outside bursts','Open data','Action data','Burst rule'],
    rows.toReversed().map(r=>[r.day,fmt(r.opens),fmt(r.held),fmt(r.kept),fmt(r.actionOpens),fmt(r.actionSignals),
      fmt(r.keptActions),estimate(r.actionIps),fmt(r.actionTools),r.kept==null?'—':growthLabel(r,'kept'),
      r.actionTools==null?'—':growthLabel(r,'actionTools'),r.rule??'—'])));
}
function renderGrowth(parent,rows,metric,state){
  const [name,definition]=growthMeasures[metric], format=metric==='actionIps'?estimate:fmt;
  const recent=recentGrowth(rows,metric);
  const answer=el('div',null,'gr-answer');
  answer.append(el('strong',definition));
  if(recent){
    const {earlier,later,size}=recent;
    const diff=later.value-earlier.value;
    const delta=earlier.value?' ('+(diff>0?'+':'')+fmt(100*diff/earlier.value)+'%)':'';
    answer.append(el('b',format(earlier.value)+' → '+format(later.value)+delta),
      el('small',range(earlier)+' vs '+range(later)+' UTC · '+(size>1 && metric!=='kept'?'daily averages':'complete days')));
  }else{
    const latest=rows.findLast(r=>r[metric]!=null && !r.current)??rows.findLast(r=>r[metric]!=null);
    if(latest)answer.append(el('b',format(latest[metric])+' · '+brief(latest.day)),
      el('small',growthLabel(latest,metric)+' · Growth needs consecutive complete days with the same burst rule.'));
    else answer.append(el('small','No coverage for this measure on the selected dates. Earlier estimates cannot be reconstructed.'));
  }
  parent.append(answer);
  if(rows.some(r=>r[metric]!=null)){
    const selected=el('p',null,'gr-note');
    const start=rows.findLast(r=>!r.current && r[metric]!=null);
    const plot=chart(rows,[{label:name,value:r=>r[metric],format,partial:r=>incomplete(r,metric)}],'UTC',state.day??start?.day,r=>{
      state.day=r.day;
      selected.textContent='Filtered opens '+fmt(r.opens)+' · Set aside '+fmt(r.held)+' · Covered for actions '+fmt(r.actionOpens)+
        (r.rule?' · '+r.rule+' burst rule':'');
    });
    parent.append(plot,selected);
  }
  if(metric!=='kept')parent.append(el('p','Partial values include recorded actions. Some opens may lack a supported control. Check covered opens in the daily figures.','gr-note'));
  parent.append(el('p','Striped gaps have no data. Lighter bars are partial. Tools only. The main traffic filter does not apply.','gr-note'),
    dailyGrowth(rows),disclosure('How growth is measured',
      el('p','Filtered tool opens exclude recognized automation, refreshes and unknown navigation. Back and forward visits can count. '+burstScope),
      el('p',actionExplanation+' First actions use action time. '+actionCoverage),
      el('p','Action IPs estimate distinct network addresses across tools once per UTC day. Shared networks can combine people. Switching networks can count one person twice. Tools used counts each measured tool or separate section once per day.'),
      el('p','The chart compares the last seven completed days with the previous seven when possible, otherwise two against two or one against one. A gap, partial coverage or a rule change interrupts the comparison. Daily IP and tool estimates are averaged across days.')));
}

function renderSearch(parent,model,metric,state){
  const {rows,legacy,last}=model;
  const key=state.engine, engine=engines[key], google=key==='google';
  const [name,definition]=sourceMeasures[metric];
  const answer=el('div',null,'gr-answer');
  const match=google && matchingGoogle(rows);
  const closed=rows.filter(r=>!r.current && !r.partial && r[key]?.[metric]!=null);
  if(match){
    const value=match[metric];
    answer.append(el('strong',match.days+' complete Pacific '+(match.days===1?'day':'days')+' with both sources'),
      el('b',units(value,name.toLowerCase())+' · '+units(match.clicks,'Web clicks')),
      el('small',match.first+(match.first===match.last?'':' to '+match.last)+' · Only matching dates shown in this comparison.'));
  }else if(closed.length){
    answer.append(el('strong',engine+' · '+closed.length+' complete Pacific '+(closed.length===1?'day':'days')),
      el('b',units(closed.reduce((n,r)=>n+r[key][metric],0),name.toLowerCase())),
      el('small',google?'No complete dates overlap the final Google Web results yet.':'Referring hosts can include services other than search.'));
  }else{
    answer.append(el('strong',engine+' · No complete referral days yet'),
      el('small','Any partial day is shown below. The earlier UTC domain totals cannot supply these values.'));
  }
  parent.append(answer);
  const lines=[{label:engine+' '+name.toLowerCase(),value:r=>r[key]?.[metric]??null,partial:r=>r.partial||r.current}];
  if(google){
    lines.push({label:'Web clicks',value:r=>r.clicks,partial:()=>false,
      absent:r=>r.pending?'Pending':last?'Missing day':'Unavailable'});
    const info=el('p',last?'Final Google Web data through '+last+' Pacific. Later dates are pending. ':'Google Web data unavailable. ','gr-note');
    const link=el('a','Search Console');
    link.href='#search-console';
    info.append(link);
    parent.append(info);
  }
  if(rows.some(r=>lines.some(l=>l.value(r)!=null))){
    const start=rows.findLast(r=>!r.current && r[key]?.[metric]!=null)??rows.findLast(r=>r[key]?.[metric]!=null)??rows.findLast(r=>r.clicks!=null);
    parent.append(chart(rows,lines,'PT',state.searchDay??start?.day,r=>{state.searchDay=r.day;}));
  }
  parent.append(el('p',definition+' Stripes mean missing or pending. Lighter bars are partial.','gr-note'));
  const dayColumns=['Pacific date',...Object.values(sourceMeasures), 'Coverage'];
  if(google)dayColumns.push('Web clicks','Web impressions');
  parent.append(disclosure('Daily figures · '+engine,table(engine+' · Pacific dates',dayColumns,
    rows.toReversed().map(r=>{
      const sample=r[key], pending=r.pending?'Pending':'—';
      return [r.day,fmt(sample?.total),fmt(sample?.opens),fmt(sample?.actions),!sample?'—':r.current?'Today':r.partial?'Partial':'Complete',
        ...(google?[r.clicks==null?pending:fmt(r.clicks),r.impressions==null?pending:fmt(r.impressions)]:[])];
    }))));
  const comparable=rows.filter(r=>!r.current && !r.partial && r.google && r.duckduckgo && r.bing);
  if(comparable.length){
    parent.append(table('Google, DuckDuckGo and Bing · '+comparable.length+' shared complete Pacific '+(comparable.length===1?'day':'days'),
      ['Source',...Object.values(sourceMeasures)],['google','duckduckgo','bing'].map(k=>[engines[k],
        ...Object.keys(sourceMeasures).map(measure=>comparable.every(r=>r[k][measure]!=null)?
          fmt(comparable.reduce((sum,r)=>sum+r[k][measure],0)):'—')])));
  }
  if(legacy.length){
    const archive=disclosure('Original referring domains · UTC',
      el('p','The older sitewide report combines subdomains, including email and documents. It includes detected automation. Domains with fewer than three reports in a UTC day are hidden. A dash means there is no visible count.'),
      table('Original domain totals · separate UTC days',['UTC date','Google','DuckDuckGo','Bing'],
        legacy.map(r=>[r.day,fmt(r.google),fmt(r.duckduckgo),fmt(r.bing)])));
    archive.open=!closed.length;
    parent.append(archive);
  }
  parent.append(disclosure('Why reports and clicks can differ',
    el('p','A browser reports the referring site. A Google host can send visits from more than web search. Browser settings can hide a source. Scripts can supply one.'),
    el('p','Google includes google.com and google.ca with or without www. Other Google covers their other subdomains, including mail and documents. Bing includes bing.com with or without www. DuckDuckGo includes duckduckgo.com and its www, html and lite hosts.'),
    el('p','The day recording began and the current Pacific day are partial. We leave the previous day provisional for 30 minutes after midnight so late actions can arrive. Recording errors may also affect coverage.'),
    ...Object.values(sourceMeasures).map(([label,help])=>el('p',label+' · '+help)),
    el('p','Google Web clicks and impressions are final totals for the property in Search Console. A click can produce a missing browser report or several page loads. The two series share Pacific dates, with no individual visits linked.'),
    el('p','DuckDuckGo and Bing use their own browser referral counts. Google Web clicks apply only to the Google view. The main traffic filter has no effect here.')));
}

function reportPanel(parent,session,request,kind,drawer){
  const search=kind==='search-referrals';
  const box=el('div',null,'gr-panel');
  box.hidden=true;
  box.id=(drawer?'dd-':'')+kind+'-report';
  const title=el(drawer?'h4':'h3',search?'Google and other search referrals':'Tool growth outside suspicious bursts');
  const controls=el('div',null,'gr-controls');
  const {field,pick}=select('Show',[7,30,90,365].map(n=>[n,n+' days']));
  const dateField=el('label','Through · '+(search?'Pacific':'UTC')+' '),end=el('input');
  end.type='date';
  end.min='2026-01-01';
  dateField.append(end);
  const refresh=button('Refresh',load);
  const latest=button('Latest',()=>{end.value='';load();});
  controls.append(field,dateField,refresh,latest);
  const note=el('p',null,'gr-note');
  note.setAttribute('role','status');
  const output=el('div',null,'gr-body');
  const fields=search?sourceMeasures:growthMeasures;
  const switches=el('div',null,'gr-switch');
  switches.setAttribute('role','group');
  switches.setAttribute('aria-label',search?'Referral measure':'Daily growth measure');
  let key=search?'opens':'kept', model, serial=0, started=false;
  const state={engine:'google'};
  if(search){
    const engine=select('Source',Object.entries(engines));
    engine.pick.onchange=()=>{state.engine=engine.pick.value;state.searchDay=null;draw();};
    switches.append(engine.field);
  }
  const actions=Object.entries(fields).map(([field,[name,definition]])=>{
    const b=button(name,()=>{key=field;draw();});
    b.title=definition;
    switches.append(b);
    return b;
  });
  switches.hidden=true;
  box.append(title,controls,note,switches,output);
  parent.append(box);
  function draw(){
    if(!model)return;
    actions.forEach((b,i)=>b.setAttribute('aria-pressed',String(Object.keys(fields)[i]===key)));
    output.replaceChildren();
    if(search)renderSearch(output,model,key,state);
    else renderGrowth(output,model,key,state);
  }
  async function load(){
    if(session.signal.aborted)return;
    const id=++serial;
    started=true;
    const query={days:Number(pick.value),through:end.value};
    const url='/admin/'+kind+'?days='+query.days+(query.through?'&through='+encodeURIComponent(query.through):'');
    refresh.disabled=true;
    note.textContent='Reading daily figures…';
    switches.hidden=true;
    output.replaceChildren();
    model=null;
    try {
      const [data,history]=await Promise.all([request(url,session),search?loadSearchHistory(session).catch(err=>{
        if([401,403].includes(err.status))throw err;
        return null;
      }):null]);
      if(id!==serial || session.signal.aborted)return;
      model=search?searchDays(data,query,history):growthDays(data,query);
      state.day=state.searchDay=null;
      switches.hidden=false;
      note.textContent=data.from+' to '+data.through+' · '+(search?'Pacific time':'UTC')+' · Independent of the main traffic filter.';
      draw();
    }catch(error){
      if(session.signal.aborted)return;
      if([401,403].includes(error.status))return session.lock();
      if(id!==serial)return;
      note.textContent='Could not read this period. Check the end date and refresh.';
    }finally{
      if(id===serial && !session.signal.aborted)refresh.disabled=false;
    }
  }
  session.signal.addEventListener('abort',()=>{model=null;box.replaceChildren();},{once:true});
  pick.onchange=load;
  end.onchange=()=>{if(end.reportValidity())load();};
  return selected=>{
    box.hidden=selected!==kind;
    if(!box.hidden && !started)load();
    return !box.hidden;
  };
}

export function dailyReports(parent,session,request,drawer=false){
  const panels=['growth','search-referrals'].map(kind=>reportPanel(parent,session,request,kind,drawer));
  return kind=>panels.map(activate=>activate(kind)).includes(true);
}
