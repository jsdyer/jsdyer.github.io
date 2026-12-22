import { $, rows, mount } from '../experiments.js';

mount(async body=>{
  const data=await rows('april','date_EDT weekday hour_ending_15_MW hour_ending_16_MW change_MW absolute_change_MW');
  const eclipse='2024-04-08';
  const unit=n=>Number(n).toLocaleString('en-CA',{minimumFractionDigits:2,maximumFractionDigits:2})+' MW';
  const change=n=>(+n>0?'+':'')+unit(n);
  body.innerHTML=`<p>Sort Québec’s April afternoons by the size of the change from the hour ending at 3 pm to the one ending at 4 pm. Rises and falls count equally.</p>
    <div class="flex"><button id="mondays" aria-pressed="false">Mondays only</button><button id="totality">Eclipse day</button></div>
    <div class="e-dial"><div class="corona" aria-hidden="true"></div><div><b id="e-date"></b><output id="e-mw"></output><span id="e-rank"></span></div></div>
    <svg viewBox="0 0 380 105" role="img" aria-label="Changes ranked by absolute size from left to right. Rises above the line, falls below."></svg>
    <input id="rank" type="range" min="1" aria-label="Rank by magnitude">
    <div class="flex"><button id="quiet">Smallest change</button><button id="noisy">Largest change</button></div>
    <p class="fine" id="e-bars"></p>
    <a id="e-grid">Check this day in Grid Pulse →</a>
    <div class="dilute"><b>Can you hide a spike in an hour?</b>
    <p class="fine">Imagine an extra 120 MW across Québec for just the 82 seconds of Montréal’s totality. Stretch that hypothetical pulse to see the effect on a simple time average.</p>
    <label>Pulse length <input type="range" min="0" max="3600" value="82" id="pulse" step="1"></label>
    <output id="e-demo"></output>
    <div class="flex"><button id="short">82 seconds</button><button id="full">One hour</button></div>
    <small>120 MW × seconds ÷ 3,600. We chose 120 MW to reproduce the rounded change with an invented pulse. The source uses five-minute readings. It cannot tell us what happened during those 82 seconds.</small></div>`;
  const rank=$('rank');
  let list,mondays=false;
  function draw(){
    const sel=+rank.value-1,d=list[sel];
    const day=d.date_EDT;
    $('e-date').textContent=d.weekday+' · Apr '+Number(day.slice(-2))+', '+day.slice(0,4);
    $('e-rank').textContent='Rank '+rank.value+' of '+list.length+(day===eclipse?' · Eclipse':'');
    $('e-mw').textContent=change(d.change_MW);
    $('e-bars').textContent='3 pm · '+unit(d.hour_ending_15_MW)+'  →  4 pm · '+unit(d.hour_ending_16_MW)+'. The gold line marks this date. Rises point up, falls down.';
    rank.setAttribute('aria-valuetext',$('e-rank').textContent+' · '+day);
    const max=Math.max(...list.map(r=>+r.absolute_change_MW));
    const step=372/list.length;
    const x=i=>4+(i+.5)*step;
    body.querySelector('svg').innerHTML='<path d="M4 52.5H376" stroke="#cccae2"/>'+list.map((r,i)=>
      `<path d="M${x(i)} 52.5v${-r.change_MW*48/max}" stroke="${+r.change_MW<0?'#bc9de9':'#82dffa'}" stroke-width="${step*.8}"/>`).join('')+
      `<path d="M${x(sel)} 2V103" stroke="#ffce60" stroke-width="2"/><circle cx="${x(sel)}" cy="${52.5-d.change_MW*48/max}" fill="#ffce60" r="4"/>`;
    $('e-grid').href='/gridpulse/?series=qc&source=hourly&date='+day;
  }
  function reset(){
    list=data.filter(d=>!mondays||d.weekday==='Monday').sort((a,b)=>a.absolute_change_MW-b.absolute_change_MW);
    rank.max=list.length;
    rank.value=list.findIndex(r=>r.date_EDT===eclipse)+1;
    draw();
  }
  $('mondays').onclick=()=>{mondays=!mondays;$('mondays').setAttribute('aria-pressed',mondays);reset();};
  $('totality').onclick=reset;
  $('quiet').onclick=()=>{rank.value=1;draw();};
  $('noisy').onclick=()=>{rank.value=rank.max;draw();};
  rank.oninput=draw;
  function pulse(){
    const s=+$('pulse').value;
    $('e-demo').textContent=s+' s · average increase '+unit(120*s/3600);
  }
  $('short').onclick=()=>{$('pulse').value=82;pulse();};
  $('full').onclick=()=>{$('pulse').value=3600;pulse();};
  $('pulse').oninput=pulse;
  reset();pulse();
});
