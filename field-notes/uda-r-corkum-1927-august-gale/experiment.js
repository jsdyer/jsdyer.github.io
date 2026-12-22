import { $, rows, mount, replay, numbers } from '../experiments.js';

mount(async body=>{
  const data=await rows('storm-1927-08','time_utc latitude longitude km_from_sable_reference ibtracs_sid');
  // Azimuthal equidistant plot. The CSV supplies radial distance in km.
  const rad=Math.PI/180, origin=43.933*rad;
  const fixes=data.map(d=>{
    const phi=d.latitude*rad,dl=(+d.longitude+59.915)*rad;
    const a=Math.atan2(Math.sin(dl)*Math.cos(phi),
      Math.cos(origin)*Math.sin(phi)-Math.sin(origin)*Math.cos(phi)*Math.cos(dl));
    const km=+d.km_from_sable_reference;
    return {...d,km,east:km*Math.sin(a),north:km*Math.cos(a)};
  });
  const nearest=fixes.reduce((n,d,i)=>d.km<fixes[n].km?i:n,0);
  const scale=Math.ceil(Math.max(...fixes.map(d=>d.km))/1000)*1000;
  body.innerHTML=`<div class="ruler"><span>IBTrACS · 1927</span><span>North ↑</span></div>
    <svg viewBox="-170 -170 340 340" role="img" aria-label="Storm centre relative to Sable Island">
      <circle r="164" fill="#082834"/>
      <g id="rings" stroke="#4d7a87" fill="none"/>
      <g id="fixes" fill="none" stroke-linecap="round" stroke-linejoin="round">
        <polyline stroke="#829aa6" stroke-dasharray="2 5" stroke-width="2"/>
        <polyline stroke="#4ce4d2" stroke-width="3"/>
        <line x1="0" y1="0" stroke="#ffd189" stroke-width="1.8" stroke-dasharray="3 4"/>
        <circle r="5.5" fill="#ffcf79" stroke="#07212c" stroke-width="2"/>
      </g>
      <circle r="3.5" fill="white"/><text x="9" y="16" text-anchor="start" fill="white" font-size="12" stroke="#082834" stroke-width="4" paint-order="stroke">Sable Island</text>
    </svg>
    <div class="ruler"><span id="ring-size"></span><span id="fix-index"></span></div>
    <div class="readout"><b id="gale-time"></b><output id="gale-km"></output></div>
    <label><input id="gale-step" type="range" aria-label="Storm position" min="0" max="${fixes.length-1}"></label>
    <div class="flex"><button id="sail" class="primary">Replay</button><button id="near">Nearest fix</button><button id="zoom" aria-pressed="false">Zoom in</button></div>
    <p class="fine">Tap the track to inspect a fix. The dot follows the recorded centre every three hours. The gold line measures distance to the island. Zoom returns to full scale beyond 1,250 km. The schooner’s position is unknown.</p>
    <a id="fix-record">Open this fix in Storm Tracks →</a>`;
  const range=$('gale-step'),plot=$('fixes');
  // Use a fixed scale during replay. Leave the detail view when the track goes off frame.
  let zoom=false;
  function draw(){
    const i=+range.value,fix=fixes[i];
    if(fix.km>1250)zoom=false;
    $('zoom').setAttribute('aria-pressed',zoom);
    $('zoom').textContent=zoom?'Full scale':'Zoom near island';
    const step=zoom?250:scale/5;
    const k=150/(step*5);
    const points=fixes.map(p=>[p.east*k,-p.north*k]);
    const [x,y]=points[i];
    $('rings').innerHTML='<path d="M-158 0H158M0 -158V158"/>'+
      [30,60,90,120,150].map(r=>`<circle r="${r}"/>`).join('');
    plot.children[0].setAttribute('points',points.join(' '));
    plot.children[1].setAttribute('points',points.slice(0,i+1).join(' '));
    plot.querySelector('line').setAttribute('x2',x);
    plot.querySelector('line').setAttribute('y2',y);
    plot.querySelector('circle').setAttribute('cx',x);
    plot.querySelector('circle').setAttribute('cy',y);
    $('ring-size').textContent=numbers(step)+' km per ring';
    $('fix-index').textContent='Fix '+(i+1)+' / '+fixes.length;
    const time=fix.time_utc.slice(8,10)+' Aug · '+fix.time_utc.slice(11,16)+' UTC';
    $('gale-time').textContent=time;
    const delta=i?fix.km-fixes[i-1].km:0;
    $('gale-km').textContent=numbers(fix.km)+' km away'+(i===nearest?' · nearest recorded centre':
      delta?' · '+numbers(Math.abs(delta))+' km '+(delta>0?'farther':'closer')+' in 3 h':'');
    range.setAttribute('aria-valuetext',time+', '+fix.km+' km away');
    $('fix-record').href='/stormtracks/#storm='+fix.ibtracs_sid+'&fix='+fix.time_utc.replace(' ','T')+'Z';
  }
  const seek=replay(range,$('sail'),draw,145);
  const chart=body.querySelector('svg');
  chart.onclick=e=>{
    const point=new DOMPoint(e.clientX,e.clientY).matrixTransform(chart.getScreenCTM().inverse());
    const k=150/(zoom?1250:scale);
    let best=Infinity, selected=+range.value;
    fixes.forEach(({east,north},index)=>{
      const distance=Math.hypot(east*k-point.x,-north*k-point.y);
      if(distance<best){best=distance;selected=index;}
    });
    if(best<26)seek(selected);
  };
  $('near').onclick=()=>seek(nearest);
  $('zoom').onclick=()=>{
    zoom=!zoom;
    seek(zoom&&fixes[range.value].km>1250?nearest:range.value);
  };
  seek(Math.max(0,nearest-5));
});
