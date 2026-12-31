import {privateRequest} from './stats.mjs';
import {firstDay} from './edge-model.mjs';
import {patterns,toolLabel,fortnight,captures,filtered,identity,describe} from './pattern-monitor.mjs';
import {renderReplay} from './pattern-replay.mjs';
import {renderRhythm} from './rhythm-charts.mjs';
import {renderStudy} from './study-charts.mjs';
import {renderWatch} from './watch-charts.mjs';
import {validateHttpCase} from './http-case-model.mjs';
import {caseViewer} from './distributed-case.mjs';
import {casePicker} from './http-case-picker.mjs';

const $=name=>document.getElementById('cp-'+name);
const today=()=>new Date().toISOString().slice(0,10);
const clock=(ms,day)=>ms===Date.parse(day)+86400000?'24:00':new Date(ms).toISOString().slice(11,16);
const el=(tag,text,cls)=>{
  const x=document.createElement(tag);
  if (text!=null) x.textContent=text;
  if (cls) x.className=cls;
  return x;
};
function button(text,action) {
  const b=el('button',text);
  b.type='button';
  b.onclick=action;
  return b;
}
const matches=n=>n===1?'1 match':n+' matches';
const pairs=Object.entries(patterns).sort(([,a],[,b])=>b.caseId.slice(0,10).localeCompare(a.caseId.slice(0,10)));
const charts={rhythm:renderRhythm,study:renderStudy,watch:renderWatch};

export function initializePatterns(session) {
  const {signal}=session;
  const panel=$('panel'),date=$('date'),name=$('name'),kind=$('kind');
  let days=[],cases=[],selected='',replay='',cleanup,serial=0,timer,follow=true;
  let fresh=new Set();
  const http=casePicker($('http-picker'),(item,caption)=>{
    const capture=days.find(row=>row.day===item.day);
    const state=capture.closed?'Closed':'Provisional';
    caption.append(el('strong',state+' · Through '+clock(capture.through,item.day)+' UTC'));
  });
  function showDistributed(items,range) {
    const box=$('distributed-chart');
    if(!items?.length){
      box.textContent='No distributed cases returned for this date range.';
      return;
    }
    try {
      const rows=items.map(row=>{
        const start=Date.parse(row.day)/60000,bins=Array(96).fill(0);
        if(row.day<range.start||row.day>range.end||!Number.isInteger(start)||
           row.first<start||row.last>=start+1440||row.last<row.first)throw Error('Case outside interval');
        for(const [at,n] of row.timeline){
          const i=(at-start)/15;
          if(!Number.isInteger(i)||i<0||i>=96||bins[i]||!Number.isSafeInteger(n)||n<1)throw Error('Invalid interval');
          bins[i]=n;
        }
        if(bins.reduce((sum,n)=>sum+n,0)!==row.opens||
           row.tools.reduce((sum,tool)=>sum+tool.opens,0)!==row.opens)throw Error('Incomplete case');
        return {...row,bins};
      });
      caseViewer(box,rows,(row,note)=>{
        note.textContent=clock(row.first*60000,row.day)+'–'+clock(row.last*60000,row.day)+
          ' UTC · '+row.tools.length+' tools · Reported browser '+row.browser+
          (row.day===today()?' · Today so far':'');
      },15);
    } catch {
      box.textContent='Could not verify the distributed cases. Refresh to retry.';
    }
  }
  function showHttpCases() {
    const status=$('http-status');
    try {
      const captures=days.filter(row=>Object.hasOwn(row,'httpCases'));
      const ids=new Set();
      const items=captures.flatMap(row=>row.httpCases.map(item=>{
        validateHttpCase(item,row.day,row.day);
        if(ids.has(item.id))throw Error('Duplicate HTTP case');
        ids.add(item.id);
        return item;
      }));
      http.update(items);
      const count=captures.filter(row=>row.httpCases.length).length;
      status.textContent=(count?'Cases on '+count+(count===1?' date':' dates'):'No HTTP cases returned')+
        ' · '+days[0].day+' to '+days.at(-1).day+' UTC';
    } catch {
      http.clear();
      status.textContent='Could not verify the HTTP cases. Refresh to retry.';
    }
  }
  date.min=firstDay;
  date.max=date.value=today();
  for(const [key,p] of pairs) {
    kind.add(new Option(p.label,key));
    $('rules').append(el('b',p.label),el('p',p.rule));
  }
  function showCase(key,jump=false) {
    cleanup?.();
    replay=key;
    const p=patterns[key],c=cases.find(v=>v.id===p.caseId);
    for(const b of $('choices').children)b.setAttribute('aria-pressed',String(b.value===key));
    $('caption').textContent=c?p.name+' · '+c.day+' UTC · '+p.label:'This case could not be loaded. Refresh to try again.';
    $('compare').hidden=!c;
    const draw=charts[p.chart]??renderReplay;
    if(c)cleanup=draw($('chart'),c);
    if(jump){
      $('caption').tabIndex=-1;
      $('caption').focus({preventScroll:true});
      $('caption').scrollIntoView({block:'start'});
    }
  }
  function showCases(items) {
    cases=items;
    $('choices').replaceChildren(...pairs.map(([key,p])=>{
      const b=button(null,()=>showCase(key,true));
      b.value=key;
      b.disabled=!cases.some(c=>c.id===p.caseId);
      b.append(el('b',p.name),el('span',b.disabled?'Unavailable':p.label));
      return b;
    }));
    const available=pairs.filter(([,p])=>cases.some(c=>c.id===p.caseId));
    if(available.length)showCase(available.find(([k])=>k===replay)?.[0]||available[0][0]);
    else {
      cleanup?.();
      $('compare').hidden=true;
      $('caption').textContent='No reviewed cases returned. Refresh to retry.';
    }
  }
  function card(day,s) {
    const box=el('article',null,'cp-hit');
    if(!s.active)box.classList.add('cp-earlier');
    const now=fresh.has(identity(day.day,s));
    const state=s.active?(day.closed?'Final match':'Matches so far'):'Earlier only';
    box.append(el('b',(now?'New · ':'')+state,'cp-state'),el('h4',[s.family,s.other].filter(Boolean).join(' and ')),
      el('strong',patterns[s.kind].label+' · '+toolLabel(s)),el('p',describe(s)));
    const dateTime=t=>clock(t,day.day);
    const timing=s.firstSeen===s.lastSeen?'Matching check at '+dateTime(s.firstSeen):
      'First matching check '+dateTime(s.firstSeen)+' · Last '+dateTime(s.lastSeen);
    box.append(el('small',timing+' UTC'));
    if(!s.active)box.append(el('small','The latest check no longer meets this rule.'));
    if(cases.some(c=>c.id===patterns[s.kind].caseId))
      box.append(button('Replay '+patterns[s.kind].name+' · '+patterns[s.kind].label,()=>showCase(s.kind,true)));
    return box;
  }
  function render() {
    const shown=filtered(days,kind.value,name.value);
    const active=shown.find(d=>d.day===selected)||shown.at(-1);
    const hits=shown.filter(d=>d.signals.length).length,recorded=shown.filter(d=>!d.missing).length;
    const match=patterns[kind.value], early=shown.some(d=>d.beforeStart);
    $('overview').textContent=(early&&!recorded?'No captures for this rule':hits+' of '+recorded+' captured days with matches')+
      ' · '+shown[0].day+' to '+shown.at(-1).day+' UTC';
    const rule=$('rule');
    rule.hidden=!match;
    rule.replaceChildren();
    if(match){
      rule.append(el('span',match.rule));
      if(match.from && shown[0].day<=match.from)
        rule.append(el('strong',' Monitoring started '+(match.partialStart?'partway through ':'on ')+match.from+' UTC. Earlier dates are excluded.'));
      if(cases.some(c=>c.id===match.caseId))
        rule.append(button('Replay '+match.name+' · '+match.label,()=>showCase(kind.value,true)));
    }
    const scale=Math.max(1,...shown.map(d=>d.signals.length));
    const previousFocus=$('days').contains(document.activeElement)?document.activeElement.value:null;
    $('days').replaceChildren(...shown.map(day=>{
      const count=day.signals.length;
      const b=button(null,()=>{selected=day.day;render();});
      b.value=day.day;
      b.setAttribute('aria-label',day.day+' UTC · '+(day.beforeStart?'Before monitoring':day.missing?'No capture':matches(count)));
      b.setAttribute('aria-pressed',String(day===active));
      const bar=el('i');
      bar.style.height=Math.round(count/scale*28)+'px';
      b.append(el('b',day.missing?'—':count),bar,el('span',day.day.slice(5).replace('-','/')));
      return b;
    }));
    if(previousFocus)[...$('days').children].find(b=>b.value===previousFocus)?.focus({preventScroll:true});
    const list=$('matches');
    const label=[active.day+' UTC'];
    if(active.beforeStart)label.push('Before monitoring');
    else if(active.missing)label.push('No capture');
    else {
      label.push(active.closed?'Closed':'Through '+clock(active.through,active.day),matches(active.signals.length));
      if(active.sampled)label.push('Sampled');
      if(active.closed&&active.partial)label.push('Partial coverage');
    }
    list.replaceChildren(el('h4',label.join(' · ')));
    if(active.beforeStart)list.append(el('p','This rule was not running yet. Earlier dates are excluded.'));
    else if(active.missing)list.append(el('p','No capture is available for this date. Check another day.'));
    else if(!active.signals.length)list.append(el('p','No matches for this selection. Try another date or filter.'));
    else {
      const grid=el('div',null,'cp-grid');
      grid.append(...active.signals.map(s=>card(active,s)));
      list.append(grid);
    }
  }
  function schedule() {
    clearTimeout(timer);
    if(!signal.aborted && follow && panel.open && !document.hidden)
      timer=setTimeout(()=>load(today(),true),240000);
  }
  async function load(end,auto=false) {
    if(signal.aborted || !panel.open || document.hidden)return;
    clearTimeout(timer);
    const id=++serial;
    date.max=today();
    date.value=end;
    if(!auto)$('status').textContent='Reading private checks…';
    try {
      const range=fortnight(end);
      const query=new URLSearchParams(range);
      const skip=auto && cases.length===pairs.length;
      if(skip)query.set('cases','0');
      const packet=await privateRequest('/admin/patterns?'+query,session);
      if(signal.aborted || id!==serial)return;
      const rows=captures(packet,range);
      const prior=new Set(days.flatMap(d=>d.signals.map(s=>identity(d.day,s))));
      fresh=new Set(auto && days.length?rows.flatMap(d=>d.signals.map(s=>identity(d.day,s))).filter(key=>!prior.has(key)):[]);
      const oldEnd=days.at(-1)?.day;
      if(!auto || !selected || selected===oldEnd)selected=end;
      days=rows;
      showDistributed(packet.distributedCases,range);
      showHttpCases();
      const names=new Set(days.flatMap(d=>d.signals.flatMap(s=>[s.family,s.other].filter(Boolean))));
      const oldName=name.value;
      name.replaceChildren(new Option('All matching names',''),...[...names].sort().map(v=>new Option(v,v)));
      if(names.has(oldName))name.value=oldName;
      if(!skip && (!replay || cases.length!==pairs.length || packet.cases.length!==pairs.length))showCases(packet.cases);
      const last=days.findLast(d=>!d.missing);
      const status=[follow?'Auto-refresh on · Every 4 minutes':'Viewing history · Select Today to resume'];
      if(last)status.push('Latest capture through '+last.day+' '+clock(last.through,last.day)+' UTC');
      if(fresh.size)status.unshift(fresh.size+' new '+(fresh.size===1?'match':'matches')+' across all filters');
      $('status').textContent=status.join(' · ');
      render();
      $('results').hidden=false;
    } catch(error) {
      if(signal.aborted || id!==serial)return;
      if([401,403].includes(error.status))return session.lock();
      $('status').textContent=(error.status===429?'Reporting limit reached.':'Could not read the private checks.')+
        (days.length?' Showing the previous capture.':'')+' Refresh to retry.';
    } finally {
      if(id===serial)schedule();
    }
  }
  const bind=(node,event,callback)=>node.addEventListener(event,callback,{signal});
  const choose=()=>{if(date.validity.valid){follow=date.value===today();load(date.value);}};
  bind($('compare'),'click',()=>{
    if(!replay || !days.length)return;
    kind.value=replay;
    name.value='';
    const latest=filtered(days,replay,'').findLast(d=>d.signals.length);
    selected=latest?.day??days.at(-1).day;
    render();
    kind.focus({preventScroll:true});
    $('calendar').scrollIntoView({block:'start'});
  });
  bind(date,'change',choose);
  bind($('range'),'submit',e=>{e.preventDefault();choose();});
  bind($('today'),'click',()=>{follow=true;load(today());});
  for(const field of [name,kind])bind(field,'change',()=>{if(days.length)render();});
  function visible() {
    clearTimeout(timer);
    if(panel.open && !document.hidden)load(follow?today():date.value,days.length>0);
  }
  bind(panel,'toggle',visible);
  bind(document,'visibilitychange',visible);
  signal.addEventListener('abort',()=>{
    ++serial;
    clearTimeout(timer);
    cleanup?.();
    http.clear();
    $('http-status').replaceChildren();
    $('distributed-chart').replaceChildren();
    cleanup=null;
    days=[];cases=[];fresh.clear();
    for(const id of ['days','overview','rule','status','matches','choices','caption','chart','rules'])$(id).replaceChildren();
    for(const field of [name,kind])field.length=1;
    $('results').hidden=true;
    $('compare').hidden=true;
  },{once:true});
  if(panel.open)visible();
}
