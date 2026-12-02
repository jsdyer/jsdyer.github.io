(() => {
  const desk = document.querySelector('#data-desk');
  if (!desk) return;
  const data = {"planets":{"kepler-1869-b":{"name":"Kepler-1869 b","host":"Kepler-1869","days":8.167360306},"trappist-1-e":{"name":"TRAPPIST-1 e","host":"TRAPPIST-1","days":6.101013},"kepler-452-b":{"name":"Kepler-452 b","host":"Kepler-452","days":384.843},"hd-181433-c":{"name":"HD 181433 c","host":"HD 181433","days":1018.5}},"months":["2025-11","2025-12","2026-01","2026-02","2026-03","2026-04","2026-05","2026-06","2026-07","2026-08","2026-09","2026-10"],"products":{"eggs":{"name":"Eggs, 1 dozen","bc":[5.5,5.49,5.53,5.54,5.49,5.58,5.69,5.63,5.75,5.71,5.71,5.78],"ns":[5.31,5.25,5.33,5.35,5.3,5.35,5.39,5.39,5.42,5.3,5.34,5.47],"path":"records/eggs/"},"butter":{"name":"Butter, 454 grams","bc":[5.85,5.83,6.34,5.96,5.62,6.34,5.8,6.13,6.12,5.84,5.74,5.82],"ns":[5.61,5.85,5.99,5.84,5.55,6.28,5.67,6.13,6.0,5.61,5.62,5.82],"path":"records/butter/"},"bananas":{"name":"Bananas, per kilogram","bc":[1.63,1.61,1.67,1.8,1.83,1.84,1.85,1.85,1.83,1.84,1.83,1.84],"ns":[1.97,1.94,2.02,2.15,2.16,2.18,2.17,2.16,2.15,2.16,2.17,2.17],"path":"records/bananas/"},"milk-2-litres":{"name":"Milk, 2 litres","bc":[5.51,5.48,5.51,5.59,5.66,5.58,5.64,5.64,5.67,5.62,5.63,5.67],"ns":[4.95,4.94,4.95,5.01,5.05,5.0,5.02,5.0,5.04,5.04,5.06,5.07],"path":"records/milk-2-litres/"}},"routes":{"555":[{"dir":"Westbound","v":[83.2637,44.7271]},{"dir":"Eastbound","v":[32.6921,95.6989]}],"99":[{"dir":"Westbound","v":[104.2014,61.5723]},{"dir":"Eastbound","v":[40.5211,100.2138]}],"501":[{"dir":"Northbound","v":[77.102,90.128]},{"dir":"Southbound","v":[78.103,83.3094]}],"3":[{"dir":"Northbound","v":[54.5666,44.6677]},{"dir":"Southbound","v":[26.9178,61.4987]}]}};
  const el = id => desk.querySelector('#dd-' + id);
  const fmt = (n, digits=2) => Number(n.toFixed(digits)).toLocaleString('en-CA',{maximumFractionDigits:digits});
  const money = value => '$' + value.toFixed(2);
  const monthFormat = new Intl.DateTimeFormat('en-CA',{month:'short',year:'numeric',timeZone:'UTC'});
  const monthName = key => monthFormat.format(new Date(key+'-15T12:00:00Z'));
  const width = 340, svgNS='http://www.w3.org/2000/svg';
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

  // Deterministic illustration. Star positions and ring dimensions are schematic.
  let seed=1273;
  const next=()=>(seed=(seed*16807)%2147483647)/2147483647;
  for(let i=0;i<53;i++) svg(el('stars'),'circle',{cx:next()*width,cy:next()*180,r:.3+next()*.66,opacity:.3+next()*.65});
  function marker(id, centreX, turns) {
    const angle = 2 * Math.PI * (turns % 1) - Math.PI / 2;
    const x = centreX + 64 * Math.cos(angle), y = 80 + 48 * Math.sin(angle);
    el(id).setAttribute('transform', 'translate(' + x + ' ' + y + ')');
  }
  let playing=false, timer=null;
  function stopClock() {
    playing=false;
    clearInterval(timer);
    el('play').children[0].textContent='▶';
    el('play').children[1].textContent='Play';
    el('play').setAttribute('aria-label','Play orbit clock');
  }
  function orbit() {
    const planet=data.planets[el('planet').value];
    const days=Number(el('clock').value);
    el('turns').textContent=fmt(days/planet.days);
    el('period').textContent=fmt(planet.days);
    el('elapsed').textContent=fmt(days)+' days';
    el('clock').setAttribute('aria-valuetext',fmt(days)+' Earth days');
    el('legend-planet').textContent=planet.name;
    el('planet-link').href='https://coolcode.ca/planetpapers/records/planets/'+el('planet').value+'/#orbit-clock';
    el('host').textContent = planet.host;
    el('sky').setAttribute('aria-label', 'In ' + fmt(days) + ' Earth days, Earth completes ' +
      fmt(days/365.25) + ' orbits around the Sun and ' + planet.name + ' completes ' +
      fmt(days/planet.days) + ' around ' + planet.host + '. The rings compare elapsed time.');
    marker('earth-mark', 83, days/365.25);
    marker('planet-mark', 257, days/planet.days);
  }
  el('clock').addEventListener('input',()=>{stopClock();orbit();});
  el('planet').addEventListener('change',()=>{stopClock();orbit();});
  el('play').addEventListener('click',()=>{
    if (playing) {stopClock();return;}
    if(Number(el('clock').value)>=365.25)el('clock').value=0;
    playing=true;
    el('play').children[0].textContent='Ⅱ';
    el('play').children[1].textContent='Pause';
    el('play').setAttribute('aria-label','Pause orbit clock');
    orbit();
    const reduced=window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    const step=()=>{el('clock').value=Math.min(365.25,Number(el('clock').value)+(reduced?2:.25));orbit();if(Number(el('clock').value)>=365.25)stopClock();};
    timer=setInterval(step,reduced?850:45);
  });
  document.addEventListener('visibilitychange',()=>{if(document.hidden)stopClock();});

  function prices() {
    const p=data.products[el('product').value], i=Number(el('month').value);
    el('price-bc').textContent=money(p.bc[i]);el('price-ns').textContent=money(p.ns[i]);
    el('month-label').textContent=monthName(data.months[i]);el('month').setAttribute('aria-valuetext',monthName(data.months[i]));
    el('price-link').href='https://coolcode.ca/priceatlas/'+p.path;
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
    el('bus-link').href='https://coolcode.ca/routemirror/records/routes/'+n+'/';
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
  const tabs=[...desk.querySelectorAll('[data-desk-tab]')];
  const chooser = document.getElementById('visual-choice');
  function select(tab, updateAddress = true) {
    stopClock();
    for(const t of tabs){
      const active=t===tab;
      t.setAttribute('aria-selected',String(active));
      t.tabIndex=active?0:-1;
      el(t.dataset.deskTab).hidden=!active;
    }
    chooser.value = tab.dataset.deskTab;
    document.getElementById('experiment-lead').textContent = tab.dataset.lead;
    document.getElementById('experiment-accent').textContent = tab.dataset.accent;
    document.getElementById('experiment-intro').textContent = tab.dataset.intro;
    if (updateAddress) {
      const url = new URL(location.href);
      url.searchParams.set('view', chooser.value);
      history.replaceState(null, '', url);
    }
  }
  function selectFromAddress() {
    const key = new URLSearchParams(location.search).get('view');
    select(tabs.find(tab => tab.dataset.deskTab === key) || tabs[0], false);
  }
  chooser.addEventListener('change', () => select(tabs[chooser.selectedIndex]));
  function advance(step) {
    select(tabs[(chooser.selectedIndex + step + tabs.length) % tabs.length]);
  }
  document.getElementById('previous-visual').addEventListener('click', () => advance(-1));
  document.getElementById('next-visual').addEventListener('click', () => advance(1));
  window.addEventListener('popstate', selectFromAddress);
  for(const [i,tab] of tabs.entries()) {
    tab.addEventListener('click',()=>select(tab));
    tab.addEventListener('keydown',event=>{
      const keys={ArrowLeft:(i+tabs.length-1)%tabs.length,ArrowRight:(i+1)%tabs.length,Home:0,End:tabs.length-1};
      if(!(event.key in keys))return;
      event.preventDefault();const nextTab=tabs[keys[event.key]];select(nextTab);nextTab.focus();
    });
  }
  orbit();prices();bus();selectFromAddress();
})();
