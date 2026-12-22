(async function(){
  const $=id=>document.getElementById(id);
  const cfg=JSON.parse($('connection-samples').textContent);
  const year=$('ev-year'), make=$('ev-make'), model=$('ev-model'), km=$('ev-km');
  const base='/tariffbench/ontario/', cars='/carbench/data/';
  const amount=c=>new Intl.NumberFormat('en-CA',{currency:'CAD',style:'currency'}).format(c/100);
  const diff=c=>c===0?'No change':amount(Math.abs(c))+(c>0?' less':' more');
  const fill=(target,labels)=>target.replaceChildren(...labels.map(([label,value])=>new Option(label,value)));
  const node=(type,text)=>Object.assign(document.createElement(type),{textContent:text});
  const file=y=>'vehicles-'+y+'.json';
  const state=$('ev-state');
  let token=0, data=[];
  function clear(){
    window.showComparison('');
    $('ev-results').hidden=true;
    $('ev-charge').textContent='—';
    $('ev-recipe').textContent='';
    $('ev-error').textContent='';
    km.removeAttribute('aria-invalid');
    for(const a of ['ev-pm','ev-am','ev-source','ev-data']) $(a).removeAttribute('href');
  }
  async function json(url){
    const r=await fetch(url,{credentials:'omit',signal:AbortSignal.timeout(18000)});
    if(!r.ok) throw Error('Source unavailable.');
    return r.json();
  }
  function failed(){
    clear(); state.replaceChildren('One of the two tools could not load. The dated example is below. ');
    const retry=node('button','Retry');
    retry.onclick=()=>location.reload();state.append(retry);
  }
  try{
    state.textContent='Loading the Canadian ratings and Ontario example…';
    const [{session,vehicles,plans}, engine, catalog, raw]=await Promise.all([
      import('./model.mjs?v=1'),import('/tariffbench/ontario/model.mjs'),json(cars+'index.json'),json(base+'edition.json')
    ]);
    const e=engine.checkEdition(raw);
    const {months}=engine.prepare(engine.sample(e.sample),e);
    if(months.length!==1)throw Error('Sample unavailable.');
    const month=new Intl.DateTimeFormat('en-CA',{month:'long',year:'numeric',timeZone:'UTC'}).format(new Date(e.sample+'-01T00:00Z'));
    const years=catalog.years.map(r=>r.year).filter(y=>Number.isInteger(y) && y>=2012 && y<2100);
    if(!years.length)throw Error('Vehicle index is empty.');
    fill(year,years.map(y=>[y,y]));
    for(const d of cfg.quick){
      const pick=node('button',d+' km');
      pick.onclick=()=>{km.value=d;update();};
      $('ev-quick').append(pick);
    }
    $('ev-print').onclick=()=>window.print();
    function update(){
      clear();
      const v=data.find(x=>x.id===model.value && x.make===make.value);
      if(!v)return;
      const source=catalog.sources[v.source];
      if(!source || !/^https:\/\/open\.canada\.ca\//.test(source.url))return failed();
      let kwh;
      try{kwh=session(v.electric,km.valueAsNumber);}
      catch(error){$('ev-error').textContent=error.message;km.setAttribute('aria-invalid','true');return;}
      let pm,am,delta;
      try{({pm,am,delta}=plans(engine,months,e,kwh));}catch{return failed();}
      const n=pm.bill.sessions, total=pm.bill.total, power=Number((kwh/2).toFixed(2));
      const charge=kwh.toFixed(1)+' kWh';
      $('ev-charge').textContent=charge+' per session';
      $('ev-recipe').textContent=v.electric.toFixed(1)+' kWh/100 km × '+km.valueAsNumber+' km ÷ 100. Average power needed over two hours · '+power+' kW.';
      $('ev-month').textContent=n+' sessions · '+(n*kwh).toFixed(1)+' kWh for the car · '+total.toFixed(2)+' kWh including sample home use.';
      const box=$('ev-bills');
      box.replaceChildren();
      const row=(...cells)=>{
        const r=node('div','');r.className='billrow';r.setAttribute('role','row');
        for (let i=0;i<cells.length;i++){
          const item=cells[i], cell=node('div',item.text??item);
          cell.setAttribute('role',!box.childElementCount?'columnheader':i===0?'rowheader':'cell');
          if(item.low){cell.classList.add('low');cell.append(node('small','Lowest'));}
          r.append(cell);
        }
        box.append(r);
      };
      row('Energy plan','5–7 p.m.','12–2 a.m.','Overnight');
      for(const c of ['tier','tou','ulo']){
        const price=b=>({text:amount(b.cents[c]),low:b.cents[c]===b.cheapest});
        row(engine.names[c],price(pm),price(am),diff(pm.cents[c]-am.cents[c]));
      }
      $('ev-title').textContent='Household electricity charges in '+month;
      $('ev-context').textContent='If you keep the ultra-low overnight plan, the later charge costs '+diff(pm.cents.ulo-am.cents.ulo).toLowerCase()+'. The tiered price stays the same because the total energy stays the same.';
      $('ev-pm').href=base+pm.hash;$('ev-am').href=base+am.hash;
      $('ev-data').href=cars+file(v.year);
      $('ev-source').href=source.url;
      $('ev-record').textContent=source.title+' · '+v.year+' '+v.make+' '+v.model+' · '+v.electric.toFixed(1)+' kWh/100 km combined. Car Bench record '+v.id+' captured '+catalog.capturedAt.slice(0,10)+'.';
      $('ev-rates').textContent='Ontario rates effective '+e.effective+' · checked '+e.reviewed+'. Tier boundary '+months[0].limit+' kWh. Results compare displayed totals rounded to cents. Open either schedule for the hourly calculation.';
      const warning=(Number.isFinite(v.range)&&v.range>0&&km.valueAsNumber>v.range)?' The drive exceeds this model’s rated range. You may need to charge on the way.':'';
      const lowNames=b=>Object.keys(b.cents).filter(c=>b.cents[c]===b.cheapest).map(c=>engine.names[c]).join(' and ');
      window.showComparison(delta?'Lowest monthly cost · '+diff(delta)+' overnight':'Same lowest monthly cost at both times',
        'After work · '+lowNames(pm)+' at '+amount(pm.cheapest)+'. After midnight · '+lowNames(am)+' at '+amount(am.cheapest)+'.'+warning);
      $('ev-results').hidden=false;
    }
    function choices(target){
      const options=data.filter(v=>v.make===make.value);
      fill(model,options.map(v=>[v.model+' · '+v.electric.toFixed(1)+' kWh/100 km',v.id]));
      if(target)model.value=target.id;
      update();
    }
    async function loadYear(first=false){
      const key=++token, y=Number(year.value);
      clear();data=[];make.disabled=model.disabled=true;
      make.replaceChildren();model.replaceChildren();
      const lastMake=first?null:make.dataset.last;
      state.textContent='Checking the '+y+' ratings…';
      try{
        const incoming=vehicles(await json(cars+file(y)),y);
        if(token!==key)return;
        data=incoming;
        if(!data.length){state.textContent='No battery-electric rating in this year. Try another model year.';return;}
        const target=(first && data.find(v=>v.id===cfg.id))||data.find(v=>v.make===lastMake)||data[0];
        state.textContent=first&&target.id!==cfg.id?'The original example is unavailable. Showing the first available vehicle.':'';
        fill(make,[...new Set(data.map(v=>v.make))].map(name=>[name,name]));
        make.value=target.make;make.dataset.last=target.make;
        choices(target);
        make.disabled=model.disabled=false;
      }catch{if(key===token)failed();}
    }
    function initial(){
      year.value=years.includes(cfg.year)?cfg.year:years[0];km.value=cfg.distance;loadYear(true);
    }
    $('charger').hidden=false;
    year.onchange=()=>loadYear();
    make.onchange=()=>{make.dataset.last=make.value;choices();};
    model.onchange=update;km.oninput=update;
    $('ev-reset').onclick=initial;initial();
  }catch{failed();}
})();
