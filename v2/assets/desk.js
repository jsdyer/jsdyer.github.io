(() => {
  const desk = document.querySelector('#data-desk');
  if (!desk) return;
  const data = {"planets":{"kepler-1869-b":{"name":"Kepler-1869 b","host":"Kepler-1869","days":8.167360306,"eccentricity":null,"bibcode":"2022ApJ...926..120V","reference":"Valizadegan et al. 2022"},"trappist-1-e":{"name":"TRAPPIST-1 e","host":"TRAPPIST-1","days":6.101013,"eccentricity":null,"bibcode":"2021PSJ.....2....1A","reference":"Agol et al. 2021"},"kepler-452-b":{"name":"Kepler-452 b","host":"Kepler-452","days":384.843,"eccentricity":null,"bibcode":"2015AJ....150...56J","reference":"Jenkins et al. 2015"},"hd-181433-c":{"name":"HD 181433 c","host":"HD 181433","days":1018.5,"eccentricity":0.2402,"bibcode":"2026MNRAS.547ag370S","reference":"Standing et al. 2026"}},"months":["2025-11","2025-12","2026-01","2026-02","2026-03","2026-04","2026-05","2026-06","2026-07","2026-08","2026-09","2026-10"],"products":{"eggs":{"name":"Eggs, 1 dozen","bc":[5.5,5.49,5.53,5.54,5.49,5.58,5.69,5.63,5.75,5.71,5.71,5.78],"ns":[5.31,5.25,5.33,5.35,5.3,5.35,5.39,5.39,5.42,5.3,5.34,5.47],"productId":"v1353834290","vectors":["v1159447354","v1159447074"]},"butter":{"name":"Butter, 454 grams","bc":[5.85,5.83,6.34,5.96,5.62,6.34,5.8,6.13,6.12,5.84,5.74,5.82],"ns":[5.61,5.85,5.99,5.84,5.55,6.28,5.67,6.13,6.0,5.61,5.62,5.82],"productId":"v1353834287","vectors":["v1159447351","v1159447071"]},"bananas":{"name":"Bananas, per kilogram","bc":[1.63,1.61,1.67,1.8,1.83,1.84,1.85,1.85,1.83,1.84,1.83,1.84],"ns":[1.97,1.94,2.02,2.15,2.16,2.18,2.17,2.16,2.15,2.16,2.17,2.17],"productId":"v1353834294","vectors":["v1159447358","v1159447078"]},"milk-2-litres":{"name":"Milk, 2 litres","bc":[5.51,5.48,5.51,5.59,5.66,5.58,5.64,5.64,5.67,5.62,5.63,5.67],"ns":[4.95,4.94,4.95,5.01,5.05,5.0,5.02,5.0,5.04,5.04,5.06,5.07],"productId":"v1353834284","vectors":["v1159447348","v1159447068"]}},"routes":{"555":[{"dir":"Westbound","v":[83.2637,44.7271]},{"dir":"Eastbound","v":[32.6921,95.6989]}],"99":[{"dir":"Westbound","v":[104.2014,61.5723]},{"dir":"Eastbound","v":[40.5211,100.2138]}],"501":[{"dir":"Northbound","v":[77.102,90.128]},{"dir":"Southbound","v":[78.103,83.3094]}],"3":[{"dir":"Northbound","v":[54.5666,44.6677]},{"dir":"Southbound","v":[26.9178,61.4987]}]}};
  const el = id => desk.querySelector('#dd-' + id);
  const fmt = (n, digits=2) => Number(n.toFixed(digits)).toLocaleString('en-CA',{maximumFractionDigits:digits});
  const money = value => '$' + value.toFixed(2);
  const monthFormat = new Intl.DateTimeFormat('en-CA',{month:'short',year:'numeric',timeZone:'UTC'});
  const monthName = key => monthFormat.format(new Date(key+'-15T12:00:00Z'));
  const svgNS='http://www.w3.org/2000/svg';
  const mint='#b0eacb', amber='#ffc18d', quiet='#bcd0c6', faint='#48635d';
  function svg(parent, tag, attrs={}, content) {
    const node=document.createElementNS(svgNS,tag);
    Object.entries(attrs).forEach(([k,v]) => node.setAttribute(k,v));
    if (content !== undefined) node.textContent=content;
    parent.append(node);
    return node;
  }
  const line=(s,x1,y1,x2,y2,attrs={})=>svg(s,'line',{x1,y1,x2,y2,stroke:faint,...attrs});
  const label=(s,x,y,t,attrs={})=>svg(s,'text',{x,y,fill:quiet,'font-size':12,'font-family':'system-ui, sans-serif',...attrs},t);
  function fillOptions(select, entries) {
    select.replaceChildren();
    for(const [value,name] of entries) select.add(new Option(name,value));
  }
  fillOptions(el('planet'),Object.entries(data.planets).map(([k,p])=>[k,p.name]));
  fillOptions(el('product'),Object.entries(data.products).map(([k,p])=>[k,p.name]));
  fillOptions(el('route'),['555','99','501','3'].map(n=>[n,'Route '+n]));
  for (const id of ['planet','play','orbit-span','clock','product','month','route']) el(id).disabled=false;
  desk.querySelectorAll('[data-peak]').forEach(button=>{button.disabled=false;});

  // PS default rows supply the planet periods and HD 181433 c eccentricity.
  // Earth uses the conventional 365.25-day comparison year and e ≈ 0.0167.
  const earthPeriod = 365.25;
  const orbitRadius = 55, centreY = 71;
  const daysFormat = new Intl.NumberFormat('en-CA', { maximumFractionDigits: 2 });
  const lapsFormat = new Intl.NumberFormat('en-CA', { maximumFractionDigits: 3 });
  const scrubber = el('clock'), playButton = el('play');
  const spanChoice = el('orbit-span'), planetChoice = el('planet');
  const diagrams = ['earth','planet'].map((key, index) => ({
    centre: index === 0 ? 86 : 274,
    track: el(key + '-track'), marker: el(key + '-mark'), trail: el(key + '-trail'),
    host: el(index === 0 ? 'sun-focus' : 'star-focus')
  }));
  let elapsedDays = 0;
  let animationFrame = null;
  let lastFrame = null;

  function selectedPlanet() { return data.planets[planetChoice.value]; }
  function timeSpan() {
    return spanChoice.value === 'planet' ? selectedPlanet().days : earthPeriod;
  }
  function orbitPoint(centre, eccentricity, laps) {
    const mean = 2 * Math.PI * (laps % 1);
    let anomaly = mean;
    // Solve Kepler's equation M = E − e sin E in radians.
    for (let i = 0; i < 6; i++) {
      const correction = (anomaly - eccentricity * Math.sin(anomaly) - mean) /
        (1 - eccentricity * Math.cos(anomaly));
      anomaly -= correction;
      if (Math.abs(correction) < 1e-11) break;
    }
    return [centre + orbitRadius * Math.cos(anomaly),
            centreY - orbitRadius * Math.sqrt(1 - eccentricity ** 2) * Math.sin(anomaly)];
  }
  function configureDiagram(diagram, eccentricity) {
    diagram.eccentricity = eccentricity;
    diagram.minorAxis = orbitRadius * Math.sqrt(1 - eccentricity ** 2);
    diagram.track.setAttribute('ry', diagram.minorAxis);
    diagram.host.setAttribute('transform', 'translate(' +
      (diagram.centre + orbitRadius * eccentricity) + ' ' + centreY + ')');
  }
  function position(diagram, laps) {
    const end = orbitPoint(diagram.centre, diagram.eccentricity, laps);
    diagram.marker.setAttribute('transform', 'translate(' + end.join(' ') + ')');
    const start = orbitPoint(diagram.centre, diagram.eccentricity, Math.max(0, laps - 0.065));
    diagram.trail.setAttribute('d', laps === 0 ? '' : 'M' + start.join(' ') +
      ' A' + orbitRadius + ' ' + diagram.minorAxis + ' 0 0 0 ' + end.join(' '));
  }
  function drawClock() {
    const planet = selectedPlanet();
    const earthLaps = elapsedDays / earthPeriod, planetLaps = elapsedDays / planet.days;
    position(diagrams[0], earthLaps);
    position(diagrams[1], planetLaps);
    const earthCount = lapsFormat.format(earthLaps), planetCount = lapsFormat.format(planetLaps);
    const days = daysFormat.format(elapsedDays);
    el('turns').textContent = planetCount;
    el('earth-turns').textContent = earthCount;
    el('elapsed').textContent = days;
    scrubber.value = Math.round(Number(scrubber.max) * elapsedDays / timeSpan());
    scrubber.setAttribute('aria-valuetext', days + ' Earth days');
    el('sky').setAttribute('aria-label', 'Earth orbits the Sun and ' + planet.name +
      ' orbits ' + planet.host + '. In ' + days + ' days: ' +
      earthCount + ' Earth orbits and ' + planetCount + ' planet orbits.');
  }
  function stopClock() {
    if (animationFrame !== null) cancelAnimationFrame(animationFrame);
    animationFrame = null;
    lastFrame = null;
    playButton.children[0].textContent = '▶';
    playButton.children[1].textContent = elapsedDays >= timeSpan() ? 'Replay' : 'Play';
    playButton.setAttribute('aria-label', playButton.children[1].textContent + ' orbit clock');
  }
  function orbit() {
    const planet = selectedPlanet();
    configureDiagram(diagrams[0], 0.0167);
    configureDiagram(diagrams[1], planet.eccentricity ?? 0);
    el('period').textContent = fmt(planet.days);
    el('host').textContent = planet.host;
    el('legend-planet').textContent = planet.name;
    el('planet-link').href = 'https://coolcode.ca/planetpapers/records/planets/' +
      planetChoice.value + '/#orbit-clock';
    const query = 'select pl_name,hostname,pl_orbper,pl_orbeccen,pl_refname from ps where pl_name=' +
      "'" + planet.name + "' and pl_refname like '%" + planet.bibcode + "%'";
    el('orbit-source').href = 'https://exoplanetarchive.ipac.caltech.edu/TAP/sync?' +
      new URLSearchParams({query,format:'json'});
    el('orbit-input').textContent = 'NASA’s Planetary Systems table lists a period of ' + planet.days +
      ' Earth days for ' + planet.name + ' (' + planet.reference + ').';
    const shape = planet.eccentricity === null ?
      'The catalogue gives no eccentricity for ' + planet.name + ', so its path is shown as a circle.' :
      'Measured eccentricity ' + planet.eccentricity + '. Watch it move faster near its star.';
    el('orbit-model').textContent = 'Face-on paths, each drawn to its own scale. ' + shape +
      ' Both start at the right-hand marks.';
    drawClock();
  }
  scrubber.addEventListener('input', () => {
    elapsedDays = timeSpan() * Number(scrubber.value) / Number(scrubber.max);
    stopClock();
    drawClock();
  });
  planetChoice.addEventListener('change', () => {
    elapsedDays = 0;
    stopClock();
    orbit();
  });
  spanChoice.addEventListener('change', () => {
    elapsedDays = Math.min(elapsedDays, timeSpan());
    stopClock();
    drawClock();
  });
  playButton.addEventListener('click', () => {
    if (animationFrame !== null) {
      stopClock();
      return;
    }
    if (elapsedDays >= timeSpan()) elapsedDays = 0;
    playButton.children[0].textContent = 'Ⅱ';
    playButton.children[1].textContent = 'Pause';
    playButton.setAttribute('aria-label', 'Pause orbit clock');
    const secondsPerLap = window.matchMedia('(prefers-reduced-motion: reduce)').matches ? 16 : 8;
    const daysPerSecond = Math.min(earthPeriod, selectedPlanet().days) / secondsPerLap;
    const endDay = timeSpan();
    drawClock();
    function animate(timestamp) {
      // Avoid jumping ahead after a suspended or heavily delayed browser frame.
      const delta = lastFrame === null ? 0 : Math.min(timestamp - lastFrame, 160);
      lastFrame = timestamp;
      elapsedDays = Math.min(endDay, elapsedDays + delta * daysPerSecond / 1000);
      drawClock();
      if (elapsedDays >= endDay) stopClock();
      else animationFrame = requestAnimationFrame(animate);
    }
    animationFrame = requestAnimationFrame(animate);
  });
  document.addEventListener('visibilitychange', () => { if (document.hidden) stopClock(); });

  function prices() {
    const p=data.products[el('product').value], i=Number(el('month').value);
    el('price-bc').textContent=money(p.bc[i]);el('price-ns').textContent=money(p.ns[i]);
    el('month-label').textContent=monthName(data.months[i]);el('month').setAttribute('aria-valuetext',monthName(data.months[i]));
    const month=data.months[i], start=month+'-01';
    el('price-link').href='https://coolcode.ca/priceatlas/?'+new URLSearchParams({
      product:p.productId,areas:'BC,NS',from:month,through:month,unit:'package'
    })+'#explore';
    el('price-source').href='https://www150.statcan.gc.ca/t1/wds/rest/getDataFromVectorByReferencePeriodRange?' +
      new URLSearchParams({vectorIds:p.vectors.map(v=>'"'+v.slice(1)+'"').join(','),startRefPeriod:start,endReferencePeriod:start});
    el('price-fields').textContent=p.name+' · '+monthName(month)+'. Each dot is the monthly average in Canadian dollars for the published package. Series '+p.vectors[0]+' covers BC and '+p.vectors[1]+' covers Nova Scotia.';
    const s=el('price-chart');s.replaceChildren();
    const min=Math.min(...p.bc,...p.ns),max=Math.max(...p.bc,...p.ns);
    const tick=max-min<1?.25:max-min<3?.5:1;
    const low=Math.floor((min-.02)/tick)*tick, high=Math.ceil((max+.02)/tick)*tick;
    const x=n=>44+n*279/11,y=n=>160-(n-low)/(high-low)*121;
    label(s,3,18,'Monthly average · CAD',{'font-size':14});
    for(let j=0;j<3;j++){
      const value=low+(high-low)*j/2;line(s,44,y(value),325,y(value));label(s,38,y(value)+4,money(value),{'text-anchor':'end'});
    }
    for(const [key,col] of [['bc',mint],['ns',amber]]) {
      svg(s,'polyline',{points:p[key].map((v,n)=>x(n)+','+y(v)).join(' '),stroke:col,'stroke-width':2.6,fill:'none','stroke-linejoin':'round'});
    }
    line(s,x(i),32,x(i),164,{stroke:'#c8decf','stroke-dasharray':'3 3',opacity:.6});
    for(const [key,col] of [['bc',mint],['ns',amber]]) svg(s,'circle',{cx:x(i),cy:y(p[key][i]),r:4.3,fill:col,stroke:'#15382f','stroke-width':1.4});
    label(s,44,183,monthName(data.months[0]));label(s,325,183,monthName(data.months[11]),{'text-anchor':'end'});
    s.setAttribute('aria-label',p.name+' in '+monthName(data.months[i])+': '+money(p.bc[i])+' in British Columbia and '+money(p.ns[i])+' in Nova Scotia. Twelve months of average retail prices.');
  }
  el('product').addEventListener('change',prices);el('month').addEventListener('input',prices);

  let peak=0;
  function bus() {
    const n=el('route').value,[a,b]=data.routes[n], s=el('bus-chart');
    const [leader,follower]=a.v[peak]>=b.v[peak]?[a,b]:[b,a];
    el('lead').textContent=leader.v[peak].toFixed(1)+'%';
    el('leader').textContent=leader.dir+' peak load';
    el('points').textContent=(leader.v[peak]-follower.v[peak]).toFixed(1)+' points above '+follower.dir.toLowerCase()+'.';
    el('bus-link').href='https://coolcode.ca/routemirror/?'+new URLSearchParams({route:n,year:'2025',season:'Fall',day:'MF'})+'#chart';
    el('bus-fields').textContent='Route '+n+' · Fall 2025 weekdays · '+(peak?'15:00':'06:00')+' time band. '+
      leader.dir+' '+leader.v[peak]+'% minus '+follower.dir.toLowerCase()+' '+follower.v[peak]+'% gives the '+(leader.v[peak]-follower.v[peak]).toFixed(1)+' percentage-point gap.';
    el('bus-a').textContent=a.dir;el('bus-b').textContent=b.dir;
    desk.querySelectorAll('[data-peak]').forEach(btn=>btn.setAttribute('aria-pressed',String(Number(btn.dataset.peak)===peak)));
    s.replaceChildren();
    label(s,4,18,'Average peak load factor',{'font-size':14});
    const ceiling=Math.max(100,Math.ceil(Math.max(...a.v,...b.v)/25)*25), left=53, right=304;
    const x=v=>left+(right-left)*v/ceiling;
    [0,ceiling/2,ceiling].forEach(v=>{line(s,x(v),36,x(v),167);label(s,x(v),188,fmt(v)+'%',{'text-anchor':'middle'});});
    [0,1].forEach(j=>{
      const rowY=44+j*69;
      label(s,9,rowY+24,j===0?'AM':'PM',{'font-size':15,'font-weight':j===peak?700:550,fill:j===peak?'#fbf6e8':quiet});
      [[a,mint],[b,amber]].forEach(([dir,col],k)=>{
        const val=dir.v[j],y=rowY+k*23;
        svg(s,'rect',{x:left,y,width:x(val)-left,height:12,rx:2.5,fill:col,opacity:j===peak?1:.55});
        label(s,x(val)+4,y+10,val.toFixed(1),{'font-size':11,fill:'#f0f7ed'});
      });
    });
    s.setAttribute('aria-label','Route '+n+', fall 2025 weekdays. Morning load factors: '+a.dir+' '+fmt(a.v[0],1)+'%, '+b.dir+' '+fmt(b.v[0],1)+'%. Afternoon: '+a.dir+' '+fmt(a.v[1],1)+'%, '+b.dir+' '+fmt(b.v[1],1)+'%.');
  }
  el('route').addEventListener('change',bus);
  desk.querySelectorAll('[data-peak]').forEach(btn=>btn.addEventListener('click',()=>{peak=Number(btn.dataset.peak);bus();}));
  desk.addEventListener('exhibitchange', stopClock);
  orbit();prices();bus();
})();
