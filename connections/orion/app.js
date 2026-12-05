(() => {
  const $ = id => document.getElementById(id);
  const {sites, step, ra, dec} = JSON.parse($('connection-samples').textContent);
  const controls = $('or-controls'), slider = $('or-time');
  const query = new URLSearchParams(location.search);
  let mode = query.get('mode') === 'clock' ? 'clock' : 'instant';
  const index = Number(query.get('step') ?? 10);
  if (Number.isInteger(index) && index>=0 && index<=Number(slider.max)) slider.value=index;
  const time = (site,i) => new Date(Date.parse(site.start)+i*step*60000);
  const iso = d => d.toISOString().replace('.000','');
  function wall(site,i) {
    const d = new Date(+time(site,i)+site.offset*3600000);
    const h=d.getUTCHours();
    return 'Dec '+d.getUTCDate()+' · '+(h%12||12)+':'+String(d.getUTCMinutes()).padStart(2,'0')+(h<12?' am':' pm');
  }
  const direction = a => ['N','NE','E','SE','S','SW','W','NW'][Math.round(a/45)%8];
  const height = a => Math.abs(a).toFixed(1)+'° '+(a>=0?'above':'below')+' the horizon';
  const x = az => 42+(az-75)*328/210, y = alt => 159-alt*3;
  function plot(site,n) {
    const ticks=[90,135,180,225,270].map(a=>
      `<path class="gridline" d="M${x(a)} 15V210"/><text x="${x(a)}" y="231">${direction(a)}</text>`).join('');
    const levels=[-10,0,20,40].map(a=>
      `<path class="${a?'gridline':'horizon'}" d="M42 ${y(a)}H370"/><text x="20" y="${y(a)+5}">${a}°</text>`).join('');
    const points=site.points.map(([a,b])=>x(b).toFixed(2)+','+y(a).toFixed(2)).join(' ');
    return `<svg viewBox="0 0 390 245" role="img" aria-label="Orion’s path from ${site.name}">
      <defs><linearGradient id="sky${n}" x2="0" y2="1"><stop stop-color="#211d47"/><stop offset=".72" stop-color="#433465"/><stop offset="1" stop-color="#99516a"/></linearGradient>
      <clipPath id="up${n}"><rect x="42" y="15" width="328" height="144"/></clipPath></defs>
      <rect x="42" y="15" width="328" height="144" fill="url(#sky${n})"/>
      <rect x="42" y="159" width="328" height="51" fill="#191729"/>
      ${ticks}${levels}<polyline points="${points}" stroke-dasharray="4 6"/>
      <polyline points="${points}" clip-path="url(#up${n})"/>
      <path class="drop"/><circle r="7"/></svg>`;
  }
  $('or-panels').innerHTML=sites.map((s,n)=>`<article>
    <h2>${s.name}, ${s.province}</h2><p class="local"></p><p class="reading"></p>
    ${plot(s,n)}<p class="bearing"></p><div class="or-row">
    <a class="point">Point with Sky Geometry</a><a class="plan">Plan in Nightfinder</a></div></article>`).join('');
  function draw(updateURL=true) {
    const i=Number(slider.value);
    $('or-label').textContent=wall(sites[0],i);
    slider.setAttribute('aria-valuetext',wall(sites[0],i));
    for(const b of controls.querySelectorAll('[data-mode]')) b.setAttribute('aria-pressed',b.dataset.mode===mode);
    const readings=sites.map((s,n)=>{
      const j=mode==='clock'?i:(time(sites[0],i)-Date.parse(s.start))/(step*60000);
      const [a,b]=s.points[j], at=iso(time(s,j));
      const panel=$('or-panels').children[n], get=q=>panel.querySelector(q);
      get('.local').textContent=wall(s,j)+' · UTC−'+Math.abs(s.offset);
      get('.reading').textContent=height(a);
      get('.bearing').textContent='Bearing '+b.toFixed(1)+'° · '+direction(b)+' · '+at.slice(11,16)+' UTC, Dec '+at.slice(8,10);
      get('svg').setAttribute('aria-label',s.name+' at '+wall(s,j)+', '+height(a)+', '+b.toFixed(1)+'° clockwise from true north');
      get('circle').setAttribute('cx',x(b));get('circle').setAttribute('cy',y(a));
      get('.drop').setAttribute('d',`M${x(b)} ${y(a)}V159`);
      const hash=new URLSearchParams({lat:s.latitude,lon:s.longitude,zone:s.zone,at,ra,dec,name:'Orion Nebula M42'});
      for(const [key,path] of [['point','skygeometry'],['plan','nightfinder']]){
        get('.'+key).href='/'+path+'/#'+hash;
        get('.'+key).setAttribute('aria-label',get('.'+key).textContent+' for '+s.name);
      }
      return s.name+' · '+height(a);
    });
    showComparison(readings.join('   /   '),mode==='instant'?
      'Both observers look at the same instant. Halifax clocks are three hours ahead.':
      'Both clocks show the same local time. The Halifax observation happens three hours earlier.');
    const url=new URL(location.href);
    url.searchParams.set('step',i);url.searchParams.set('mode',mode);
    $('or-link').href=url;
    if(updateURL && location.href!==url.href)history.replaceState(null,'',url);
  }
  controls.addEventListener('click',e=>{
    const b=e.target.closest('button');
    if(!b)return;
    if(b.dataset.mode)mode=b.dataset.mode;
    if(b.dataset.i)slider.value=b.dataset.i;
    draw();
  });
  slider.addEventListener('input',draw);
  document.querySelector('.or-key').hidden=false;
  controls.hidden=false;
  draw(false);
})();
