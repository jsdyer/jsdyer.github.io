import { $, rows, mount } from '../experiments.js';

mount(async body=>{
  const data=await rows('halifax-fungi','date rain_mm rain_flag fungi_records observer_accounts dal_september_matches records_without_matches');
  const monthName=iso=>new Date(iso+'-01T00:00Z').toLocaleString('en-CA',{month:'long',year:'numeric',timeZone:'UTC'});
  body.innerHTML=`<p>Try the wettest day, then the day with the most reports. Set aside records shared with the Dal projects to see which dates change.</p>
    <div class="flex"><label>Halifax<select id="f-month"></select></label><button id="f-remove" aria-pressed="false">Exclude project matches</button></div>
    <div class="ruler"><span>Mon</span><span>Tue</span><span>Wed</span><span>Thu</span><span>Fri</span><span>Sat</span><span>Sun</span></div>
    <div id="calendar" role="group" aria-label="Days with fungi reports and Stanfield rain"></div>
    <small>Each tile shows the day and the report count. The blue strip grows with airport rain, scaled to the wettest day that month.</small>
    <div class="flex"><button id="wet">Wettest day</button><button id="busy">Most reports</button></div>
    <output class="readout" id="f-today"></output>
    <p id="f-detail"></p><p class="fine" id="f-monthly"></p>
    <a id="f-source">Explore this month in Mushroom Calendar →</a>
    <p class="fine">Only months with complete rainfall data are available. The airport and the observations cover different places. An empty count says nothing about how many fungi grew.</p>`;
  const month=$('f-month'),cells=$('calendar');
  for(const m of new Set(data.map(d=>d.date.slice(0,7))))month.add(new Option(monthName(m),m));
  month.value='2024-09';
  let selected=26,excluded=false,days;
  const count=d=>Number(excluded?d.records_without_matches:d.fungi_records);
  const rain=d=>d.rain_flag==='T'?'trace rain':d.rain_mm+' mm of rain';
  const peak=metric=>days.reduce((best,d,i)=>metric(d)>metric(days[best])?i:best,0);
  function choose(index){
    selected=index;
    const day=days[index];
    [...cells.children].forEach((b,i)=>b.setAttribute('aria-pressed',i===index));
    $('f-today').textContent=day.date+' · '+rain(day)+' · '+count(day)+' reports';
    $('f-detail').textContent='Original sample · '+day.fungi_records+' reports by '+day.observer_accounts+' accounts. Project matches · '+day.dal_september_matches+'.';
  }
  function draw(){
    days=data.filter(d=>d.date.startsWith(month.value));
    const rainMax=Math.max(1,...days.map(d=>+d.rain_mm));
    cells.replaceChildren();
    for(const [i,d] of days.entries()){
      const b=document.createElement('button');
      b.setAttribute('aria-label',d.date+', '+rain(d)+', '+count(d)+' reports');
      b.innerHTML=`<span>${i+1}</span><strong>${count(d)}</strong>`;
      if(i===0)b.style.gridColumnStart=1+(new Date(d.date+'T00:00Z').getUTCDay()+6)%7;
      b.style.setProperty('--rain',d.rain_mm/rainMax*100+'%');
      if(count(d))b.className='recorded';
      b.onclick=()=>choose(i);
      cells.append(b);
    }
    const sum=days.reduce((a,d)=>a+count(d),0);
    $('f-monthly').textContent=monthName(month.value)+' · '+sum+' reports across '+days.length+' days. Ties show the first day.';
    $('f-source').href='/mushroomcalendar/?area=halifax&month='+Number(month.value.slice(-2));
    choose(Math.min(selected,days.length-1));
  }
  $('wet').onclick=()=>choose(peak(d=>+d.rain_mm));
  $('busy').onclick=()=>choose(peak(count));
  $('f-remove').onclick=()=>{
    excluded=!excluded;
    $('f-remove').setAttribute('aria-pressed',excluded);
    $('f-remove').textContent=excluded?'Restore project matches':'Exclude project matches';
    draw();
  };
  month.onchange=draw;
  draw();
});
