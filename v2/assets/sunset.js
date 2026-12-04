(() => {
  const el = id => document.getElementById('sr-' + id);
  const cities = {
    Halifax:[44.6488,-63.5752,'America/Halifax'],
    Vancouver:[49.2827,-123.1207,'America/Vancouver'],
    Toronto:[43.6533,-79.3839,'America/Toronto'],
    'St. John’s':[47.5649,-52.7093,'America/St_Johns'],
    Whitehorse:[60.7161,-135.0538,'America/Whitehorse']
  };
  const routes = [['Halifax','Vancouver'],['Toronto','Vancouver'],['St. John’s','Halifax'],
    ['St. John’s','Vancouver'],['Halifax','Whitehorse'],['Toronto','Whitehorse']];
  const route=el('route'), date=el('date'), speed=el('speed'), trip=el('trip');
  routes.forEach(([a,b],i)=>route.add(new Option(a+' to '+b,i)));
  const minute=60000, hour=60*minute, day=24*hour, rad=Math.PI/180;
  const sin=x=>Math.sin(x*rad), cos=x=>Math.cos(x*rad);
  const number=n=>Math.round(n).toLocaleString('en-CA');
  function duration(ms) {
    const m=Math.round(Math.abs(ms)/minute);
    return (m>=60?Math.floor(m/60)+' h ':'')+m%60+' min';
  }
  function clock(city,t) {
    const zone=city==='Vancouver' && t>=Date.parse('2026-03-08T10:00Z') ? 'Etc/GMT+7' : cities[city][2];
    return new Intl.DateTimeFormat('en-CA',{timeZone:zone,month:'short',day:'numeric',
      hour:'numeric',minute:'2-digit',timeZoneName:'shortOffset'}).format(Math.round(t/minute)*minute);
  }
  // Same NOAA solar geometry as Two windows. Each exhibit loads independently.
  function sun(city,t) {
    const T = (t/day+2440587.5-2451545)/36525;
    const L = (280.46646+T*(36000.76983+T*.0003032))%360;
    const M = 357.52911+T*(35999.05029-.0001537*T);
    const e = .016708634-T*(.000042037+.0000001267*T);
    const C = sin(M)*(1.914602-T*(.004817+.000014*T))+sin(2*M)*(.019993-.000101*T)+.000289*sin(3*M);
    const omega = 125.04-1934.136*T;
    const lambda = L+C-.00569-.00478*sin(omega);
    const tilt = 23+(26+(21.448-T*(46.815+T*(.00059-.001813*T)))/60)/60+.00256*cos(omega);
    const decl = Math.asin(sin(tilt)*sin(lambda))/rad, y = Math.tan(tilt*rad/2)**2;
    const equation = 4/rad*(y*sin(2*L)-2*e*sin(M)+4*e*y*sin(M)*cos(2*L)-.5*y*y*sin(4*L)-1.25*e*e*sin(2*M));
    const angle = ((t%day/minute+equation+4*city[1]+1440)%1440)/4-180;
    const height = Math.asin(sin(city[0])*sin(decl)+cos(city[0])*cos(decl)*cos(angle))/rad;
    return {height,angle};
  }
  function sunset(city) {
    // Bracket the descending crossing between approximate solar noon and
    // solar midnight. All listed cities have one sunset on every local date.
    let lo=Date.parse(date.value+'T12:00Z')-cities[city][1]*4*minute, hi=lo+12*hour;
    while (hi-lo>100) {
      const mid=(lo+hi)/2;
      if (sun(cities[city],mid).height>-.833) lo=mid;
      else hi=mid;
    }
    return (lo+hi)/2;
  }
  const palette=[
    [-15,'#102039','#263a59'],[-7,'#343562','#bc6871'],[-.833,'#615587','#ffa062'],
    [6,'#5e80b1','#ffcb7c'],[22,'#3487ba','#ffebc2']
  ];
  function colour(h,k) {
    const i=Math.min(palette.length-1,Math.max(1,palette.filter(p=>p[0]<h).length));
    const a=palette[i-1],b=palette[i],f=Math.max(0,Math.min(1,(h-a[0])/(b[0]-a[0])));
    const channels=pos=>[1,3,5].map(j=>parseInt(pos[k].slice(j,j+2),16));
    const end=channels(b);
    return 'rgb('+channels(a).map((n,j)=>Math.round(n+(end[j]-n)*f)).join(',')+')';
  }
  let from,to,start,end,km,tie,flight;
  function showMoment() {
    const f=trip.value/1000, now=start+flight*f;
    const h=sun(cities[to],now).height;
    el('zenith').setAttribute('stop-color',colour(h,1));
    el('glow').setAttribute('stop-color',colour(h,2));
    el('stars').style.opacity=Math.min(1,Math.max(0,(-h-4)/9));
    el('glint').style.opacity=Math.min(1,Math.max(0,(h+2)/2));
    const delta=h+.833;
    const y=161-Math.sign(delta)*Math.min(122,21*Math.sqrt(Math.abs(delta)));
    el('sun').setAttribute('transform','translate(92 '+y+')');
    el('plane').setAttribute('transform','translate('+(384-348*f)+' '+(68-144*f*(1-f))+') rotate('+(22-44*f)+')');
    const left=end-now;
    el('sky-label').textContent=to+' · '+(Math.abs(left)<minute/2?'Sunset':duration(left)+(left>0?' until sunset':' past sunset'));
    el('clock').textContent=clock(to,now);
    el('travel').textContent=number(km*f)+' km · '+duration(flight*f);
    trip.setAttribute('aria-valuetext',el('travel').textContent+' into the flight. '+el('sky-label').textContent);
  }
  function race() {
    if (!date.validity.valid || !date.value) return;
    const v=Number(speed.value);
    flight=km/v*hour;
    const margin=end-start-flight;
    el('rate').textContent=number(v)+' km/h';
    speed.setAttribute('aria-valuetext',number(v)+' kilometres per hour');
    el('verdict').textContent=Math.abs(margin)<minute/2?'A photo finish in '+to:
      (margin>0?'You beat sunset by ':'You miss sunset by ')+duration(margin);
    el('explain').textContent='Sunset in '+to+' comes '+duration(end-start)+' after sunset in '+from+
      '. Your '+number(km)+' km trip takes '+duration(flight)+'.';
    el('tie').textContent='Try the tie speed · '+number(tie)+' km/h';
    el('set').disabled=margin>minute/2;
    el('set').textContent=el('set').disabled?'Sunset follows landing':'At sunset there';
    el('times').replaceChildren();
    for (const [label,when] of [['Leave '+from+' at sunset',clock(from,start)],
      ['Arrive in '+to,clock(to,start+flight)],['Sunset in '+to,clock(to,end)]]) {
      const dt=document.createElement('dt'),dd=document.createElement('dd');
      dt.textContent=label;dd.textContent=when;el('times').append(dt,dd);
    }
    trip.value=1000;
    showMoment();
  }
  function configure() {
    const invalid=!date.validity.valid || !date.value;
    el('error').hidden=!invalid;
    el('results').hidden=invalid;
    if(invalid) {el('coordinates').textContent='';return;}
    [from,to]=routes[route.selectedIndex];
    const [a,x]=cities[from], [b,y]=cities[to];
    km=6371*Math.acos(sin(a)*sin(b)+cos(a)*cos(b)*cos(x-y));
    start=sunset(from);end=sunset(to);tie=Math.round(km*hour/(end-start));
    speed.max=Math.max(2200,Math.ceil(tie/100)*100+100);
    el('coordinates').textContent=[from,to].map(c=>c+' '+cities[c].slice(0,2).join(', ')).join(' · ');
    race();
  }
  route.onchange=date.oninput=configure;
  for(const [id,d] of [['june','06'],['dec','12']]) {
    el(id).onclick=()=>{date.value='2026-'+d+'-21';configure();};
  }
  el('tie').onclick=()=>{speed.value=tie;race();};
  speed.oninput=race;
  trip.oninput=showMoment;
  for(const [id,fraction] of [['start',()=>0],['set',()=>(end-start)/flight],['end',()=>1]]) {
    el(id).onclick=()=>{trip.value=Math.round(1000*fraction());showMoment();};
  }
  configure();
  trip.value=600;
  showMoment();
  el('static').hidden=true;
  el('play').hidden=false;
})();
