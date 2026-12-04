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
  function configure() {
    for (const card of pair) {
      const {get,select,source}=card;
      const port=ports[select.value], w=port.windows[day.value];
      get('.tc-name').textContent=port.name;
      card.port=port;
      card.w=w;
      source.href=w.url;
      source.textContent=port.name+' predictions';
      get('.tc-range').textContent='24-hour range · '+metres(w.levels[w.high]);
      get('.tc-line').setAttribute('d',w.levels.map((n,i)=>(i?'L':'M')+(3*i)+' '+(65-n*.375)).join(''));
      for (const [key,selector] of [['low','button:first-child'],['high','button:last-child']]) {
        const button=get(selector);
        button.setAttribute('aria-label',button.textContent+' sample at '+port.name);
        button.onclick=()=>{slider.value=w[key];draw();};
      }
    }
    draw();
  }
  function draw() {
    const i=Number(slider.value), time=Date.parse(day.value+'T07:00:00Z')+i*900000;
    el('time').textContent=stamp(time)+' UTC';
    slider.setAttribute('aria-valuetext',el('time').textContent);
    const lines=pair.map(({get,port,w})=>{
      const n=w.levels[i];
      const local=time+port.offset*3600000, hour=new Date(local).getUTCHours();
      get('.tc-sky').setAttribute('fill',hour<6||hour>=21?'#37486a':'#fee2b5');
      get('.tc-shore').setAttribute('transform','translate(0 '+(52-n*.8)+')');
      get('.tc-boat').setAttribute('transform','translate(0 '+(182-n*.8)+')');
      get('.tc-marker').setAttribute('d','M'+Math.max(1,Math.min(287,3*i))+' 0v70');
      get('strong').textContent=metres(n)+' above low';
      get('.tc-local').textContent=stamp(local)+' local';
      return port.name+' spans '+metres(w.levels[w.high]);
    });
    const [a,b]=pair.map(c=>c.w.levels[c.w.high]);
    el('story').textContent=a===b?'Both selections have the same rounded range. Try another station or date.':
      'Over these 24 hours, '+lines.join(' and ')+'. The difference is '+metres(Math.abs(a-b))+' on the rounded scale.';
  }
  day.onchange=configure;
  slider.oninput=draw;
  configure();
  el('play').hidden=false;
  el('static').hidden=true;
})();
