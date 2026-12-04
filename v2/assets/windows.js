(() => {
  const cities = [
    ['Halifax',44.6488,-63.5752,'America/Halifax','bridge'],
    ['Vancouver',49.2827,-123.1207,'America/Vancouver','sails'],
    ['Toronto',43.6533,-79.3839,'America/Toronto','tower'],
    ['St. John’s',47.5649,-52.7093,'America/St_Johns','houses'],
    ['Whitehorse',60.7161,-135.0538,'America/Whitehorse','mountains'],
    ['Iqaluit',63.7470,-68.5173,'America/Iqaluit','tundra']
  ].map(([name,lat,lon,zone,scene]) => ({name,lat,lon,zone,scene}));
  const get = id => document.getElementById('tw-' + id);
  const selects = [get('left'),get('right')], date = get('date'), range = get('time');
  const minute = 60000, day = 1440 * minute, rad = Math.PI / 180;
  const sin = x => Math.sin(x * rad), cos = x => Math.cos(x * rad);
  const clamp = x => Math.min(1,Math.max(0,x));
  const iso = t => new Date(t).toISOString().slice(0,10);
  const pad = n => String(n).padStart(2,'0');
  const duration = ms => {
    const n = Math.max(0,Math.round(ms / minute));
    return (n>=60 ? Math.floor(n/60)+' h ' : '') + n%60 + ' min';
  };

  // Use local wall dates to locate both midnights. The elapsed minutes between
  // them include both occurrences of a repeated hour on fall-back days.
  const clocks = new Map();
  function local(city,t) {
    const zone = city.zone === 'America/Vancouver' && t >= Date.parse('2026-03-08T10:00Z') ? 'Etc/GMT+7' : city.zone;
    if (!clocks.has(zone)) clocks.set(zone,new Intl.DateTimeFormat('en-CA',{
      timeZone:zone,year:'numeric',month:'2-digit',day:'2-digit',hour:'2-digit',minute:'2-digit',hourCycle:'h23'
    }));
    const p = Object.fromEntries(clocks.get(zone).formatToParts(t).map(v => [v.type,v.value]));
    const date = [p.year,p.month,p.day].join('-'), h = Number(p.hour);
    const wall = Date.parse(date+'T'+p.hour+':'+p.minute+'Z');
    const offset = (wall - Math.floor(t/minute)*minute)/minute;
    return {date,wall,clock:(h%12 || 12)+':'+p.minute+(h < 12 ? ' am' : ' pm'),
      zone:'UTC−'+Math.floor(-offset/60)+(offset%60 ? ':'+pad(-offset%60) : '')};
  }
  function midnight(city,d) {
    const target = Date.parse(d+'T00:00Z');
    let t = target;
    for (let i=0;i<3;i++) t += target-local(city,t).wall;
    return t;
  }

  // Solar declination and equation of time, following the NOAA calculator.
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
    const angle = ((t%day/minute+equation+4*city.lon+1440)%1440)/4-180;
    const height = Math.asin(sin(city.lat)*sin(decl)+cos(city.lat)*cos(decl)*cos(angle))/rad;
    return {height,angle};
  }
  const horizon = -.833, cache = new Map();
  function events(city,d) {
    const key = city.name+d;
    if (cache.has(key)) return cache.get(key);
    const start = midnight(city,d), end = midnight(city,iso(Date.parse(d)+day));
    const result = {start,end};
    let up = sun(city,start).height >= horizon;
    for (let t=start+15*minute;t<=end;t+=15*minute) {
      const next = sun(city,t).height >= horizon;
      if (next === up) continue;
      let a=t-15*minute,b=t;
      while (b-a>1000) {
        const m=(a+b)/2;
        if ((sun(city,m).height>=horizon)===up) a=m;
        else b=m;
      }
      result[next?'rise':'set'] = Math.round(b/minute)*minute;
      up=next;
    }
    cache.set(key,result);
    return result;
  }

  // Original cut-paper waterfront silhouettes. All geometry is local and
  // decorative. Only sky colour, light and the solar arc respond to the clock.
  const scenes = {
    bridge:'<path d="M0 132Q66 87 124 112T320 102V157H0" fill="#58858b"/><g fill="none" stroke="#29414a" stroke-width="3"><path d="M78 139V79m137 60V79M0 115Q40 110 78 82Q145 150 215 82Q266 118 320 110M0 124H320"/><path d="M81 99h-6m143 0h-6M85 89v35m13-24v24m13-15v15m14-10v10m15-8v8m15-8v8m15-10v10m14-16v16m13-24v24m11-35v35M44 104v20m18-30v30m175-27v27m21-19v19m20-15v15" stroke-width="1"/></g><path d="M247 148v-29h6V96h5l7-23 7 23h5v23h7v29" fill="#efddaf"/><path d="M249 100l16-21 16 21m-36 20 20-9 20 9" fill="#476956"/><circle cx="265" cy="106" r="5" fill="#fff6db" stroke="#25444c"/>',
    sails:'<path d="M0 89L24 72 40 84 61 60 83 88 111 64 123 73 144 51 182 91 225 63 237 73 256 47 267 61 282 55 320 87V151H0" fill="#86a4b6"/><path d="M45 78l16-18 14 18-13-7-6 7-1-5m68 0 21-22 26 27-25-15-8 7-2-4m103 6 18-25 11 14 15-6 10 11-11-4-13 9-12-12" fill="#f6eee0"/><path d="M0 130L29 85 94 119 146 83 176 107 192 101 225 121 320 73V151H0" fill="#52777c"/>',
    tower:'<path d="M0 145V106h40V86h18v48h117V95h25V72h18v52h16V94h14v51" fill="#638794"/>',
    houses:'<path d="M0 90Q55 111 83 98T190 110L262 66 320 71V151H0" fill="#708673"/>',
    mountains:'<path d="M0 100L47 56 85 90 136 45 175 87 210 70 243 101 282 57 320 99V151H0" fill="#8b9fac"/><path d="M94 82l42-37 39 42-33-23-6 11-5-13m127 22 24-27 21 24-20-12" fill="#fff8eb"/><path d="M0 98Q120 147 320 89V151H0" fill="#527578"/>',
    tundra:'<path d="M0 119l77-21 55 8 38-14 74 7 76-29v84H0" fill="#a59f9c"/><path d="M35 110l42-12 55 8-63-3m117-9 58 5 76-29-68 35" fill="#e5edf0"/>'
  };
  function shore(scene) {
    const urban = ['sails','tower','bridge'].includes(scene);
    let s='';
    for(let i=0;i<23;i++){
      const x=i*15-9, h=urban ? 10+i*47%(scene==='bridge'?23:52) : 9+i*17%10;
      const colour = (urban ? ['#355867','#4b7582','#364852'] : ['#c0633d','#d8aa55','#588a84','#b74e52','#668fa6'])[i%(urban?3:5)];
      s+='<rect x="'+x+'" y="'+(151-h)+'" width="14" height="'+h+'" fill="'+colour+'"/>';
      if (!urban) s+='<path d="M'+x+' '+(151-h)+'l7-6 7 6" fill="#314656"/>';
      for(let j=5;j<h;j+=8) s+='<path d="M'+(x+3)+' '+(151-j)+'h3m3 0h3" stroke="'+((i+j)%3?'var(--lit)':'#233943')+'" stroke-width="3"/>';
    }
    if(scene==='tower') s+='<path d="M116 150l9-74 2-54 2 54 9 74" fill="#c9bdab"/><ellipse cx="127" cy="72" rx="13" ry="6" fill="#384353"/><path d="M115 71h24" stroke="#f8be66" stroke-width="2"/>';
    if(scene==='sails') {
      s+='<rect x="93" y="141" width="130" height="10" fill="#96c2cb"/>';
      for(let i=0;i<5;i++) s+='<path d="M'+(92+26*i)+' 141q20-14 24-40l5 40z" fill="#fff1cd" stroke="#b2ccce"/>';
    }
    return s;
  }
  const palettes = [
    [-13,'#09162f','#273753','#283e55'],[-5,'#364174','#f18269','#785b72'],
    [1,'#7385bb','#ffcb74','#92868c'],[16,'#4288ba','#f8e7b7','#438695'],[55,'#238cc2','#c4f0f5','#358499']
  ];
  function colour(h,k) {
    const i=Math.max(1,palettes.findIndex(p=>h<=p[0])),a=palettes[i-1],b=palettes[i],f=clamp((h-a[0])/(b[0]-a[0]));
    const channel=(p,j)=>parseInt(p[k].slice(j,j+2),16);
    return 'rgb('+[1,3,5].map(j=>Math.round(channel(a,j)*(1-f)+channel(b,j)*f)).join(',')+')';
  }
  function draw(box,city,index,{height:h,angle}) {
    if(box.dataset.city!==city.name) {
      box.dataset.city=city.name;
      const stars=Array.from({length:45},(_,i)=>'<circle cx="'+(i*71%320)+'" cy="'+(i*i*31%115)+'" r="'+(.5+i%3*.24)+'"/>').join('');
      const ripples=Array.from({length:41},(_,i)=>'<path d="M'+(i*83%320)+' '+(156+i*43%42)+'h'+(6+i%19)+'"/>').join('');
      box.innerHTML='<svg viewBox="0 0 320 200"><defs><linearGradient id="tw-sky'+index+'" x2="0" y2="1"><stop stop-color="var(--top)"/><stop offset="1" stop-color="var(--edge)"/></linearGradient></defs>'+
        '<rect width="320" height="151" fill="url(#tw-sky'+index+')"/><g class="stars" fill="#fff9da">'+stars+'</g>'+
        '<g class="sun" fill="#fff4bf"><circle r="34" opacity=".13"/><circle r="23" opacity=".21"/><circle r="14"/></g>'+
        '<g class="land">'+scenes[city.scene]+shore(city.scene)+'</g><rect y="151" width="320" height="49" fill="var(--water)"/>'+
        '<g stroke="#ffeabe" stroke-width="1.5" opacity=".44">'+ripples+'</g>'+
        '<g transform="translate(47 165)"><path d="M0 0h61l-10 9H8" fill="#182e3b"/><path d="M10 0v-10h30l9 10" fill="#e1b059"/><path d="M13-6h25" stroke="#253744" stroke-dasharray="4 2" stroke-width="4"/></g>'+
        '<path d="M67 0v200M244 0v200M0 32h320" stroke="#3b3028" stroke-width="4"/><path d="M68 0v200M245 0v200M0 33h320" stroke="#d8b889" stroke-width="1.5"/></svg>';
    }
    h=Math.min(h,55);
    for(const [k,key] of ['top','edge','water'].entries())box.style.setProperty('--'+key,colour(h,k+1));
    box.style.setProperty('--lit',h<1?'#ffce72':'#99c7cd');
    box.querySelector('.stars').style.opacity=clamp((-h-4)/8);
    box.querySelector('.land').style.filter='brightness('+(.58+.42*clamp((h+5)/12))+')';
    const disc=box.querySelector('.sun');
    disc.setAttribute('transform','translate('+(160+111*angle/180)+' '+(126-75*Math.sqrt(clamp(h/55)))+')');
    disc.style.opacity=h>=horizon?1:0;
  }
  const windows = [...document.querySelectorAll('#dd-windows article')];
  const chosen = () => selects.map(select => cities[select.selectedIndex]);
  function render(jump) {
    if(!date.value || !date.validity.valid) return;
    const pair=chosen(), first=events(pair[0],date.value);
    range.max=(first.end-first.start)/minute-1;
    if(jump==='sunset') range.value=(first.set-first.start)/minute;
    if(jump==='opening') range.value=(first.set-first.start)/minute+45;
    if(jump==='now') range.value=Math.floor((Date.now()-first.start)/minute);
    const t=first.start+Number(range.value)*minute;
    const labels=[], lengths=[];
    for(const [i,city] of pair.entries()) {
      const box=windows[i], time=local(city,t), light=sun(city,t), ev=events(city,time.date);
      const clockAt=value=>local(city,value).clock;
      const h=light.height;
      const state=t===ev.set ? 'Sunset' : t===ev.rise ? 'Sunrise' : t>ev.rise && t<ev.set ? 'Daylight' : h>=-6 ? 'Civil twilight' : h>=-12 ? 'Nautical twilight' : h>=-18 ? 'Astronomical twilight' : 'Night';
      draw(box.querySelector('.tw-art'),city,i,light);
      box.querySelector('h2').textContent=time.clock;
      const dayText=new Date(time.date).toLocaleDateString('en-CA',{timeZone:'UTC',month:'short',day:'numeric',year:'numeric'});
      box.querySelector('.tw-day').textContent=dayText+' · '+time.zone;
      box.querySelector('.tw-state').textContent=state+' · Sun '+(Math.abs(h)<.05?'0.0':h.toFixed(1))+'°';
      const lines=['Rise '+clockAt(ev.rise),'Set '+clockAt(ev.set),duration(ev.set-ev.rise)+' of daylight'];
      box.querySelector('.tw-events').replaceChildren(...lines.map(text=>{
        const part=document.createElement('span');part.textContent=text+' ';return part;
      }));
      labels.push(city.name+' '+time.clock+', '+dayText+', '+state);
      lengths.push(ev.set-ev.rise);
    }
    range.setAttribute('aria-valuetext',labels.join('. '));
    get('label').textContent='Move through the day in '+pair[0].name;
    get('sunset').textContent='Sunset in '+pair[0].name;
    const gap=lengths[0]-lengths[1], longer=gap>0?0:1;
    const second=events(pair[1],local(pair[1],t).date);
    const comparison=gap ? pair[longer].name+' gets '+duration(Math.abs(gap))+' more daylight than '+pair[1-longer].name+' on the dates shown.' :
      'Both windows get the same daylight duration to the nearest minute.';
    const remaining=t<second.rise ? 'Sunrise in '+pair[1].name+' is '+duration(second.rise-t)+' away.' :
      t<second.set ? pair[1].name+' has '+duration(second.set-t)+' of daylight left.' :
      t===second.set ? 'It’s sunset in '+pair[1].name+'.' : 'The Sun has set in '+pair[1].name+'.';
    get('compare').textContent=remaining+' '+comparison;
    get('coordinates').textContent=pair.map(c=>c.name+' ('+c.lat+'° N, '+(-c.lon)+'° W)').join(' and ')+'.';
  }
  selects.forEach((s,i)=>{
    cities.forEach(c=>s.add(new Option(c.name,c.name)));
    s.selectedIndex=i;
    s.addEventListener('change',()=>render());
  });
  range.addEventListener('input',()=>render());
  date.addEventListener('change',()=>{
    if(!date.value || !date.validity.valid) date.value=local(chosen()[0],Date.now()).date;
    render();
  });
  get('sunset').addEventListener('click',()=>render('sunset'));
  get('now').addEventListener('click',()=>{date.value=local(chosen()[0],Date.now()).date;render('now');});
  date.value=local(cities[0],Date.now()).date;
  render('opening');
  get('example').hidden=true;
  get('interactive').hidden=false;
})();
