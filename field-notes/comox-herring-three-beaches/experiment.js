import { $, rows, mount } from '../experiments.js';

mount(async body=>{
  const data=await rows('comox-seasons','season cape_lazo_814 kye_bay_815 little_rvr_1854 spread_days');
  const sites=[['Cape Lazo','cape_lazo_814',814],['Kye Bay','kye_bay_815',815],['Little Rvr','little_rvr_1854',1854]];
  body.innerHTML=`<p>Set a March date. At how many sites had spawning started by then? Try the same day in another season.</p>
    <div class="flex">
      <label>DFO season<select id="season"></select></label>
      <button id="wide-gap">Biggest gap</button><button id="together">Same day</button>
    </div>
    <div class="shoal-lanes"></div>
    <div class="ruler"><span>Mar 1</span><span>10</span><span>20</span><span>31</span></div>
    <label for="march" id="march-label">March</label>
    <input id="march" type="range" min="1" max="31" value="5">
    <div class="flex"><button id="first-sign">First start</button><button id="all-sign">All three</button></div>
    <output class="readout" id="shoal-result"></output>
    <p class="fine">A fish marks each reported start. The vertical line is your date. A filled track means the date has passed or arrived, regardless of how long the spawn lasted. Only seasons with all three starts are listed.</p>`;
  const season=$('season'),slider=$('march');
  for(const row of data)season.add(new Option(row.season,row.season));
  season.selectedIndex=data.length-1;
  const lanes=sites.map(([name,key,code])=>{
    const lane=document.createElement('div');
    lane.innerHTML=`<div class="ruler"><a></a><span></span></div><div class="strand"><i></i>
      <svg viewBox="0 0 42 21" aria-hidden="true"><path d="M1 1L10 7Q23 -5 41 10Q23 26 10 14L1 20L4 10Z" fill="currentColor"/><circle cx="32" cy="8" r="2" fill="#063746"/></svg></div>`;
    lane.querySelector('a').textContent=name+' ↗';
    body.querySelector('.shoal-lanes').append(lane);
    return {lane,key,code};
  });
  function draw(jump){
    const row=data[season.selectedIndex];
    const starts=lanes.map(({key})=>Number(row[key].slice(-2)));
    if(jump==='first')slider.value=Math.min(...starts);
    if(jump==='all')slider.value=Math.max(...starts);
    const day=+slider.value;
    lanes.forEach(({lane,code},i)=>{
      lane.style.setProperty('--fish',(starts[i]-1)/30*100+'%');
      lane.style.setProperty('--today',(day-1)/30*100+'%');
      lane.querySelector('span').textContent='Mar '+starts[i]+(starts[i]===day?' · today':starts[i]<day?' · earlier':' · later');
      lane.querySelector('a').href='/herringshore/#region=SoG&place='+code+'&season='+row.season;
      lane.classList.toggle('started',starts[i]<=day);
    });
    const passed=starts.filter(v=>v<=day).length;
    $('march-label').textContent='March '+day+', '+row.season;
    slider.setAttribute('aria-valuetext',$('march-label').textContent);
    $('shoal-result').textContent=passed+' of 3 starts by this day · '+(+row.spread_days===0?'All three share a date.':row.spread_days+(+row.spread_days===1?' day':' days')+' from first to last.');
  }
  const choose=spread=>{season.selectedIndex=data.findIndex(r=>+r.spread_days===spread);draw('first');};
  $('wide-gap').onclick=()=>choose(Math.max(...data.map(r=>+r.spread_days)));
  $('together').onclick=()=>choose(0);
  $('first-sign').onclick=()=>draw('first');
  $('all-sign').onclick=()=>draw('all');
  season.onchange=slider.oninput=()=>draw();
  draw();
});
