// Reuse the crawlable catalogue links. Nothing is sent when a visitor filters or shuffles.
(() => {
  const form = document.querySelector('#discover-controls');
  const group = document.querySelector('#discover-group');
  const query = document.querySelector('#discover-query');
  const results = document.querySelector('#discover-results');
  const status = document.querySelector('#discover-status');
  const norm = s => s.toLowerCase().normalize('NFD').replace(/\p{M}/gu,'');
  const entries = [...document.querySelectorAll('section .use-case-links a, #discover-connections a, #guided-starts a')].map(a => {
    const section = a.closest('section');
    const topic = section.querySelector('h2').textContent;
    const tool = a.closest('.use-case-links')?.previousElementSibling?.textContent || (section.id==='guided-starts' ? a.pathname.split('/')[1] : 'Public data connections');
    return {a,topic,tool,terms:norm([topic,tool,a.textContent].join(' '))};
  });
  if (!entries.length) return;
  for (const name of [...new Set(entries.map(e=>e.topic))].sort()) group.add(new Option(name,name));
  const back = document.querySelector('#discover-back');
  const surprise = document.querySelector('#discover-random');
  const presets = [...form.querySelectorAll('[data-query]')];
  let remaining=[], matches=[], previous=null, sets=[], position=-1;
  function display() {
    const {shown, left, random}=sets[position];
    back.disabled=position===0;
    surprise.hidden=!random;
    if (random) surprise.href=random.a.getAttribute("href");
    results.replaceChildren(...shown.map(e=>{
      const li=document.createElement('li'), label=document.createElement('small');
      label.textContent=e.topic==='Places to start' ? e.a.pathname.split('/')[1] : e.tool;
      li.append(label,e.a.cloneNode(true));
      return li;
    }));
    status.textContent=matches.length ?
      matches.length+' examples · Set '+(position+1)+(left?'':' · End of this selection') :
      'No matching examples. Try Everything or clear a filter.';
    const more=form.querySelector('button[type=submit]');
    more.hidden=back.hidden=matches.length<=4;
    more.textContent=left?'Next examples':'Shuffle again';
  }
  function deal() {
    if (position+1<sets.length) { position++; display(); return; }
    if (!remaining.length) { remaining=matches.slice(); sets=[]; }
    const shown=[];
    while (remaining.length && shown.length<4) {
      // Rotate tools so large result collections do not fill every suggestion.
      const choices=[...new Set(remaining.map(e=>e.tool))];
      const fresh=choices.filter(t=>!shown.some(e=>e.tool===t));
      const pool=fresh.length?fresh:choices;
      const tool=pool[Math.floor(Math.random()*pool.length)];
      const rows=remaining.filter(e=>e.tool===tool);
      let item=rows[Math.floor(Math.random()*rows.length)];
      if (!shown.length && item===previous && remaining.length>1) item=remaining.find(e=>e!==previous);
      remaining.splice(remaining.indexOf(item),1);
      shown.push(item);
    }
    previous=shown[0];
    const pool=remaining.length ? remaining : shown;
    sets.push({shown,left:remaining.length,random:pool[Math.floor(Math.random()*pool.length)]});
    position=sets.length-1;
    display();
  }
  function filter() {
    const term=norm(query.value.trim());
    const words=term.split(/\s+/);
    matches=entries.filter(e=>(!group.value||group.value===e.topic)&&words.every(w=>e.terms.includes(w)));
    for (const button of presets) button.setAttribute('aria-pressed',String(!group.value&&norm(button.dataset.query)===term));
    remaining=[]; sets=[]; position=-1;
    deal();
  }
  back.onclick=()=>{if(position>0){position--;display();}};
  for (const button of presets) button.onclick=()=>{group.value='';query.value=button.dataset.query;filter();};
  form.onsubmit=e=>{e.preventDefault();deal();};
  form.onreset=e=>{e.preventDefault();group.value='';query.value='';filter();};
  group.onchange=query.oninput=filter;
  form.hidden=false;
  filter();
})();
