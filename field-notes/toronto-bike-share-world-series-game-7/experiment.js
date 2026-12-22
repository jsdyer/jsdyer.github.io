import { $, rows, mount, replay, numbers } from '../experiments.js';

mount(async body=>{
  const data=await rows('game7','Toronto_date local_start_inclusive local_end_exclusive citywide_trip_starts Bremner_Rees_trip_starts');
  const dates=[...new Set(data.map(r=>r.Toronto_date))];
  const label=key=>(key.slice(5,7)==='10'?'Oct ':'Nov ')+Number(key.slice(8));
  const home='2025-11-02';
  body.innerHTML=`<p>When did the rush pull away? Replay the hour after midnight on November 2, 2025 against another night in Toronto.</p>
    <div class="flex">
      <label>Trip starts<select id="scope"><option value="citywide_trip_starts">All Toronto</option><option value="Bremner_Rees_trip_starts">Bremner and Rees</option></select></label>
      <label>Compare with<select id="night"></select></label>
    </div>
    <div class="score"><span id="race-time"></span><span id="race-gap"></span></div>
    <svg viewBox="0 0 340 160" role="img" aria-label="Cumulative bike starts since midnight">
      <path stroke="#526798" stroke-dasharray="2 3" d="M8 30H332 M8 90H332 M8 150H332"/>
      <path stroke="#ffa99e" stroke-dasharray="4 4" d="M99.8 21V150"/>
      <text fill="#ffc7bc" text-anchor="middle" x="99.8" y="14" font-size="13">Last out · 00:17</text>
      <g id="race-lines"></g>
    </svg>
    <div class="ruler"><span>00:00</span><span>00:30</span><span>01:00</span></div>
    <input type="range" id="block" min="0" max="12" aria-label="Minutes after midnight, in five minute steps">
    <div class="flex"><button class="primary" id="start-race">Replay</button><button id="rush">Busiest block</button><button id="finish">Full hour</button></div>
    <div id="counts" class="readout"></div>
    <p class="fine">Tap the chart to move through the hour. Each step adds the starts in one five-minute block. The final play fell inside the 00:15 block. The records don’t say who attended the game.</p>
    <a id="all-bikes">City hours in Bike Counts →</a>`;
  const picker=$('night'),range=$('block');
  for(const key of dates.filter(d=>d!==home))picker.add(new Option(label(key),key));
  picker.value='2025-11-09';
  const series=day=>data.filter(r=>r.Toronto_date===day).map(r=>+r[$('scope').value]);
  function draw(){
    const index=+range.value;
    const lines=[home,picker.value].map(series);
    const totals=lines.map(a=>a.reduce((s,n)=>[...s,s.at(-1)+n],[0]));
    const top=Math.max(1,...totals.map(t=>t.at(-1)));
    const time=index===12?'01:00':'00:'+String(index*5).padStart(2,'0');
    $('race-time').textContent=time;
    range.setAttribute('aria-valuetext',time+' Toronto time');
    const gap=totals[0][index]-totals[1][index];
    $('race-gap').textContent=gap?'Nov 2 '+(gap>0?'+':'−')+numbers(Math.abs(gap)):'Tied';
    $('race-lines').innerHTML=totals.map((t,n)=>{
      const points=t.slice(0,index+1).map((v,i)=>[8+i*27,150-120*v/top]);
      const [x,y]=points.at(-1), colour=n?'#95ccff':'#fadd58';
      return `<polyline stroke="${colour}" stroke-width="3" fill="none" points="${points.join(' ')}"/><circle cx="${x}" cy="${y}" r="4" stroke="#0e1735" fill="${colour}"/>`;
    }).join('');
    $('counts').innerHTML=totals.map((t,n)=>`<div class="race-label"><b>${n?label(picker.value):'Nov 2'} · ${numbers(t[index])} starts</b>${index?' · '+lines[n][index-1]+' in the last 5 min':''}</div>`).join('');
    $('all-bikes').href='/bikecounts/bike-share/?year=2025&month='+(+picker.value.slice(5,7))+'&hour=0';
  }
  const seek=replay(range,$('start-race'),draw,690);
  const chart=body.querySelector('svg');
  chart.onclick=e=>{
    const x=new DOMPoint(e.clientX,e.clientY).matrixTransform(chart.getScreenCTM().inverse()).x;
    seek(Math.round((x-8)/27));
  };
  $('rush').onclick=()=>{const a=series(home);seek(a.indexOf(Math.max(...a))+1);};
  $('finish').onclick=()=>seek(12);
  picker.onchange=$('scope').onchange=()=>seek(range.value);
  seek(3);
});
