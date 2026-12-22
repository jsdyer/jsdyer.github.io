// The saved edition and its evidence links remain readable without scripts.
(async () => {
  const root = document.querySelector('.ld[data-checked]');
  if (!root) return;
  const find = selector => root.querySelector(selector);
  const full = root.classList.contains('ld-full');
  const grid = find('.ld-grid'), more = find('.ld-more');
  const topic = find('#ld-topic'), query = find('#ld-query');
  const buttons = [...root.querySelectorAll('[data-days]')];
  const params = new URLSearchParams(location.search);
  const day = 86400000;
  let days = full && ['1','7','30'].includes(params.get('days')) ? Number(params.get('days')) : full ? 30 : 7;
  let offset = 0;
  function element(tag, text, cls) {
    const el = document.createElement(tag);
    el.textContent = text;
    if (cls) el.className = cls;
    return el;
  }
  function link(text, href) {
    const a = element('a', text);
    if (new URL(href,location.href).protocol.match(/^https?:$/)) a.href = href;
    return a;
  }
  function headline(r) {
    const box = element('article','','ld-line');
    box.id = r.id;
    box.dataset.topic = r.topic;
    const date = new Date(r.when).toLocaleDateString('en-GB',{timeZone:'UTC',day:'numeric',month:'short',year:'numeric'});
    const time = element('time',date);
    time.dateTime = r.when;
    const heading = element('h3', '');
    heading.append(link(r.title, '/latest/#'+r.id));
    box.append(element('span',r.kind),heading,time);
    return box;
  }
  let rows;
  if (full) {
    rows = [...grid.children].map(node => ({node,...node.dataset,search:node.textContent.toLowerCase()}));
    topic.value = params.get('topic') || '';
    if (!topic.value) topic.value = '';
    query.value = params.get('q') || '';
  } else {
    // The three published picks are already in the HTML. Fetch the longer
    // edition only near this shelf, including direct links and keyboard focus.
    if ('IntersectionObserver' in window && location.hash !== '#latest' && !root.contains(document.activeElement)) {
      await new Promise(resolve => {
        const start = () => {
          observer.disconnect();
          root.removeEventListener('focusin', start);
          removeEventListener('hashchange', jump);
          resolve();
        };
        const jump = () => { if (location.hash === '#latest') start(); };
        const observer = new IntersectionObserver(entries => {
          if (entries.some(entry => entry.isIntersecting)) start();
        }, {rootMargin:'350px'});
        root.addEventListener('focusin', start);
        addEventListener('hashchange', jump);
        observer.observe(root);
      });
    }
    try {
      const response = await fetch('/latest/items.json');
      if (!response.ok) return;
      const edition = await response.json();
      if (edition.checked !== root.dataset.checked) return;
      rows = edition.items;
    } catch { return; }
  }
  // Rotate subjects between visits. Within each, surface a different source
  // before going back to another reading from the same feed.
  const rotation = Math.random();
  function render(initial = false) {
    const now = Date.now();
    const start = days === 1 ? now-day : Math.floor(now/day)*day-(days-1)*day;
    const terms = full ? query.value.toLowerCase().trim().split(/\s+/) : [];
    const hits = rows.filter(r => {
      const t = Date.parse(r.when);
      return t >= start && t <= now && (days !== 1 || r.when.length > 10)
        && (!full || ((!topic.value || r.topic === topic.value) && terms.every(term => r.search.includes(term))));
    });
    for (const b of buttons) b.setAttribute('aria-pressed',String(+b.dataset.days === days));
    let count = hits.length;
    let message = count ? '' : 'No matching highlights. Try a longer period'+(full?' or clear the filters':'')+'.';
    if (full) {
      const target = initial && hits.findIndex(r => '#'+r.node.id === location.hash);
      if (target > 0) offset = Math.floor(target/12)*12;
      const visible = new Set(hits.slice(0,offset+12));
      for (const r of rows) r.node.hidden = !visible.has(r);
      more.hidden = visible.size >= count;
      if (count) message = 'Showing '+visible.size+' of '+count+' highlights, newest dates first.';
      if (!initial) {
        const url = new URL(location.href);
        for (const [key,value] of Object.entries({days,topic:topic.value,q:query.value.trim()}))
          value ? url.searchParams.set(key,value) : url.searchParams.delete(key);
        if (url.hash.startsWith('#item-')) url.hash = '';
        history.replaceState(history.state,'',url);
      }
    } else {
      // Balance significance and age, then give each subject a turn.
      const score = r => r.weight - 5*(now-Date.parse(r.when))/(days*day)
        + (days === 7 && now-Date.parse(r.when) < day ? 2 : 0);
      hits.sort((a,b) => score(b)-score(a));
      const groups = new Map();
      for (const r of hits) {
        if (!groups.has(r.topic)) groups.set(r.topic,[]);
        groups.get(r.topic).push(r);
      }
      const byTopic = [...groups.values()].map(group => {
        const sources = new Set();
        const first = [], rest = [];
        for (const item of group) {
          (sources.has(item.tool) ? rest : first).push(item);
          sources.add(item.tool);
        }
        return first.concat(rest);
      });
      const startTopic = Math.floor(rotation * byTopic.length);
      const order = byTopic.slice(startTopic).concat(byTopic.slice(0, startTopic));
      const ranked = [];
      while (ranked.length < count) for (const group of order) if (group.length) ranked.push(group.shift());
      if (offset >= count) offset = 0;
      const shown = ranked.slice(offset,offset+3);
      grid.replaceChildren(...shown.map(headline));
      more.hidden = count <= 3;
      more.textContent = offset+3 >= count ? 'Back to first highlights' : 'More highlights';
      find('.ld-all').href = '/latest/?days='+days;
      if (count) message = 'Showing '+(offset+1)+'–'+(offset+shown.length)+' of '+count+' · Checked '+
        new Date(root.dataset.checked).toLocaleDateString('en-GB',{day:'numeric',month:'short',year:'numeric',timeZone:'UTC'})+' UTC.';
    }
    if (full || days === 1) message += days === 1 ? ' Only records with a known time qualify.' : ' Dates without a time are included.';
    if (now-Date.parse(root.dataset.checked) > day/2) message += ' The latest check is overdue. Check the edition date.';
    find('.ld-status').textContent = message;
  }
  const reset = () => { offset = 0; render(); };
  for (const b of buttons) b.onclick = () => { days = +b.dataset.days; reset(); };
  if (full) {
    topic.onchange = reset;
    query.oninput = reset;
  }
  more.onclick = () => {
    const previous = full ? grid.querySelectorAll('article:not([hidden])').length : 0;
    offset += full ? 12 : 3;
    render();
    grid.querySelectorAll('article:not([hidden]) h3 a')[previous]?.focus();
  };
  // A time link can point beyond the first page of results.
  addEventListener('hashchange', () => {
    if (!full || !location.hash.startsWith('#item-')) return;
    render(true);
    document.getElementById(location.hash.slice(1))?.scrollIntoView();
  });
  render(true);
  find('.ld-controls').hidden = false;
})();
