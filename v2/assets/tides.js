(() => {
  const el = id => document.getElementById('tc-'+id);
  const ports = JSON.parse(el('data').textContent), day=el('day'), slider=el('slider');
  const stamp = time => 'June '+new Date(time).getUTCDate()+' · '+new Date(time).toISOString().slice(11,16);
  const metres = n => (n/10).toFixed(1)+'\u00a0m';
  for (const date of Object.keys(ports['00270'].windows)) day.add(new Option(date+' · 07:00 UTC',date));
  const pair = ['00270','00490'].map((initial,i)=>{
    const card = el('scene').content.firstElementChild.cloneNode(true);
    const get = selector => card.querySelector(selector);
    get('label span').textContent='Station '+(i+1);
    const select = get('select');
    for (const [id,p] of Object.entries(ports)) select.add(new Option(p.name+' · '+p.province,id));
    select.value=initial;
    select.onchange=configure;
    el('picks').append(get('label'));
    el('pair').append(card);
    return {get,select,source:el(i?'source-b':'source-a')};
  });
  let timer=null, resume=false;
  function stop(keepPosition=false) {
    clearInterval(timer);
    timer=null;
    resume=keepPosition && Number(slider.value)<Number(slider.max);
    el('run').textContent=resume?'Resume tides':'Play 24 hours';
  }
  el('run').onclick=()=>{
    if (timer!==null) {stop(true);return;}
    if (!resume) slider.value=0;
    draw();
    el('run').textContent='Pause tides';
    timer=setInterval(()=>{
      slider.stepUp();
      draw();
      if (slider.value===slider.max) stop();
    },200);
  };
  const pause=()=>{if (timer!==null) stop(true);};
  document.getElementById('data-desk').addEventListener('exhibitchange',pause);
  document.addEventListener('visibilitychange',()=>{if (document.hidden) pause();});
  window.addEventListener('pagehide',pause);
  window.addEventListener('beforeprint',pause);
  el('link').addEventListener('pointerdown',pause);
  el('link').addEventListener('focus',pause);
  function configure() {
    stop();
    for (const card of pair) {
      const {get,select,source}=card;
      const port=ports[select.value], w=port.windows[day.value];
      get('.tc-name').textContent=port.name;
      card.port=port;
      card.w=w;
      source.href=w.url;
      source.textContent=port.name+' predictions';
      get('.tc-range').textContent='24 h range · '+metres(w.levels[w.high]);
      get('.tc-line').setAttribute('d',w.levels.map((n,i)=>(i?'L':'M')+(3*i)+' '+(65-n*.375)).join(''));
      for (const [key,selector] of [['low','button:first-child'],['high','button:last-child']]) {
        const button=get(selector);
        button.setAttribute('aria-label',button.textContent+' sample at '+port.name);
        button.onclick=()=>{slider.value=w[key];stop(true);draw();};
      }
    }
    const range = card => card.w.levels[card.w.high];
    const [larger, smaller] = range(pair[0]) >= range(pair[1]) ? pair : [pair[1], pair[0]];
    const difference = range(larger) - range(smaller);
    const factor = range(smaller) ? Math.round(10 * range(larger) / range(smaller)) / 10 : 0;
    const comparison = factor > 1 ? ', about ' + factor + ' times as large' : '';
    el('story').textContent = difference
      ? 'The range at ' + larger.port.name + ' is ' + metres(difference) + ' greater than at ' +
        smaller.port.name + comparison + '.'
      : 'Both selections have the same rounded range. Try another station or date.';
    draw();
  }
  function draw() {
    const i=Number(slider.value), time=Date.parse(day.value+'T07:00:00Z')+i*900000;
    const link = new URL('/v2/tides/', location.origin);
    link.searchParams.set('tide', [pair[0].select.value, pair[1].select.value, day.value, i].join('.'));
    el('link').href = link.href;
    el('status').textContent = '';
    el('time').textContent=stamp(time)+' UTC';
    slider.setAttribute('aria-valuetext',el('time').textContent);
    pair.forEach(({get,port,w})=>{
      const n=w.levels[i];
      const local=time+port.offset*3600000, hour=new Date(local).getUTCHours();
      get('.tc-sky').setAttribute('fill',hour<6||hour>=21?'#37486a':'#fee2b5');
      get('.tc-shore').setAttribute('transform','translate(0 '+(52-n*.8)+')');
      get('.tc-boat').setAttribute('transform','translate(0 '+(182-n*.8)+')');
      get('.tc-marker').setAttribute('d','M'+Math.max(1,Math.min(287,3*i))+' 0v70');
      get('strong').textContent=metres(n)+' above low';
      get('.tc-local').textContent=stamp(local)+' local';
    });
  }
  // A saved comparison always identifies the same two stations, window and instant.
  const saved = new URL(location.href).searchParams.get('tide')?.split('.');
  if (saved?.length === 4 && Object.hasOwn(ports,saved[0]) && Object.hasOwn(ports,saved[1]) &&
      Object.hasOwn(ports[saved[0]].windows,saved[2]) && Object.hasOwn(ports[saved[1]].windows,saved[2]) &&
      /^\d{1,2}$/.test(saved[3]) && Number(saved[3]) <= Number(slider.max)) {
    pair[0].select.value=saved[0];
    pair[1].select.value=saved[1];
    day.value=saved[2];
    slider.value=saved[3];
  }
  el('coasts').onclick=()=>{
    pair[0].select.value='00270';
    pair[1].select.value='07735';
    slider.value=ports['00270'].windows[day.value].high;
    configure();
  };
  if (navigator.clipboard?.writeText) {
    el('copy').hidden=false;
    el('copy').onclick=async()=>{
      pause();
      const href=el('link').href;
      let message;
      try {
        await navigator.clipboard.writeText(href);
        message='Copied both stations, the date and the time.';
      } catch {
        message='Use “Link to this comparison” to open or copy the address.';
      }
      if (el('link').href===href) el('status').textContent=message;
    };
  }
  day.onchange=configure;
  slider.oninput=()=>{stop(true);draw();};
  configure();
  el('play').hidden=false;
  el('static').hidden=true;
})();
