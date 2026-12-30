// The Worker chooses the mode. Read its saved account totals only when
// requested. Neither opening this view nor leaving it open runs analytics.
const minute=60000, dayMs=1440*minute;
const iso=t=>new Date(t).toISOString().slice(0,10);
const clock=t=>new Date(t).toISOString().slice(11,16);
const number=new Intl.NumberFormat('en-CA');
const fmt=n=>n==null?'—':number.format(n);
const limits=[['rowsRead','Rows read',5000000],['rowsWritten','Rows written',100000]];
const modes={normal:'Normal',low:'Low usage',reserve:'Reserve'};
const changes=[['lowAt','Low usage'],['reserveAt','Reserve'],['burstAt','Surge']];
const count=n=>Number.isSafeInteger(n) && n>=0;
const check=valid=>{if(!valid)throw Error('Invalid D1 report');};

export function budgetSummary(data,elapsed=0){
  const now=Date.parse(data?.now);
  check(Number.isFinite(now) && data.today===iso(now) && Array.isArray(data.days) && data.days.length<=7);
  const seen=new Set();
  const days=data.days.map(row=>{
    const start=Date.parse(row?.day);
    check(Number.isFinite(start) && iso(start)===row.day && start<=now &&
      !seen.has(row.day) && Object.hasOwn(modes,row.mode));
    seen.add(row.day);
    for(const field of ['checked','lowAt','reserveAt','burstAt']){
      const t=row[field];
      check(t==null || (count(t) && t>=start && t<start+dayMs && t<=now));
    }
    for(const [field] of limits)check(row[field]==null || count(row[field]));
    return row;
  }).sort((a,b)=>b.day.localeCompare(a.day));
  const at=now+Math.max(0,elapsed);
  const today=days.find(row=>row.day===iso(at));
  const complete=today?.checked!=null && limits.every(([key])=>today[key]!=null);
  const expires=complete?Math.min(today.checked+35*minute+1,Date.parse(today.day)+dayMs):0;
  const status=!complete?'missing':at>=expires?'stale':today.mode;
  const usage=limits.map(([key,label,limit])=>{
    const used=today?.[key]??null;
    return {label,limit,used,left:used==null?null:Math.max(0,limit-used)};
  });
  return {status,today,days,usage,expiresIn:Math.max(0,expires-at)};
}

function el(tag,text,cls){
  const node=document.createElement(tag);
  if(text)node.textContent=text;
  if(cls)node.className=cls;
  return node;
}

function figures(usage){
  const grid=el('dl');
  for(const {label,limit,used,left} of usage){
    const item=el('div');
    item.append(el('dt',label),el('dd',used==null?'Unavailable':fmt(left)+' left'));
    if(used!=null){
      const bar=el('meter');
      Object.assign(bar,{max:limit,low:.9*limit,high:.97*limit,optimum:0,value:Math.min(used,limit)});
      bar.setAttribute('aria-label',label+' against daily D1 limit');
      const percent=fmt(Math.floor(100*used/limit));
      item.append(bar,el('small',fmt(used)+' of '+fmt(limit)+' · '+percent+'% used'));
    }
    grid.append(item);
  }
  return grid;
}

function events(row){
  return changes.filter(([key])=>row[key]!=null).map(([key,name])=>name+' '+clock(row[key])).join(' · ');
}

function render(target,{status,today,days,usage}){
  const messages={
    missing:['No current D1 reading','The safeguard could not be confirmed for this UTC day. Check the Cloudflare dashboard.'],
    stale:['D1 reading overdue','The last check is over 35 minutes old. Refresh or check the Cloudflare dashboard.'],
    normal:['Normal','No daily restrictions at the last check.'],
    low:['Low usage','Live stats refresh is paused. CoolCode keeps page counts and reduces optional diagnostics.'],
    reserve:['Reserve','Live stats refresh is paused. Only filtered opens count toward new page totals. Other views will be missing.']
  };
  const [title,explanation]=messages[status];
  const note=el('div',null,'d1-state');
  note.dataset.mode=status;
  note.append(el('strong',title),el('span',explanation));
  const output=[note];
  if(today?.checked!=null){
    output.push(el('small','Account estimate · '+today.day+' '+clock(today.checked)+' UTC · Resets at 00:00 UTC'),figures(usage));
  }
  if(today?.burstAt!=null)output.push(el('p','Surge recorded at '+clock(today.burstAt)+' UTC. Some secondary diagnostics were skipped.'));
  const details=el('details');
  details.open=Boolean(target.querySelector('details[open]'));
  details.append(el('summary','Saved checks and rules'),
    el('p','CoolCode checks Cloudflare every 15 minutes and during surges. Figures can lag. Refresh shows the highest usage recorded today across all D1 databases in this account.'),
    el('p','At 90% of either limit with at least an hour left, low usage pauses live stats refresh and trims optional diagnostics. At 97% any time, reserve also skips views that fail the filtered-open rules. Both modes reset at midnight UTC.'),
    el('p','A surge in filtered-out views can also reduce diagnostic detail before either threshold. Page totals continue outside reserve. Earlier counts stay saved.'));
  if(days.length){
    details.append(el('strong','Latest saved reading per day · UTC'));
    const history=el('ul');
    for(const row of days){
      const item=el('li');
      item.append(el('b',row.day),el('span',row.checked==null?'No reading':clock(row.checked)+' · '+modes[row.mode]),
        el('span',fmt(row.rowsRead)+' read · '+fmt(row.rowsWritten)+' written'));
      if(events(row))item.append(el('small',events(row)));
      history.append(item);
    }
    details.append(history);
  }
  output.push(details);
  target.replaceChildren(...output);
}

// Both private placements share one in-memory snapshot per signed-in session.
// The local timeout withdraws an expired reading without making a request.
export function initializeBudget(session,request){
  const panel=document.getElementById('cloudflare-panel');
  const {signal}=session;
  let received=0,loading=false,timer;
  const views=['cloudflare-budget','dd-budget-report'].map(id=>{
    const root=document.getElementById(id);
    root.className='d1-budget';
    const heading=el('div',null,'d1-heading');
    const button=el('button','Refresh safeguard');
    button.type='button';
    button.addEventListener('click',()=>load(true),{signal});
    heading.append(el('strong','D1 safeguard'),button);
    const output=el('div');
    output.setAttribute('role','status');
    root.append(heading,output);
    return {button,output};
  });
  async function load(force=false){
    if(signal.aborted || loading || (!force && received && Date.now()-received<15*minute))return;
    loading=true;
    clearTimeout(timer);
    for(const {button,output} of views){
      button.disabled=true;
      output.textContent='Reading the latest D1 check…';
    }
    try{
      const data=await request('/admin/d1-budget',session);
      if(signal.aborted)return;
      received=Date.now();
      function draw(){
        if(signal.aborted)return;
        const report=budgetSummary(data,Date.now()-received);
        for(const {output} of views)render(output,report);
        if(report.expiresIn)timer=setTimeout(draw,report.expiresIn);
      }
      draw();
    }catch(error){
      received=0;
      if(signal.aborted)return;
      if([401,403].includes(error.status))return session.lock();
      for(const {output} of views)output.textContent='D1 safeguard unavailable. Check the Cloudflare dashboard or try refreshing.';
    }finally{
      loading=false;
      if(!signal.aborted)for(const {button} of views)button.disabled=false;
    }
  }
  panel.addEventListener('toggle',()=>{if(panel.open)load();},{signal});
  document.getElementById('refresh-cloudflare').addEventListener('click',()=>load(true),{signal});
  if(panel.open)load();
  signal.addEventListener('abort',()=>{
    clearTimeout(timer);
    for(const {output} of views)output.replaceChildren();
  },{once:true});
  return load;
}
