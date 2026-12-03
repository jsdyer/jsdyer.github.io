(() => {
  'use strict';
  const $ = id => document.getElementById(id);
  const stops = [...document.querySelectorAll('#list li')].map(li => {
    const link = li.querySelector('h3 a');
    return {li, id:li.dataset.id, title:link.textContent, url:link.href, text:li.querySelector('p').textContent};
  });
  const total = stops.length;
  if (total < 2) return;
  const find = id => stops.findIndex(s => s.id === id);
  const number = i => String(i + 1).padStart(2, '0');
  function neighbour(i, way) {
    let offset = way === 'prev' ? -1 : 1;
    if (way === 'random') offset += Math.floor(Math.random() * (total - 1));
    return (i + total + offset) % total;
  }
  let current = 0;
  function show(i) {
    current = i;
    const stop = stops[i];
    $('position').textContent = 'Demo stop ' + number(i) + ' of ' + total;
    $('title').textContent = stop.title;
    $('summary').textContent = stop.text;
    $('visit').href = stop.url;
    $('visit').textContent = 'Visit ' + stop.title + ' →';
    stops.forEach((s,j) => {
      s.node.setAttribute('aria-current', String(j === i));
      s.li.classList.toggle('current', j === i);
    });
  }
  function travel(i, jump = false) {
    if (location.hash !== '#stop/' + stops[i].id) history.pushState(null, '', '#stop/' + stops[i].id);
    show(i);
    if (jump) {
      $('visit').focus({preventScroll:true});
      $('tour').scrollIntoView({block:'start'});
    }
  }
  function readRoute() {
    const [,id,way] = location.hash.split('/');
    const i = find(id);
    if (i < 0) {
      if (!location.hash) show(0);
      return;
    }
    if (location.hash.startsWith('#go/') && ['prev','random','next'].includes(way)) {
      const j = neighbour(i, way);
      history.replaceState(null, '', '#stop/' + stops[j].id);
      travel(j, true);
    } else if (location.hash === '#stop/' + id) show(i);
  }
  stops.forEach((s,i) => {
    const node = document.createElement('button');
    node.type = 'button';
    node.textContent = number(i);
    node.setAttribute('aria-label', 'Stop ' + number(i) + ', ' + s.title);
    node.title = s.title;
    const angle = i * 2 * Math.PI / total;
    node.style.left = (50 + 38 * Math.sin(angle)) + '%';
    node.style.top = (50 - 38 * Math.cos(angle)) + '%';
    node.onclick = () => travel(i);
    $('nodes').append(node);
    s.node = node;
    const pick = document.createElement('button');
    pick.type = 'button';
    pick.textContent = 'Start here';
    pick.setAttribute('aria-label', 'Start here at ' + s.title);
    pick.onclick = () => travel(i, true);
    s.li.append(pick);
    $('origin').append(new Option(s.title, s.id));
  });
  for (const way of ['prev','random','next']) {
    $(way).onclick = () => travel(neighbour(current, way));
  }
  $('tour').hidden = false;
  show(0);
  readRoute();
  window.addEventListener('hashchange', readRoute);

  // The badge is plain HTML. Its only destinations are this trial's own
  // ID-based routes. Link targets never come from a visitor-supplied URL.
  const base = 'https://coolcode.ca/v2/webring/';
  function badge() {
    const id = $('origin').value;
    const index = find(id);
    $('neighbours').textContent = 'From ' + stops[index].title + ', Prev leads to ' +
      stops[neighbour(index, 'prev')].title + ' and Next leads to ' +
      stops[neighbour(index, 'next')].title + '.';
    const nav = document.createElement('nav');
    nav.setAttribute('aria-label', 'Canadian Webring demo');
    nav.setAttribute('style','display:inline-block;max-width:100%;text-align:center;box-sizing:border-box;border:1px solid #547e6c;border-radius:8px;background:#153d37;color:#ddf698;padding:8px 12px;font:600 14px/1.7 system-ui,sans-serif');
    const addLink = (label,hash) => {
      const a = document.createElement('a');
      a.href = base + hash;
      a.rel = 'nofollow noreferrer';
      a.setAttribute('style','color:inherit;text-decoration:underline;display:inline-block;padding:1px 3px');
      a.textContent = label;
      nav.append(a);
      return a;
    };
    const heading = addLink('Canadian Webring · Demo', '');
    heading.style.color = '#fffaf1';
    const path = $('ring-leaf').querySelector('path');
    if (path) {
      const icon = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
      icon.setAttribute('viewBox', '0 0 960 960');
      icon.setAttribute('width', '18');
      icon.setAttribute('height', '18');
      icon.setAttribute('aria-hidden', 'true');
      icon.setAttribute('style', 'vertical-align:middle;margin-right:6px;background:#fffaf1;border-radius:50%;padding:4px;box-sizing:content-box');
      icon.append(path.cloneNode(true));
      heading.prepend(icon);
    }
    nav.append(document.createElement('br'));
    addLink('← Prev', '#go/' + id + '/prev');
    nav.append(' · ');
    addLink('Random', '#go/' + id + '/random');
    nav.append(' · ');
    addLink('Next →', '#go/' + id + '/next');
    $('code').value = nav.outerHTML;
    for (const link of nav.querySelectorAll('a')) link.href = link.hash || '#stops';
    $('sample').replaceChildren(nav);
    $('status').textContent = '';
  }
  $('badge').hidden = false;
  $('origin').value = stops[current].id;
  $('origin').onchange = badge;
  badge();
  $('copy').onclick = async () => {
    try {
      await navigator.clipboard.writeText($('code').value);
      $('status').textContent = 'Sample HTML copied.';
    } catch {
      $('code').focus();
      $('code').select();
      $('status').textContent = 'HTML selected. Use your device’s Copy command.';
    }
  };
})();
