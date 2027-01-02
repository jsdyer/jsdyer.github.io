// An independent breakdown of incoming pageviews. No joins to tools or visitors.
export const providers={chatgpt:'ChatGPT',claude:'Claude',perplexity:'Perplexity',gemini:'Gemini',
  copilot:'Microsoft Copilot',grok:'Grok',deepseek:'DeepSeek',mistral:'Le Chat'};
const signals=['ref','tag','both'];
const modes={opens:'Filtered opens',automated:'Detected automation',all:'All arrivals'};
const fmt=n=>n.toLocaleString('en-CA');
const empty=()=>({ref:0,tag:0,both:0,total:0,conflict:0});
const valid=v=>Number.isSafeInteger(v)&&v>=0;
export function aiBreakdown(packet,service='',mode='opens'){
  if(!packet||!Array.isArray(packet.rows)||!Array.isArray(packet.partial)||
    (service&&!Object.hasOwn(providers,service))||!Object.hasOwn(modes,mode))return null;
  const days=new Map(),seen=new Set(),total=empty();
  for(const r of packet.rows){
    if(!r||!/^\d{4}-\d\d-\d\d$/.test(r.day)||!valid(r.opens)||!valid(r.automated))return null;
    const key=[r.day,r.service,r.signal].join('|');
    if(seen.has(key))return null;
    seen.add(key);
    if(!days.has(r.day))days.set(r.day,{day:r.day,partial:r.day===packet.first||packet.partial.includes(r.day),...empty()});
    const row=days.get(r.day);
    const n=mode==='all'?r.opens+r.automated:r[mode];
    if(r.signal==='checked'&&r.service===''&&!r.opens&&!r.automated)continue;
    if(r.signal==='conflict'&&r.service===''){
      row.conflict+=n;
      total.conflict+=n;
      continue;
    }
    if(!Object.hasOwn(providers,r.service)||!signals.includes(r.signal))return null;
    if(service&&r.service!==service)continue;
    for(const result of [row,total]){
      result[r.signal]+=n;
      result.total+=n;
    }
  }
  return {total,days:[...days.values()].sort((a,b)=>b.day.localeCompare(a.day))};
}
function el(tag,text,cls){
  const e=document.createElement(tag);
  if(text!=null)e.textContent=text;
  if(cls)e.className=cls;
  return e;
}
function select(name,options){
  const wrap=el('label',name+' '),field=el('select');
  for(const [key,text] of Object.entries(options))field.add(new Option(text,key));
  wrap.append(field);
  return {wrap,field};
}
export function aiPanel(m,drawer=false,filters={}){
  const box=el('section',null,'ai-panel');
  box.id=drawer?'dd-ai-referrals-report':'ai-referrals-report';
  const intro=el('p',m.from+' – '+m.through+' UTC · These sitewide counts include your own visits, even under Filtered opens. ');
  const link=el('a','See AI assistants without my traffic');
  link.href='#sharing-ai';
  intro.append(link,'.');
  box.append(el('h4','AI referrals'),intro);
  const packet=m.aiSources,check=aiBreakdown(packet);
  if(!check||!check.days.length){
    box.append(el('p',check?'No AI measurement for these dates. Earlier pageviews cannot be reconstructed.':'AI referral data is unavailable. Refresh or try again later.'));
    return box;
  }
  const service=select('AI service',{'':'All AI services',...providers}),mode=select('AI traffic',modes);
  const fields=el('div',null,'ai-fields'),output=el('div');
  if(Object.hasOwn(providers,filters.service))service.field.value=filters.service;
  if(Object.hasOwn(modes,filters.mode))mode.field.value=filters.mode;
  fields.append(service.wrap,mode.wrap);
  output.setAttribute('aria-live','polite');
  const details=el('details');
  details.append(el('summary','How do the signals work?'),
    el('p','The referring site comes from the browser. A source tag is a recognised utm_source value on the original link. A copied link can keep its tag. A visit that has neither signal cannot be identified as AI.'),
    el('p','We skip internal navigation, refreshes and back or forward visits. The AI traffic filter applies only here. All arrivals includes detected automation. A filtered open can still be automated.'),
    el('p','The original referrer chart stays separate. A tag-only visit remains unknown there. Fixed AI categories can include a single arrival, even when a small referring domain is pooled in the original chart. No page, query, IP or visitor ID is stored in this breakdown.'),
    el('p','Only dates with a report from the new counter appear. The first and current UTC dates can be partial. Older scripts, blocked counters and reporting errors can leave gaps.'));
  box.append(fields,output,details);
  function draw(){
    filters.service=service.field.value;
    filters.mode=mode.field.value;
    const {total,days}=aiBreakdown(packet,service.field.value,mode.field.value);
    const heading=el('p',null,'ai-head');
    heading.append(el('strong',fmt(total.total)+' combined'),
      document.createTextNode(' · '+(total.total?fmt(total.tag)+' ('+(100*total.tag/total.total).toFixed(1)+'%) visible only through a tag':'No matched arrivals in this selection')));
    const counts=el('div',null,'ai-counts');
    for(const [key,text] of [['ref','Referrer only'],['tag','UTM only'],['both','Both signals']]){
      const item=el('div',null,'ai-'+key);
      item.append(el('b',fmt(total[key])),el('span',text));
      counts.append(item);
    }
    output.replaceChildren(heading,counts);
    const foot=el('p','Coverage · '+days.length+' of '+m.days+' UTC dates. '+(packet.first?'First recorded '+packet.first+'. ':'')+
      (total.conflict?'Across all AI services, we excluded '+fmt(total.conflict)+
        (total.conflict===1?' arrival':' arrivals')+' with conflicting signals. ':'')+
      'Counts refer to page loads. A tag alone cannot prove who opened the link.','ai-note');
    output.append(foot);
    const table=el('table'),region=el('div',null,'ai-table');
    region.tabIndex=0;
    region.setAttribute('role','region');
    region.setAttribute('aria-label','AI referral counts by UTC date');
    table.append(el('caption',service.field.selectedOptions[0].text+' · '+modes[mode.field.value].toLowerCase()+' by day'));
    const top=table.createTHead().insertRow();
    for(const text of ['UTC date','Referrer only','UTM only','Both','Combined']){
      const h=el('th',text);h.scope='col';top.append(h);
    }
    const tbody=table.createTBody();
    let partial=false;
    for(const row of days){
      const tr=tbody.insertRow(),gap=row.partial||row.day===new Date().toISOString().slice(0,10);
      partial||=gap;
      const h=el('th',row.day+(gap?' *':''));h.scope='row';tr.append(h);
      for(const key of [...signals,'total'])tr.append(el('td',fmt(row[key])));
    }
    region.append(table);output.append(region);
    if(partial)output.append(el('small','* Partial date or a recording problem on that day.'));
  }
  service.field.onchange=mode.field.onchange=draw;
  draw();
  return box;
}
