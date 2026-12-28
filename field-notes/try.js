// The two local CSVs have plain, unquoted fields. Refuse changed schemas.
(async () => {
  const box=document.querySelector('[data-try-note]');
  if(!box)return;
  const el=(tag,text='')=>{
    const item=document.createElement(tag);item.textContent=text;box.append(item);return item;
  };
  const output=()=>{const node=el('output');node.setAttribute('aria-live','polite');return node;};
  function select(label,options){
    const picker=document.createElement('select');
    options.forEach((name,i)=>picker.add(new Option(name,i)));
    el('label',label).append(picker);return picker;
  }
  async function csv(name,columns){
    const response=await fetch(name+'.csv');
    if(!response.ok)throw Error();
    const [head,...lines]=(await response.text()).trim().split(/\r?\n/);
    const keys=head.split(',');
    if(!columns.every(k=>keys.includes(k)))throw Error();
    return lines.map(line=>{
      const fields=line.split(',');
      if(fields.length!==keys.length||line.includes('"'))throw Error();
      return Object.fromEntries(keys.map((key,i)=>[key,fields[i]]));
    });
  }
  async function stamps(){
    const orders=await csv('staebler-orders',['subtotal_cents','advertised_sum','packet_numbers']);
    const label=el('label','January 1892 · budget in cents');
    const budget=document.createElement('input');
    budget.type='range';budget.min=45;budget.max=120;budget.value=100;label.append(budget);
    const mode=select('Spending rule',['At most this much','Spend exactly this much']);
    const result=output(),extra=el('p');
    function draw(){
      const n=budget.valueAsNumber;
      const rows=orders.filter(o=>mode.selectedIndex?+o.subtotal_cents===n:+o.subtotal_cents<=n);
      rows.sort((a,b)=>b.advertised_sum-a.advertised_sum||a.subtotal_cents-b.subtotal_cents);
      result.textContent=n+'¢ · '+rows.length+' qualifying '+(rows.length===1?'order':'orders');
      const top=rows[0];
      extra.textContent=top?'Best count · '+top.advertised_sum+' advertised varieties for '+top.subtotal_cents+'¢ with packets '+top.packet_numbers.split(' ').join(', ')+'. '+(n-top.subtotal_cents)+'¢ left.':'No qualifying order. Try the upper limit instead.';
    }
    el('p','Requires No. 2 and at least two other packets, each number once. Counts can overlap. Postage excluded.');
    budget.oninput=mode.onchange=draw;draw();
  }
  async function plates(){
    const list=await csv('plate-dates',['plate','printed_date','greenwich_proxy','greenwich_noon_test','vancouver_midnight_test']);
    const pick=select('Photographic plate',list.map(r=>'No. '+r.plate+' · '+r.printed_date));
    const result=output(),dates=el('div');dates.className='tn-date';
    const link=el('a','Plot this plate in Plaskett Plates →');
    function draw(){
      const row=list[pick.selectedIndex];dates.replaceChildren();
      result.textContent='Printed '+row.printed_date+' · Greenwich proxy '+row.greenwich_proxy+'.';
      for(const [key,label] of [['greenwich_midnight','Greenwich midnight'],['greenwich_noon','Greenwich noon'],['vancouver_midnight','Victoria midnight']]){
        const tile=document.createElement('div'),b=document.createElement('b');
        const flag=row[key+'_test'],date=row[key+'_earliest_date'],end=row[key+'_latest_date'];
        b.textContent=label;tile.append(b,date+(date===end?'':' or '+end)+' · '+flag);
        tile.toggleAttribute('data-match',flag==='match');dates.append(tile);
      }
      link.hidden=row.in_plaskett_plates!=='yes';
      link.href='/sciencearcade/plaskettplates/?view=published&plate='+row.plate+'&line=he&period=14.40000';
    }
    el('p','The date range allows 15 minutes either side of the time proxy. A boundary result means the date could change inside that interval.');
    pick.value=String(list.findIndex(row=>row.plate==='6953'));pick.onchange=draw;draw();
  }
  function eggs(){
    const inputs=el('div');inputs.className='nf-line';
    const fields=['12-pack ($)','18-pack ($)','Eggs needed'].map((name,i)=>{
      const label=document.createElement('label');label.textContent=name;
      const input=document.createElement('input');input.type='number';input.required=true;
      input.min=i===2?'1':'0';input.max='999';input.step=i===2?'1':'.01';input.value=['4.80','6.75','18'][i];
      label.append(input);inputs.append(label);return input;
    });
    const result=output(),detail=el('p'),reset=el('button','Restore the example');reset.type='button';
    const dollars=n=>'$'+(n/100).toFixed(2);
    function draw(){
      detail.textContent='';
      if(fields.some(f=>!f.validity.valid)){result.textContent='Use prices from $0 to $999 with up to two decimals and 1–999 whole eggs.';return;}
      const [a,b,n]=fields.map((f,i)=>i===2?f.valueAsNumber:Math.round(f.valueAsNumber*100));
      const choices=[];
      for(let x=0;x<=Math.ceil(n/12);x++){
        const y=Math.max(0,Math.ceil((n-x*12)/18));
        choices.push({x,y,cost:x*a+y*b,spare:x*12+y*18-n});
      }
      choices.sort((a,b)=>a.cost-b.cost||a.spare-b.spare);
      const best=choices[0];
      const packs=[best.x&&best.x+' × 12-pack',best.y&&best.y+' × 18-pack'].filter(Boolean);
      result.textContent=dollars(best.cost)+' at checkout · '+packs.join(' and ')+' · '+(best.spare?best.spare+' extra.':'Exact quantity.');
      detail.textContent='Per dozen · '+dollars(a)+' in small cartons or '+dollars(b*12/18)+' in large ones. With equal totals we choose fewer extra eggs.';
    }
    reset.onclick=()=>{fields.forEach((f,i)=>f.value=['4.80','6.75','18'][i]);draw();};
    inputs.oninput=draw;draw();
  }
  function weather(){
    const rows=[...document.querySelectorAll('.note-table tbody tr')].map(r=>[r.cells[0].textContent,+r.cells[1].textContent,+r.cells[2].textContent]);
    const pick=select('Halifax Stanfield · 2023',rows.map(row=>row[0]));
    const result=output(),tiles=el('div');tiles.className='tn-count';tiles.setAttribute('aria-hidden','true');
    el('p','Each square is one day, grouped by result. Dark squares meet the test. Light ones don’t. Stripes mark days without a number.');
    function draw(){
      const [,yes,count]=rows[pick.selectedIndex];
      result.textContent=yes+' of '+count+' measured days ('+Math.round(100*yes/count)+'%) · '+(42-count)+' without a number.';
      tiles.replaceChildren();
      for(let i=0;i<42;i++){
        const square=document.createElement('i');
        square.className=i>=count?'tn-gap':i>=yes?'tn-no':'';tiles.append(square);
      }
    }
    pick.onchange=draw;draw();
  }
  try{
    await ({stamps,plates,eggs,weather})[box.dataset.tryNote]();
    box.hidden=false;
    if(location.hash==='#experiment')box.scrollIntoView({block:'start'});
  }catch{
    box.replaceChildren('The interactive example could not load. The original figures are still in the story.');
    box.hidden=false;
  }
})();
