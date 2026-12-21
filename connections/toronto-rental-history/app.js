(async function () {
  const $ = id => document.getElementById(id);
  const dom = (tag, text, cls) => {
    const el = document.createElement(tag);
    if (text != null) el.textContent = text;
    if (cls) el.className = cls;
    return el;
  };
  const link = (url, title) => Object.assign(dom('a', title), {href:url});
  const button = (label, action) => {
    const el = dom('button', label);
    el.type='button';
    el.onclick = action;
    return el;
  };
  const date = iso => iso?.slice(0,10) || 'unknown';
  const plural = (n, label) => n+' '+label+(n===1?'':'s');
  const url = q => '/buildingreport/?'+new URLSearchParams({city:'toronto',q})+'#lookup';
  const lifts = q => '/elevatordiary/#'+new URLSearchParams({q});
  async function data(path) {
    const abort = new AbortController();
    const timer=setTimeout(()=>abort.abort(),18000);
    try{
      const r=await fetch(path,{signal:abort.signal,credentials:'omit'});
      if(!r.ok)throw Error('Record set unavailable.');
      return await r.json();
    }finally{ clearTimeout(timer); }
  }
  function rows(target,entries,title,format) {
    if(!entries.length)return;
    const details=dom('details'), list=dom('ol');
    details.append(dom('summary',title),list);
    for(const entry of entries)list.append(dom('li',format(entry)));
    target.append(details);
  }
  function fileLine(f){
    const issues=Object.entries(f.deficiencies??{}).map(([k,v])=>v+' '+k).join(', ');
    return f.date+' · '+f.kind+' '+f.id+' · '+f.topic+' · File '+(f.state||'unknown')+
      (issues?' · Deficiencies '+issues:'');
  }
  function visitLine(v){
    return v.date+' · '+(v.score??'No final score')+' · ID '+v.id;
  }
  function liftLine(r){
    return date(r.start)+' to '+date(r.end)+' · Installation '+r.installation;
  }
  function block(title,summary,detail) {
    const bs=dom('div',null,'step');
    bs.append(dom('h3',title),dom('strong',summary),dom('p',detail));
    return bs;
  }
  function panel(site,index) {
    const shell=dom('section',null,'building');
    const v=site.visits[0], previous=site.visits[1];
    const head=dom('div',null,'name');
    const heading=dom('h2',site.address);
    heading.setAttribute('tabindex','-1');
    head.append(dom('span',(index?'B':'A')+'  /  '+site.area),heading);
    const visit=block('Latest RentSafeTO evaluation',v.score==null?'No final score':v.score+' / 100',
      v.date+(previous?' · Previous score '+(previous.score??'unavailable')+' on '+previous.date+'.':'. Only one evaluation here.'));
    rows(visit,site.visits,'All evaluation dates',visitLine);
    const n=site.newer?.length;
    const filed=block('Notices and orders',site.files==null?'Data unavailable':plural(n,'file')+' after the visit',
      site.files==null?'Check the city sources directly.':site.files.length?
        'Latest · '+fileLine(site.files[0])+'.':
        'No exact match in the published files. Other records can exist.');
    if(site.files?.length){
      rows(filed,site.files,'Review '+plural(site.files.length,'dated file'),fileLine);
      filed.append(dom('p','A file and its deficiencies can have different statuses. Dates are issue dates, not repair dates.','caption'));
    }
    filed.append(link(url(site.address),'Open city records →'));
    const first=site.reports[0];
    const cautions={
      missing:['Data unavailable','The elevator data could not be loaded. Check the source before drawing conclusions.'],
      ambiguous:['Check the address','Multiple possible matches. Confirm the building and postal code first.'],
      none:['No exact street match','Check spelling and postal code. Missing reports cannot establish uptime.'],
      check:['Check the report dates','Some records had missing or inconsistent details. Review the source.']
    };
    const elevator=block('Reported elevator outages',...(first?
      [plural(site.reports.length,'report'),'Latest start · '+liftLine(first)+' · '+first.city+' '+first.postal+'.']:
      cautions[site.elevators]));
    rows(elevator,site.reports,'Dates by installation',liftLine);
    elevator.append(link(lifts(site.address),'Check Elevator Diary →'));
    const viewing=dom('div',null,'ask');
    viewing.append(dom('h3','Ask at the viewing'),
      dom('p',n?'What has changed since the '+site.newer[0].date+' '+site.newer[0].kind.toLowerCase()+'? Can I see the latest follow-up?':
        'Are there newer notices or outstanding repairs affecting this building?'),
      dom('p',first?'Which floors does installation '+first.installation+' serve? What is the backup route if it stops?':
        'If the elevator stops, what accessible route is available for this unit?'));
    shell.append(head,visit,filed,elevator,viewing);
    return shell;
  }
  try{
    $('loadstate').textContent='Checking both sets of records…';
    const [{joinRentals,liftIndex,find,restore},city,ontario]=await Promise.all([
      import('./model.mjs?v=1'),data('/buildingreport/data/toronto.json'),
      data('/elevatordiary/data/outages.json').catch(()=>null)
    ]);
    const config=JSON.parse($('connection-samples').textContent);
    const index=liftIndex(ontario), sites=joinRentals(city,index);
    const input=$('address'), list=$('results'), box=$('homes');
    let chosen=[], slot=0, currentMatches=[];
    $('lobby').hidden=false;
    $('checks').textContent='Evaluations checked '+date(city.checked_at)+
      ' · Investigation edition '+date(city.enforcement?.editions?.Investigations)+
      ' · Elevator data '+(index?'checked '+date(ontario.checked_at):'unavailable')+
      '. These are dated records. Confirm current conditions in person.';
    function render(){
      const pair=chosen.length===2;
      $('compare').textContent=pair?'Remove second building':'Add a second building';
      $('compare').disabled=!chosen.length;
      $('print').disabled=!chosen.length;
      box.classList.toggle('pair',pair);
      box.replaceChildren(...chosen.map(panel));
      const anchor=$('permalink');
      anchor.hidden=!chosen.length || chosen.some(s=>!s.id);
      $('copylink').hidden=anchor.hidden || !navigator.clipboard;
      $('copylink').textContent='Copy link';
      if(!anchor.hidden) anchor.href='#'+new URLSearchParams(chosen.map((s,i)=>[i?'b':'a',s.id]));
      else anchor.removeAttribute('href');
      if(!chosen.length)window.showComparison('');
      else if(pair)window.showComparison('Compare the dates at both addresses','Reports can cover different years and numbers of elevators. Use the records to ask questions rather than rank buildings.');
      else {
        const s=chosen[0];
        window.showComparison(s.address, s.files==null?'Investigation records are unavailable.':
          plural(s.newer.length,'city file')+' dated after the latest evaluation on '+s.visits[0].date+'.');
      }
    }
    function choose(site){
      if(chosen[1-slot]===site){$('feedback').textContent='That address is already selected. Choose a different property.';return;}
      $('loadstate').textContent='';
      const focus=slot;
      chosen[slot]=site;
      slot=0;input.value='';search();
      render();
      history.replaceState(null,'',location.pathname+($('permalink').hidden?'':$('permalink').hash));
      box.querySelectorAll('h2')[focus].focus();
    }
    function search(){
      list.replaceChildren();
      currentMatches=find(sites,input.value);
      const n=currentMatches.length;
      list.hidden=!n;
      $('feedback').textContent=!input.value.trim()?(slot?'Choose building B.':'Choose building A, or use an example.') :
        n? 'Choose building '+(slot?'B':'A')+' · '+Math.min(n,8)+' of '+n+' shown.':'No match. Try the street name without a unit number or suffix.';
      for(const s of currentMatches.slice(0,8))list.append(button(s.address+' · '+s.area,()=>choose(s)));
    }
    function load(){
      const hash=location.hash.startsWith('#a=')?location.hash:'';
      chosen=restore(sites,hash||'#a='+config.start);
      $('loadstate').textContent=chosen.length?'':'That selection is unavailable. Choose an address below.';
      slot=0; input.value='';search();render();
    }
    input.oninput=search;
    input.onkeydown=e=>{
      if(e.key==='Enter'&&currentMatches.length===1)choose(currentMatches[0]);
      if(e.key==='Escape'){input.value='';search();}
    };
    for(const example of config.examples) {
      const match=sites.find(s=>s.address===example.toUpperCase());
      if(match)$('suggestions').append(button(example,()=>choose(match)));
    }
    $('compare').onclick=()=>{
      if(chosen.length===2){
        chosen.pop();slot=0;input.value='';search();render();
        history.replaceState(null,'',location.pathname+($('permalink').hidden?'':$('permalink').hash));
      }else{slot=slot?0:1;input.value='';search();$('compare').textContent=slot?'Cancel second choice':'Add a second building';}
      input.focus();
    };
    $('print').onclick=()=>window.print();
    $('copylink').onclick=async()=>{
      const href=$('permalink').href;
      try {
        await navigator.clipboard.writeText(href);
        if(href===$('permalink').href)$('copylink').textContent='Link copied';
      } catch { $('feedback').textContent='Copy the link from “Link to these records” instead.'; }
    };
    window.addEventListener('hashchange',()=>{ if(location.hash.startsWith('#a=')||!location.hash)load(); });
    load();
  }catch{
    $('lobby').hidden=true;
    window.showComparison('');
    $('loadstate').replaceChildren('The comparison could not load. Use the original records below or ',button('retry',()=>location.reload()),'.');
  }
})();
