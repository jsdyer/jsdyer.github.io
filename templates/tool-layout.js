// Built both on its own and into the existing shared script for older tools.
// No storage, measurement, timers, third-party requests or HTML from records.
(function layout() {
  if (location.origin !== 'https://coolcode.ca' || window.top !== window) return;
  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', layout, {once:true});
    return;
  }
  const {settings, groups, tools, stories} = /*LAYOUT*/null;
  const path = location.pathname;
  const tool = path.split('/')[1];
  const atRoot = path === "/" + tool + "/" || path === "/" + tool + "/index.html";
  const isTool = tools.includes(tool);
  const home = ['/', '/index.html', '/v1/', '/v1/index.html'].includes(path);
  const editorial = /^\/(about|directory|field-notes|topics|datasets|results)(\/|$)/.test(path);
  const body = document.body;
  if (!body || (!home && !isTool && !editorial) || settings.excludeTools.includes(tool) ||
      body.hasAttribute('data-no-coolcode-layout') || body.hasAttribute('data-cc-layout')) return;
  body.setAttribute('data-cc-layout', '');
  const discovery = !document.querySelector('[data-no-coolcode-discovery]');

  function element(tag, text) {
    const node = document.createElement(tag);
    if (text) node.textContent = text;
    return node;
  }
  function link({label, href}) {
    const a = element('a', label);
    a.setAttribute('href', href);
    return a;
  }
  // A tool can graduate to its own static identity without coordinating a hub release.
  const icons = [...document.querySelectorAll('link[rel~="icon" i]')];
  const branded = isTool && icons.every(icon => icon.href === location.origin + '/favicon.svg')
    && settings.marks[tools.indexOf(tool)] === '1';
  const markURL = '/assets/tool-marks/' + tool + '.svg';
  if (branded) {
    const icon = element('link');
    icon.rel = 'icon';
    icon.type = 'image/svg+xml';
    icon.href = markURL;
    document.head.append(icon);
  }
  function panel(tag) {
    const host = element(tag);
    if (branded) host.setAttribute('data-mark', tool);
    host.hidden = true;
    host.setAttribute('data-nosnippet', '');
    const root = host.attachShadow({mode:'open'});
    const css = element('link');
    css.rel = 'stylesheet';
    css.href = location.origin + '/assets/tool-layout.css';
    css.referrerPolicy = 'no-referrer';
    css.onload = () => { host.hidden = false; };
    css.onerror = () => host.remove();
    root.append(css);
    return host;
  }
  const heading = document.querySelector('h1');
  if (branded && heading && atRoot
      && !heading.querySelector('img,svg,[aria-hidden=true]')) {
    const mark = element('img');
    mark.alt = '';
    mark.width = mark.height = 48;
    mark.referrerPolicy = 'no-referrer';
    mark.style.width = mark.style.height = 'clamp(32px, 1em, 72px)';
    mark.style.verticalAlign = '-0.12em';
    mark.style.marginInlineEnd = '0.21em';
    mark.style.display = 'inline-block';
    mark.onerror = () => mark.remove();
    mark.src = markURL;
    heading.prepend(mark);
  }
  if (isTool && heading && settings.notice && !document.querySelector('[data-coolcode-commitments]')) {
    const intro = heading.nextElementSibling;
    const holder = panel('cc-notice');
    const notice = element('small');
    notice.setAttribute('data-coolcode-commitments', '');
    notice.append(settings.notice.text + ' · ', link(settings.notice));
    holder.shadowRoot.append(notice);
    (intro?.tagName === 'P' ? intro : heading).after(holder);
  }
  // Only the landing page represents the whole tool. A record can have its own dates.
  const dated = settings.dates[tools.indexOf(tool)];
  if (isTool && heading && dated && atRoot) {
    const [day, source] = dated.split('+');
    const pretty = value => {
      const iso = value.length === 2 ? settings.datePrefix + value : value;
      return new Date(iso).toLocaleDateString('en-GB',
        {day:'numeric',month:'short',year:'numeric',timeZone:'UTC'});
    };
    const code = day && 'Tool last updated ' + pretty(day);
    let data = '';
    if (source !== undefined && !document.querySelector('[data-coolcode-data-date]')) {
      data = source ? settings.dateLabels[Number(source[0])] + ' ' + pretty(source.slice(1)) + ' (catalogue)' : 'Data dates';
    }
    const label = [code, data].filter(Boolean).join(' · ');
    if (label) {
      const holder = document.querySelector('cc-notice') || panel('cc-notice');
      const stamp = link({label, href:'/updates/#' + tool});
      stamp.className = 'updated';
      stamp.title = 'Recorded in the CoolCode catalogue. See code changes and all source dates.';
      holder.shadowRoot.append(stamp);
      if (!holder.isConnected) {
        const intro = heading.nextElementSibling;
        (document.querySelector('[data-coolcode-commitments]') || (intro?.tagName === 'P' ? intro : heading)).after(holder);
      }
    }
  }
  // Offer a concrete starting point on an unconfigured tool. A restrictive
  // connection policy or a cached script must never interfere with the tool.
  // Some tools write their default filters into the address before this runs.
  // Use the incoming navigation to distinguish a saved query from those defaults.
  const arrival = performance.getEntriesByType('navigation')[0]?.name || location.href;
  if (discovery && heading && settings.examples[tools.indexOf(tool)] === '1' &&
      atRoot && !new URL(arrival).search && !location.hash) {
    fetch('/assets/examples/' + tool + '.json', {credentials:'omit', referrerPolicy:'no-referrer'})
      .then(r => r.ok ? r.json() : [])
      .then(rows => {
        const choices = rows.filter(([url, title]) => url.startsWith('/' + tool + '/') && title);
        if (location.hash) return;
        const holder = document.querySelector('cc-notice') || panel('cc-notice');
        const guides = rows.filter(([url,title,answer]) => /^\/facts\/questions\/[a-z0-9-]+\/$/.test(url) && title && answer);
        for (const [href, title, answer] of rows) {
          if (!/^\/facts\/[a-z0-9-]+\/#[a-z0-9-]+$/.test(href) || !title || !answer) continue;
          const question = element('details');
          question.className = 'question';
          question.append(element('summary', title), element('p', answer),
            link({href:location.origin + href, label:'See the records and explanation →'}));
          holder.shadowRoot.prepend(question);
        }
        if (guides.length) {
          const box = element('details');
          box.className = 'question';
          box.append(element('summary', guides[0][1]), element('p', guides[0][2]));
          for (const [i,[href,title]] of guides.entries()) {
            const line = element('p');
            line.append(link({href, label:i ? title : 'Full answer and sources →'}));
            box.append(line);
          }
          box.append(link({href:'/facts/questions/',label:'Browse all questions →'}));
          holder.shadowRoot.prepend(box);
        }
        if (!holder.isConnected && (choices.length || holder.shadowRoot.querySelector('details'))) heading.after(holder);
        if (!choices.length) return;
        const box = element('div');
        box.className = 'examples';
        const example = element('a');
        example.setAttribute('aria-live','polite');
        let i = 0;
        function show() {
          const [url, title] = choices[i];
          example.href = location.origin + url;
          example.textContent = title + ' →';
        }
        show();
        box.append(element('strong','Explore'), example);
        if (choices.length > 1) {
          const next = element('button','Next example');
          next.type = 'button';
          next.onclick = () => { i = (i + 1) % choices.length; show(); };
          box.append(next);
        }
        const last = holder.shadowRoot.querySelector('.question:last-of-type');
        if (last) last.after(box);
        else holder.shadowRoot.prepend(box);
      }).catch(() => {});
  }
  if (isTool && settings.footer.length) {
    const bottom = panel('cc-links');
    const nav = element('nav');
    nav.setAttribute('aria-label', 'Around CoolCode');
    const example = settings.handoffs?.[tools.indexOf(tool)];
    if (example) nav.append(link({label:'Try two tools together →', href:'/connections/#pass-' + example}));
    for (const index of settings.subjects[tools.indexOf(tool)] || []) {
      const slug = Object.keys(groups)[index];
      nav.append(link({href:'/facts/' + slug + '/', label:groups[slug][0] + ' facts and quiz'}));
    }
    if (settings.questions[tools.indexOf(tool)] === '1') {
      nav.append(link({href:'/facts/questions/?tool='+encodeURIComponent(tool), label:'Questions about this tool'}));
    }
    nav.append(link({href:'/link/#tool='+tool,label:'Share or link to this tool'}), ...settings.footer.map(link));
    bottom.shadowRoot.append(nav);
    body.append(bottom);
  }
  if (!discovery && !settings.announcement) return;
  const facts = Object.entries(groups).flatMap(([slug, [topic, cards]]) =>
    cards.map(([id, fact]) => ({topic, fact, href: '/facts/' + slug + '/#' + id})));
  const guides = discovery && isTool && atRoot ? settings.connections.filter(row => row[2].includes(tools.indexOf(tool))) : [];
  if (!guides.length && !settings.announcement && !(settings.showFacts && facts.length)) return;
  const top = panel('cc-discovery');
  const bar = element('aside');
  bar.setAttribute('aria-label', 'Discover CoolCode');
  top.shadowRoot.append(bar);
  if (discovery && stories[tool] && atRoot) {
    const story = link(stories[tool]);
    story.className = 'announcement';
    story.textContent = 'Try it · ' + story.textContent + ' →';
    bar.append(story);
  }
  for (const [href, label] of guides) {
    const guide = link({label:label + ' →', href});
    guide.className = 'announcement';
    bar.append(guide);
  }
  if (settings.announcement) {
    const note = link(settings.announcement);
    note.className = 'announcement';
    bar.append(note);
  }
  if (discovery && settings.showFacts && facts.length) {
    const row = element('div');
    row.className = 'row';
    const brand = link(settings.header);
    brand.className = 'brand';
    const fact = element('a');
    fact.className = 'fact';
    fact.setAttribute('aria-live','polite');
    fact.setAttribute('aria-atomic','true');
    const next = element('button', '↻ ' + settings.shuffleLabel);
    next.type = 'button';
    next.title = 'Show another fact';
    next.setAttribute('aria-label', settings.shuffleLabel + ' fact');
    const deck = /*FACT_DECK*/null;
    const another = deck(facts);
    function draw() {
      const item = another();
      fact.href = location.origin + item.href;
      fact.replaceChildren(element('strong', item.topic + ' · '), item.fact + ' ',
        element('span', settings.evidenceLabel + ' →'));
    }
    draw();
    next.addEventListener('click', draw);
    // A blocked request leaves the local deck fully usable.
    next.addEventListener('click', () => {
      const known = new Set(facts.map(item => item.href));
      fetch('/facts/discovery.json', {credentials:'omit', referrerPolicy:'no-referrer'})
        .then(response => response.ok ? response.json() : [])
        .then(rows => {
          for (const item of rows) {
            if (!/^\/facts\/[a-z0-9-]+\/#[a-z0-9-]+$/.test(item.href) || known.has(item.href)) continue;
            if (typeof item.topic !== 'string' || typeof item.fact !== 'string') continue;
            known.add(item.href);
            another.add(item);
          }
        }).catch(() => {});
    }, {once:true});
    const close = element('button', '×');
    close.type = 'button';
    close.className = 'close';
    close.title = 'Hide this fact';
    close.setAttribute('aria-label', close.title);
    close.addEventListener('click', () => {
      const target = document.querySelector('main') || heading;
      if (target) {
        if (!target.hasAttribute('tabindex')) target.tabIndex = -1;
        target.focus({preventScroll:true});
      }
      row.remove();
      if (!bar.children.length) top.remove();
    });
    row.append(brand, fact);
    if (facts.length > 1) row.append(next);
    row.append(close);
    bar.append(row);
  }
  const slot = document.querySelector('[data-coolcode-header]');
  const mast = !isTool && body.querySelector(':scope > header');
  const main = document.querySelector('main');
  if (slot) slot.append(top);
  else if (mast) mast.after(top);
  else if (getComputedStyle(body).display.includes('grid') && main) main.prepend(top);
  else {
    const first = Array.from(body.children).find(el =>
      !el.matches('script,style,link,noscript,template,[hidden],a[href^="#"],.skip,.skip-link,cc-links'));
    if (first) first.before(top);
    else body.prepend(top);
  }
})();
