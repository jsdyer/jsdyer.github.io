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
  let remaining=[], matches=[], previous=null;
  function deal() {
    if (!remaining.length) remaining=matches.slice();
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
    results.replaceChildren(...shown.map(e=>{
      const li=document.createElement('li'), label=document.createElement('small');
      label.textContent=e.topic==='Places to start' ? e.a.pathname : e.tool;
      li.append(e.a.cloneNode(true),document.createElement('br'),label);
      return li;
    }));
    status.textContent=matches.length ?
      'Showing '+shown.length+' of '+matches.length+' matching links. '+(remaining.length?'':'You’ve reached the end of this selection.') :
      'No matching links. Try a shorter search or choose all subjects.';
    form.querySelector('button[type=submit]').disabled=matches.length<=4;
  }
  function filter() {
    const words=norm(query.value.trim()).split(/\s+/);
    matches=entries.filter(e=>(!group.value||group.value===e.topic)&&words.every(w=>e.terms.includes(w)));
    remaining=[];
    deal();
  }
  form.onsubmit=e=>{e.preventDefault();deal();};
  form.onreset=e=>{e.preventDefault();group.value='';query.value='';filter();};
  group.onchange=query.oninput=filter;
  form.hidden=false;
  filter();
})();
