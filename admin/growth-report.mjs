// The two owner views share definitions, daily charts and coverage rules.
// Keep their periods independent of the pageview filter and the ranking window.
import {growthDays,searchDays,recentGrowth,incomplete,matchingGoogle,searchEngagement,engines,ownerCounts,shortBursts} from './growth-model.mjs';
import {comparisonDates,growthTools,rankedGrowth} from './growth-tools.mjs';
import {sum} from './traffic-sections.mjs';
import {catalogueLink} from './tool-link.mjs';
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
  kept:['Opens','Tool opens after traffic checks'],
  actionIps:['Action IPs','Estimated daily IPs with a meaningful action after traffic checks.'],
  actionTools:['Tools used','Tools or sections with at least one meaningful action after traffic checks.']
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
const recorded=r=>r.kept==null?null:r.kept+(r.mine?.opens??0);
const recordedActions=r=>r.keptActions==null?null:r.keptActions+(r.mine?.actions??0);
function coverage(r){
  if(r.kept==null)return 'No data';
  const {estimated,uncovered}=r.mine;
  if(uncovered && uncovered===recorded(r))return 'Unadjusted · '+units(uncovered,'opens')+' unchecked';
  return (estimated?'Estimate':'Recorded marks')+(uncovered?' · '+units(uncovered,'opens')+' unchecked':'');
}
function adjustment(before,after){
  const unchecked=before.mine.uncovered+after.mine.uncovered;
  const partial=unchecked>0;
  const estimated=before.mine.estimated || after.mine.estimated;
  const label=partial?(unchecked===recorded(before)+recorded(after)?'Unadjusted':'Partial check'):
    estimated?'Estimate':'';
  return {partial,prefix:label?label+' · ':''};
}
function impact(before,after){
  const partial=before.mine.uncovered || after.mine.uncovered;
  return 'Before hiding my traffic '+pair(recorded(before),recorded(after))+' · Hidden '+pair(before.mine.opens,after.mine.opens)+
    (partial?' · Unchecked opens '+pair(before.mine.uncovered,after.mine.uncovered)+
      (before.mine.estimated || after.mine.estimated?' · Includes estimates':''):'');
}

const openColumns=[
  ['Eligible opens','Tool opens after screening recognized automation, refreshes and unknown navigation'],
  'Short bursts',['Distributed','Additional highly suspicious opens spread across networks'],
  'After checks'
];
const openValues=r=>[r.opens,shortBursts(r),r.distributed,recorded(r)].map(fmt);
const ruleName=r=>r.rule==='distributed'?'Both checks':r.rule?'Short only · '+r.rule:'—';

function dailyGrowth(rows,hide){
  const ownerColumns=hide?['My opens','Opens shown','My actions','Actions shown','Owner check']:[];
  return disclosure('Daily growth figures and coverage',
    table('Daily tool counts · UTC', ['Day',...openColumns,...ownerColumns,
      ['Covered','Eligible opens with action tracking, before traffic checks'], 'First actions', 'Actions after checks',
      ...(!hide?['Action IPs','Tools used']:[]),'Open data','Action data','Checks'],
    rows.toReversed().map(r=>[r.day,...openValues(r),
      ...(hide?[fmt(r.mine?.opens),fmt(r.kept),fmt(r.keptActions==null?null:r.mine?.actions),fmt(r.keptActions),coverage(r)]:[]),
      fmt(r.actionOpens),fmt(r.actionSignals),fmt(recordedActions(r)),...(!hide?[estimate(r.actionIps),fmt(r.actionTools)]:[]),
      r.kept==null?'—':growthLabel(r,'kept'),r.keptActions==null?'—':growthLabel(r,'keptActions'),ruleName(r)])),
    el('p','A dash means the count is unavailable. Older days marked “Short only” retain the earlier check. The distributed check needs detailed traffic that expires.'));
}

function selectedGrowth(r,hide){
  const box=el('div',null,'gr-selected-day'),totals=el('dl',null,'gr-totals');
  const stat=(name,value)=>{
    const group=el('div');
    group.append(el('dt',name),el('dd',value));
    totals.append(group);
  };
  stat('Shown opens',fmt(r.kept));
  stat('IPs with a meaningful action',estimate(r.actionIps));
  box.append(el('strong',r.day+' UTC'+(r.current?' · today so far':r.partial?' · partial':'')),totals);
  if(r.kept==null){
    box.append(el('small',r.opens==null?'No figures for this day.':units(r.opens,'eligible opens')+' · Traffic checks incomplete.'));
    return box;
  }
  const actions=r.keptActions==null?'No action count':units(r.keptActions,'first actions')+
    (hide?' shown ('+fmt(r.mine.actions)+' hidden)':'');
  const tracking=r.actionOpens==null?'Action tracking unavailable':
    (r.actionPartial?'Partial tracking':'Tracking')+' · '+fmt(r.actionOpens)+' of '+units(r.opens,'eligible opens')+' covered';
  box.append(el('small',actions+' · '+tracking));
  if(hide)box.append(el('small','Action IPs and tools used include your traffic.'));
  return box;
}

function exclusionSteps(r,hide){
  const box=el('div',null,'gr-checks');
  if(r.kept==null)return box;
  const list=el('dl');
  list.setAttribute('aria-label','How eligible opens became shown opens');
  const step=(label,n,deduct=true)=>{
    const group=el('div');
    group.append(el('dt',label),el('dd',(deduct && n?'−':'')+fmt(n)));
    list.append(group);
  };
  step('Eligible opens',r.opens,false);
  if(r.rule==='distributed' && r.distributed==null)step('Suspicious opens',r.held);
  else {
    step('Short bursts',shortBursts(r));
    step('Distributed traffic',r.distributed);
  }
  if(hide)step('My traffic',r.mine.opens);
  step('Shown opens',r.kept,false);
  box.append(list);
  const notes=['Eligible opens already exclude recognized bots, reloads and unknown navigation.'];
  if(r.rule==='distributed')notes.push('The distributed check flags highly suspicious traffic across many networks. Each excluded open counts once.');
  else notes.push('Only the short burst check applied on this date. The distributed check needs more detailed records.');
  if(hide)notes.push('My traffic · '+coverage(r)+'.');
  const note=el('p',notes.join(' '),'gr-note');
  if(r.distributed>0){
    const link=el('a','Inspect distributed cases');
    link.href='#crawler-patterns';
    note.append(' ',link);
  }
  box.append(note);
  return box;
}

function renderGrowth(parent,rows,metric,state){
  const [name,definition]=growthMeasures[metric], format=metric==='actionIps'?estimate:fmt;
  const recent=recentGrowth(rows,metric);
  const answer=el('div',null,'gr-answer'),day=el('div'),selected=el('div');
  const hide=Boolean(state.mine),adjusted=hide && metric==='kept';
  answer.append(day);
  if(recent){
    const {earlier,later,size}=recent;
    const period=p=>({kept:p.value,mine:ownerCounts(rows.filter(r=>r.day>=p.start && r.day<=p.end))});
    const before=period(earlier),after=period(later);
    const {partial,prefix}=adjusted?adjustment(before,after):{prefix:''};
    const diff=later.value-earlier.value;
    const delta=earlier.value && !partial?' ('+(diff>0?'+':'')+fmt(100*diff/earlier.value)+'%)':'';
    answer.append(el('small',name+' · '+range(earlier)+' vs '+range(later)+' UTC · '+prefix+
      format(earlier.value)+' → '+format(later.value)+delta+
      (partial?' · Unchecked visits remain visible.':size>1 && metric!=='kept'?' · daily averages':'')));
    if(adjusted)answer.append(el('small',impact(before,after)));
  }
  parent.append(answer);
  const lines=[{label:metric==='kept'?'Shown opens':name,value:r=>r[metric],format,
    partial:r=>incomplete(r,metric) || (adjusted && Boolean(r.mine?.uncovered))}];
  if(metric==='kept')lines.push({label:'Eligible opens',value:r=>r.opens,partial:r=>incomplete(r,'kept')});
  const plot=chart(rows,lines,'UTC',state.day,r=>{
    state.day=r.day;
    day.replaceChildren(selectedGrowth(r,hide));
    selected.replaceChildren(exclusionSteps(r,hide));
  });
  if(metric==='actionTools')parent.append(el('p',definition,'gr-note'));
  if(metric==='actionIps')parent.append(el('p','Each IP that uses a tool after traffic checks counts about once per UTC day, even across tools. A search, filter change or download can qualify. Shared Wi-Fi can combine people, changing networks can count someone twice, and automated browsers can use controls.','gr-note'));
  parent.append(plot,selected);
  if(!recent)parent.append(el('p','Comparisons need consecutive complete days with the same traffic checks.','gr-note'));
  parent.append(el('p','Striped gaps have no data. Lighter bars are partial. Growth covers tools only and runs its own checks.','gr-note'),
    dailyGrowth(rows,hide),disclosure('How growth is measured',
      el('p','Eligible opens can include back and forward visits. '+burstScope),
      el('p',actionExplanation+' The first qualifying action within 30 minutes counts when it happens. '+actionCoverage),
      el('p','Action IPs estimate distinct network addresses across tools once per UTC day. Tools used counts each measured tool or separate section once per day.'),
      el('p','The chart compares the last seven completed days with the previous seven when possible, otherwise two against two or one against one. A gap, partial coverage or a change in traffic checks interrupts the comparison. Daily IP and tool estimates are averaged across days.')));
  if(hide)parent.append(disclosure('What does Hide my traffic change?',
    el('p','Growth subtracts marked browser and IP matches from opens and first actions after traffic checks. The action IP estimate and tools used can include your own visits because the same IP or tool can also belong to another visitor. All counts stay saved.'),
    el('p','A matching Admin connection can estimate up to seven recent UTC dates. Saved estimates remain after an IP rule expires. Shared IPs and mixed groups can include other people. Older or unchecked opens stay visible.')));
}

function referralRates(parent,rows){
  const comparison=searchEngagement(rows);
  if(!comparison)return;
  const {sources,days,provisional}=comparison;
  const box=el('div',null,'gr-engagement');
  const heading='Which referrals lead to tool use?';
  const list=el('dl');
  list.setAttribute('aria-label',heading);
  box.append(el('strong',heading),el('p',units(days,provisional?'partial Pacific days':'complete Pacific days')+
    ' · '+fullRange(comparison)+(provisional?' · Waiting for a complete day before showing rates.':''),'gr-note'));
  for(const {key,total,actions,opens,rate} of sources){
    const item=el('div'), name=el('dt',engines[key]);
    if(rate!==null){
      const percent=rate>0 && rate<.001?'<0.1':rate<1 && rate>.999?'>99.9':fmt(100*rate);
      const value=el('b',percent+'%');
      value.title='First meaningful actions divided by filtered opens from '+engines[key];
      name.append(' ',value);
    }
    const counts=el('dd',(actions==null?'Actions unavailable':units(actions,'actions'))+' · '+units(opens,'opens'));
    counts.title=sourceMeasures.actions[1]+' '+sourceMeasures.opens[1];
    const reports=el('dd',units(total,'page reports'));
    reports.title=sourceMeasures.total[1];
    item.append(name,counts,reports);
    list.append(item);
  }
  box.append(list,el('p','The rate divides first meaningful tool actions within 30 minutes by all filtered opens from that source, including read-only pages. Your visits and suspicious bursts can still count.','gr-note'));
  const fewest=Math.min(...sources.filter(s=>s.rate!==null).map(s=>s.opens));
  if(fewest<20)box.append(el('p','Small sample · With '+units(fewest,'opens')+
    ', one action changes the rate by '+fmt(100/fewest)+' percentage points.','gr-note'));
  parent.append(box);
}

function visitPanel(session,request){
  const output=el('div'),note=el('p',null,'gr-note');
  note.setAttribute('role','status');
  const refresh=button('Refresh visits',load);
  const panel=disclosure('Returning browsers and second tools · UTC',refresh,note,output);
  panel.className='gr-visits';
  const coverage=r=>[r.current?'Today':'',r.limited?'Limited':''].filter(Boolean).join(' · ');
  let loaded=false;
  async function load(){
    if(refresh.disabled || session.signal.aborted)return;
    refresh.disabled=true;
    note.textContent='Reading daily tool visits…';
    output.replaceChildren();
    try{
      const [{visitDays},data]=await Promise.all([import('./visit-days.mjs'),request('/admin/visit-days',session)]);
      if(session.signal.aborted)return;
      const {days,totals}=visitDays(data);
      const latest=days[0],limited=days.filter(r=>r.limited).length;
      note.textContent=latest?'Latest 30 UTC days · '+units(days.length,'recorded dates')+
        (latest.current?' · Today is in progress':'')+(limited?' · '+limited+' with reduced coverage':'')+
        '. The Pacific dates and filters below do not apply.':
        'No visits recorded yet. Counting starts with this feature. Earlier traffic cannot supply these figures.';
      if(latest){
        const answer=el('div',null,'gt-summary');
        const sources=el('dl');
        for(const r of totals){
          const item=el('div');
          item.append(el('dt',engines[r.key]??'Other or unknown'),
            el('dd',units(r.starts,'starts')+' · '+units(r.seconds,'second tools')));
          sources.append(item);
        }
        answer.append(el('span',[latest.day+' UTC',coverage(latest)].filter(Boolean).join(' · ')),
          el('strong',fmt(latest.returning)+' returning · '+fmt(latest.first)+' first seen'),
          el('span',units(latest.starts,'starts')+' · '+units(latest.seconds,'second tools')));
        output.append(answer,el('p','The first tool open per browser each UTC day counts once. A saved earlier date means returning. Clearing storage can make a returning browser look new.','gr-note'),
          el('strong','All recorded dates · source of the first tool'),sources,
          el('p','A start opens a 30-minute window in one tab. A new search starts another. The first different tool counts once for the starting source, on the day it opens. That can be after midnight.','gr-note'),
          disclosure('Daily figures · tool visits',table('Tool visits · UTC',
            ['UTC date','First seen','Returning','Starts','Second tools','Coverage'],
            days.map(r=>[r.day,fmt(r.first),fmt(r.returning),fmt(r.starts),fmt(r.seconds),coverage(r)||'Recorded']))));
      }
      output.append(disclosure('Coverage and privacy',
        el('p','The browser keeps a date and a temporary tab marker. This report stores daily totals with no visitor ID. The same browser can count on several dates.'),
        el('p','Known automation, owner matches, reloads and history visits are excluded. Blocked storage can prevent counting. Limited days omit periods of reduced D1 usage. Missing dates have no recorded figures. No earlier visits were reconstructed.')));
      loaded=true;
    }catch(error){
      if(session.signal.aborted)return;
      if([401,403].includes(error.status))return session.lock();
      note.textContent='Visit totals unavailable. Try refreshing this report.';
    }finally{if(!session.signal.aborted)refresh.disabled=false;}
  }
  panel.addEventListener('toggle',()=>{if(panel.open&&!loaded)load();},{signal:session.signal});
  return panel;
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
  referralRates(parent,rows);
  const dayColumns=['Pacific date',...Object.values(sourceMeasures), 'Coverage'];
  if(google)dayColumns.push('Web clicks','Web impressions');
  parent.append(disclosure('Daily figures · '+engine,table(engine+' · Pacific dates',dayColumns,
    rows.toReversed().map(r=>{
      const sample=r[key], pending=r.pending?'Pending':'—';
      return [r.day,fmt(sample?.total),fmt(sample?.opens),fmt(sample?.actions),!sample?'—':r.current?'Today':r.partial?'Partial':'Complete',
        ...(google?[r.clicks==null?pending:fmt(r.clicks),r.impressions==null?pending:fmt(r.impressions)]:[])];
    }))));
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

const signed=n=>(n>0?'+':'')+fmt(n);
const pair=(a,b)=>fmt(a)+' → '+fmt(b);
const fullRange=p=>p.start===p.end?p.start:p.start+' to '+p.end;

function growthSummary(root,model){
  const {all,rows,gain,loss,fresh,lost,both,periods}=model;
  const {before,after,change}=all;
  const summary=el('div',null,'gt-summary');
  const breadth=key=>rows.filter(r=>r[key].kept>0).length;
  const {partial,prefix}=model.hide?adjustment(before,after):{prefix:''};
  summary.append(el('strong',prefix+
    pair(before.kept,after.kept)+' opens'+(partial?'':' ('+signed(change)+')')),
    el('span',pair(breadth('before'),breadth('after'))+' active tools · '+fmt(gain.length)+' gained · '+fmt(loss.length)+' lost opens'));
  if(model.hide){
    summary.append(el('span',impact(before,after)));
    if(partial)summary.append(el('strong','Unchecked visits remain in the comparison. Changes may reflect differences in coverage.'));
  }
  const compare=periods.every(p=>p.measured);
  if(compare){
    summary.append(el('span','First meaningful actions '+pair(before.keptActions,after.keptActions)));
  }else{
    summary.append(el('span','First meaningful actions '+pair(before.keptActions,after.keptActions)+
      ' · A period with incomplete tracking dates has no action total.'));
  }
  if(model.hide && (before.keptActions!=null || after.keptActions!=null))
    summary.append(el('span','Actions before hiding my traffic '+pair(recordedActions(before),recordedActions(after))+' · Hidden '+
      pair(...[before,after].map(p=>p.keptActions==null?null:p.mine.actions))));
  root.append(summary);
  const counts=(min,max)=>['before','after'].map(key=>rows.filter(r=>r[key].kept>=min && r[key].kept<=max).length);
  const activity=table('Number of tools by opens after checks',['Opens per tool','Earlier','Later'],[
    ['1',...counts(1,1)],['2–3',...counts(2,3)],['4–9',...counts(4,9)],['10+',...counts(10,Infinity)]
  ]);
  const contribution=table('Where the change came from',['Tools active','Tools','Net opens'],
    [['Later only',fresh],['Earlier only',lost],['Both periods',both]]
      .map(([label,group])=>[label,fmt(group.length),signed(sum(group,'change'))]));
  const detail=disclosure('How widely did traffic spread?',
    el('p',units(gain.length,'tools')+' added '+fmt(sum(gain,'change'))+' opens. '+units(loss.length,'tools')+
      ' lost '+fmt(-sum(loss,'change'))+'. Of the '+fmt(fresh.length)+' tools active only in the later period, '+
      fmt(fresh.filter(r=>r.after.kept===1).length)+' had just one open.'),
    contribution,activity);
  const coverage=p=>fmt(p.actionOpens)+' of '+fmt(p.opens);
  detail.append(el('p','Action tracking covered '+coverage(before)+' earlier opens and '+coverage(after)+
    ' later opens, before traffic checks or owner exclusions. Read-only pages can lack controls. Actions use the time of the action, which may be on a later date.'));
  if(model.hide)detail.append(dailyGrowth(all.daily,true));
  root.append(detail);
}

function toolDetails(item,row,model){
  const link=el('div',null,'gt-links');
  link.append(catalogueLink(model.catalogById.get(row.id),row.title));
  if(row.sections){
    for(const section of row.sections){
      if(!section.row)continue;
      const line=el('div');
      const {before,after}=section.row;
      line.append(section.id===row.id?section.name:catalogueLink({...model.catalogById.get(section.id),title:section.name},section.name),
        ' · '+pair(before.kept,after.kept)+' opens · '+pair(before.keptActions,after.keptActions)+' actions');
      link.append(line);
    }
  }
  const details=table('Daily counts · '+row.title+' · UTC',
    ['Day',...openColumns,...(model.hide?['My opens','Opens shown']:[]),
      ['Covered','Eligible opens with action tracking, before traffic checks'],'Actions after checks',
      ...(model.hide?['My actions','Actions shown','All tools · owner check']:[]),'Checks'],
    row.daily.map((r,i)=>[model.days[i],...openValues(r),...(model.hide?[fmt(r.mine?.opens??0),fmt(r.kept)]:[]),
      fmt(r.actionOpens),fmt(recordedActions(r)),...(model.hide?[fmt(r.keptActions==null?null:r.mine?.actions??0),
        fmt(r.keptActions),coverage(model.all.daily[i])]:[]),ruleName(r)]));
  item.append(link,details);
}

function growthRanking(root,model){
  const controls=el('div',null,'gt-filters');
  const search=el('label','Find a tool or section'),query=el('input');
  query.type='search';
  query.autocomplete='off';
  search.append(query);
  const filter=select('Show',[
    ['all','All recorded tools'],['distributed','Distributed traffic'],['gain','Gained opens'],['loss','Lost opens'],['fresh','Later only'],
    ['lost','Earlier only'],['both','Active in both'],['actions','Later actions'],['repeat','Actions in both'],
    ...(model.hide?[['hidden','With hidden traffic']]:[])
  ]);
  const sort=select('Rank by',[
    ['gain','Largest gain'],['loss','Largest drop'],['opens','Later opens'],['actions','Later actions'],['name','Tool name']
  ]);
  const scope=el('p',null,'gr-note'),list=el('div',null,'gt-list');
  scope.setAttribute('role','status');
  list.tabIndex=0;
  list.setAttribute('role','region');
  list.setAttribute('aria-label','Growth by tool results');
  const clear=button('Reset',()=>{
    query.value='';
    filter.pick.value='all';
    sort.pick.value='gain';
    draw();
  });
  controls.append(search,filter.field,sort.field,clear);
  const max=Math.max(1,...model.rows.map(r=>Math.abs(r.change)));
  function draw(){
    const rows=rankedGrowth(model.rows,query.value,filter.pick.value,sort.pick.value);
    scope.textContent=rows.length?
      units(rows.length,'tools')+' · '+pair(sum(rows.map(r=>r.before),'kept'),sum(rows.map(r=>r.after),'kept'))+
      ' opens ('+signed(sum(rows,'change'))+') · Expand a tool for daily and section counts.':
      'No tools match these filters.';
    list.hidden=!rows.length;
    list.replaceChildren();
    const heading=el('div',null,'gt-head');
    for(const label of ['Tool','Opens','Change','First actions'])heading.append(el('span',label));
    list.append(heading);
    for(const row of rows){
      const item=el('details'),head=el('summary');
      const diff=el('span',null,'gt-diff');
      const stripe=el('i');
      stripe.style.width=100*Math.abs(row.change)/max+'%';
      if(row.change<0)diff.classList.add('gt-loss');
      diff.append(stripe,el('b',signed(row.change)));
      const opens=el('span',pair(row.before.kept,row.after.kept));
      const actions=el('span',pair(row.before.keptActions,row.after.keptActions));
      opens.prepend(el('small','Opens '));
      actions.prepend(el('small','First actions '));
      const title=el('span',row.title);
      if(model.hide){
        const counts=[row.before,row.after].map(r=>r.mine?.opens??0);
        if(counts.some(Boolean))title.append(el('em','Hidden opens '+pair(...counts),'gt-hidden'));
      }
      head.append(title,opens,diff,actions);
      item.append(head);
      item.ontoggle=()=>{
        if(item.open && item.childElementCount===1)toolDetails(item,row,model);
      };
      list.append(item);
    }
    list.scrollTop=0;
  }
  query.oninput=filter.pick.onchange=sort.pick.onchange=draw;
  root.append(controls,scope,list);
  draw();
}

// Use an independent request so a missing tool archive cannot hide the main
// chart. A custom comparison may reach dates outside the chart's visible range.
function growthBreakdown(root,session,request,catalog,drawer,state){
  const controls=el('form',null,'gr-controls');
  const duration=el('label','Days per period'),size=el('input');
  Object.assign(size,{type:'number',min:'1',max:'365',step:'1',required:true});
  duration.append(size);
  const end=el('label','Last complete day · UTC'),date=el('input');
  Object.assign(date,{type:'date',min:'2026-01-01',required:true});
  end.append(date);
  const compare=el('button','Compare');
  compare.type='submit';
  const reset=button('Use chart dates',()=>apply(defaults));
  controls.append(duration,end,compare,reset);
  const status=el('p',null,'gr-note'),body=el('div');
  status.setAttribute('role','status');
  root.append(el(drawer?'h5':'h4','Growth by tool'),controls,status,body);
  let serial=0,defaults;
  function clear(){
    serial++;
    body.replaceChildren();
    compare.disabled=false;
    status.textContent='';
  }
  controls.oninput=()=>{
    clear();
    status.textContent='Choose Compare to load these dates.';
  };
  function apply(query){
    size.value=String(query.days/2);
    date.value=query.through;
    controls.requestSubmit();
  }
  controls.onsubmit=async e=>{
    e.preventDefault();
    clear();
    const id=serial,query={days:2*size.valueAsNumber,through:date.value};
    state.comparison={...query};
    if(state.mine)query.mine='hide';
    status.textContent='Reading saved tool counts…';
    compare.disabled=true;
    try{
      const packet=await request('/admin/growth-tools?'+new URLSearchParams(query),session);
      if(session.signal.aborted || serial!==id)return;
      const model=growthTools(packet,query,catalog);
      if(model.missing){
        status.textContent=units(model.missing,'days')+' missing from the tool archive. Try a different end date or a shorter period.';
        return;
      }
      status.textContent=model.periods.map(fullRange).join(' vs ')+' · UTC · Opens and first actions after traffic checks'+
        (model.hide?' with matches hidden.':'.');
      if(model.mixed)body.append(el('strong','The traffic checks changed during these dates. Compare cautiously or select dates with one rule.'));
      growthSummary(body,model);
      if(query.days>2)body.append(button('Compare the last two days',()=>apply({days:2,through:query.through})));
      body.append(el('p','Sections count under their current tool. Earlier → later. A dash means unavailable. A zero means measured with no events.','gr-note'));
      growthRanking(body,model);
    }catch(error){
      if(session.signal.aborted || serial!==id)return;
      if([401,403].includes(error.status))return session.lock();
      body.replaceChildren();
      status.textContent=query.mine?'Owner check unavailable for this breakdown. Try Compare again or clear Hide my traffic.':
        'Could not read the tool breakdown. Check the dates and try Compare again.';
    }finally{
      if(serial===id)compare.disabled=false;
    }
  };
  return rows=>{
    clear();
    root.hidden=!rows;
    if(!rows)return;
    defaults=comparisonDates(rows);
    reset.disabled=!defaults;
    if(state.comparison || defaults)apply(state.comparison??defaults);
    else{
      size.value='1';
      date.value=rows.findLast(r=>!r.current)?.day??'';
      status.textContent='No consecutive complete days with the same traffic checks in the chart. Select another end date to compare saved days.';
    }
  };
}

// A display preference only. Do not store traffic, dates or account data.
const hideKey='coolcode:admin:growth:hide';
function hideTraffic(controls,session,reload){
  const label=el('label',null,'gr-hide'),box=el('input');
  box.type='checkbox';
  box.autocomplete='off';
  try{box.checked=localStorage.getItem(hideKey)==='1';}catch{}
  label.append(box,'Hide my traffic');
  controls.append(label);
  const sync=on=>{
    if(box.checked===on)return;
    box.checked=on;
    reload();
  };
  box.onchange=()=>{
    try{
      if(box.checked)localStorage.setItem(hideKey,'1');
      else localStorage.removeItem(hideKey);
    }catch{}
    window.dispatchEvent(new CustomEvent(hideKey,{detail:box.checked}));
    reload();
  };
  const options={signal:session.signal};
  window.addEventListener(hideKey,e=>sync(e.detail===true),options);
  window.addEventListener('storage',e=>{
    if(e.key===hideKey || e.key===null)sync(e.newValue==='1');
  },options);
  return box;
}

function reportPanel(parent,session,request,kind,drawer,catalog){
  const search=kind==='search-referrals';
  const box=el('div',null,'gr-panel');
  box.hidden=true;
  box.id=(drawer?'dd-':'')+kind+'-report';
  const title=el(drawer?'h4':'h3',search?'Google and other search referrals':'Tool growth after traffic checks');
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
  box.append(title);
  if(search)box.append(visitPanel(session,request));
  box.append(controls,note,switches,output);
  const tools=el('div',null,'gt-panel');
  const updateTools=search?null:growthBreakdown(tools,session,request,catalog,drawer,state);
  const hide=search?null:hideTraffic(controls,session,()=>{
    if(!box.hidden)load(true);
    else{
      started=false;
      serial++;
      updateTools(null);
    }
  });
  if(updateTools)box.append(tools);
  parent.append(box);
  function draw(){
    if(!model)return;
    actions.forEach((b,i)=>b.setAttribute('aria-pressed',String(Object.keys(fields)[i]===key)));
    output.replaceChildren();
    if(search)renderSearch(output,model,key,state);
    else renderGrowth(output,model,key,state);
  }
  async function load(preserve=false){
    if(session.signal.aborted)return;
    const id=++serial;
    started=true;
    const query={days:Number(pick.value),through:end.value};
    if(hide?.checked)query.mine='hide';
    if(preserve!==true)state.comparison=null;
    const url='/admin/'+kind+'?days='+query.days+(query.through?'&through='+encodeURIComponent(query.through):'')+
      (query.mine?'&mine=hide':'');
    refresh.disabled=true;
    note.textContent='Reading daily figures…';
    switches.hidden=true;
    output.replaceChildren();
    model=null;
    updateTools?.(null);
    try {
      const [data,history]=await Promise.all([request(url,session),search?loadSearchHistory(session).catch(err=>{
        if([401,403].includes(err.status))throw err;
        return null;
      }):null]);
      if(id!==serial || session.signal.aborted)return;
      model=search?searchDays(data,query,history):growthDays(data,query);
      if(preserve!==true)state.day=state.searchDay=null;
      state.mine=query.mine?data.mine:null;
      switches.hidden=false;
      note.textContent=data.from+' to '+data.through+' · '+(search?'Pacific time':'UTC')+' · Independent of the main traffic filter.';
      if(state.mine){
        const match=state.mine.current?'This IP matches a rule. ':'No active rule for this IP. Saved matches still apply. ';
        const prompt=state.mine.retro===false?'Open Admin from a connection marked in My traffic to estimate recent history. ':'';
        note.append(el('span',(match+prompt).trim(),'gr-match'));
      }
      if(!search){
        const settings=el('a','My traffic settings');
        settings.href='#my-traffic';
        note.append(' ',settings);
      }
      draw();
      updateTools?.(model);
    }catch(error){
      if(session.signal.aborted)return;
      if([401,403].includes(error.status))return session.lock();
      if(id!==serial)return;
      note.textContent=query.mine?'Owner check unavailable. Refresh or clear Hide my traffic to see the original counts.':
        'Could not read this period. Check the end date and refresh.';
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

export function dailyReports(parent,session,request,catalog,drawer=false){
  const panels=['growth','search-referrals'].map(kind=>reportPanel(parent,session,request,kind,drawer,catalog));
  return kind=>panels.map(activate=>activate(kind)).includes(true);
}
