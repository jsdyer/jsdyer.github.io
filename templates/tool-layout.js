// Built both on its own and into the existing shared script for older tools.
// No storage, timers, third-party requests or HTML from records.
// Only the counter include supplies an optional aggregate suggestion hook.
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
  const toolIndex = tools.indexOf(tool);
  // The catalogue packs per-tool availability into one digit.
  const flags = Number(settings.flags[toolIndex]);
  const isTool = toolIndex >= 0;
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
    && Boolean(flags & 1);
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
  // Keep the working surface first, including when landing directly on a record.
  // A page can opt into an earlier position immediately after its primary result.
  function afterResult(panel) {
    const slot = document.querySelector('[data-coolcode-after-result]');
    if (slot) { slot.append(panel); return; }
    const before = body.querySelector(':scope > cc-links');
    if (before) before.before(panel);
    else body.append(panel);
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
    const holder = panel('cc-notice');
    const notice = element('small');
    notice.setAttribute('data-coolcode-commitments', '');
    notice.append(settings.notice.text + ' · ', link(settings.notice));
    holder.shadowRoot.append(notice);
    afterResult(holder);
  }
  // Only the landing page represents the whole tool. A record can have its own dates.
  const dated = settings.dates.split(',')[toolIndex];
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
      if (!holder.isConnected) afterResult(holder);
    }
  }
  // Offer a concrete starting point on an unconfigured tool. A restrictive
  // connection policy or a cached script must never interfere with the tool.
  // Some tools write their default filters into the address before this runs.
  // Use the incoming navigation to distinguish a saved query from those defaults.
  const arrival = performance.getEntriesByType('navigation')[0]?.name || location.href;
  const incoming = new URL(arrival);
  const landing = atRoot && !incoming.search && !incoming.hash && !location.hash;
  if (discovery && heading && Boolean(flags & 2) && landing) {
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
        if (!holder.isConnected && (choices.length || holder.shadowRoot.querySelector('details'))) afterResult(holder);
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
  let nav;
  if (isTool && settings.footer.length) {
    const bottom = panel('cc-links');
    nav = element('nav');
    nav.setAttribute('aria-label', 'Around CoolCode');
    const example = settings.handoffs.split(',')[toolIndex];
    if (example) nav.append(link({label:'Try two tools together →', href:'/connections/#pass-' + example}));
    for (const index of settings.subjects.split(',')[toolIndex]?.split('.').filter(Boolean) || []) {
      const slug = Object.keys(groups)[index];
      nav.append(link({href:'/facts/' + slug + '/', label:groups[slug][0] + ' facts and quiz'}));
    }
    if (Boolean(flags & 4)) {
      nav.append(link({href:'/facts/questions/?tool='+encodeURIComponent(tool), label:'Questions about this tool'}));
    }
    nav.append(link({href:'/link/#tool='+tool,label:'Share or link to this tool'}), ...settings.footer.map(link));
    bottom.shadowRoot.append(nav);
    body.append(bottom);
  }
  // Saved filters and fragment links keep the same toolbar. Only the
  // extra examples above depend on arriving without a saved selection.
  const child = path.split('/')[2];
  const source = settings.merged[child] === tool ? child : tool;
  const cardIndex = settings.featureCards[source] ?? settings.suggestions[toolIndex];
  const question = settings.showFacts && (isTool || source !== tool) &&
    !document.querySelector('html[data-coolcode-redirect],meta[name="robots" i][content*="noindex" i],meta[http-equiv="refresh" i]') &&
    cardIndex != null && settings.prompts.map(column => column.split('|')[cardIndex]);
  // The builder only omits the index on an exact ASCII label match.
  const target = question && (tools[question[3]] || question[0].toLowerCase().replaceAll(' ', ''));
  const strip = discovery || question;
  if (!strip && !settings.announcement) return;
  const facts = Object.entries(groups).flatMap(([slug, [topic, cards]]) =>
    cards.map(([anchor, fact]) => {
      const id = anchor[0] === '!' ? anchor.slice(1) : slug + '-' + anchor;
      return {topic, fact, href: '/facts/' + slug + '/#' + id};
    }));
  const guides = discovery && isTool && atRoot ? settings.connections.filter(row => row[2].includes(toolIndex)) : [];
  if (!guides.length && !settings.announcement && !(settings.showFacts && facts.length)) return;
  const top = panel('cc-discovery');
  const bar = element('aside');
  bar.setAttribute('aria-label', 'Discover CoolCode');
  top.shadowRoot.append(bar);
  // Keep just one invitation above the work. Older guides and stories
  // remain reachable alongside the other tool links on these pages.
  function recommend(item) {
    if (question && nav) nav.append(item);
    else {
      item.className = 'announcement';
      bar.append(item);
    }
  }
  if (discovery && stories[tool] && atRoot) {
    const story = link(stories[tool]);
    story.textContent = 'Try it · ' + story.textContent + ' →';
    recommend(story);
  }
  for (const [href, label] of guides) recommend(link({label:label + ' →', href}));
  if (settings.announcement) {
    const note = link(settings.announcement);
    note.className = 'announcement';
    bar.append(note);
  }
  if (strip && settings.showFacts && facts.length) {
    const row = element('div');
    row.className = 'row';
    const brand = link(settings.header);
    brand.className = 'brand';
    const fact = element('a');
    fact.className = 'fact';
    fact.setAttribute('aria-live','polite');
    fact.setAttribute('aria-atomic','true');
    const prompt = element('strong', 'Try this');
    prompt.className = 'brand';
    const next = element('button', '↻ ' + (question ? 'Shuffle' : settings.shuffleLabel));
    next.type = 'button';
    next.title = question ? 'Shuffle question and facts' : 'Show another fact';
    next.setAttribute('aria-label', question ? next.title : settings.shuffleLabel + ' fact');
    const close = element('button', '×');
    close.type = 'button';
    close.className = 'close';
    const deck = /*FACT_DECK*/null;
    const another = deck(facts);
    let position = 0;
    let observer;
    let shown = false;
    function visible() {
      return prompt.isConnected && !top.hidden && !document.prerendering &&
        document.visibilityState === 'visible' && fact.getClientRects().length &&
        fact.checkVisibility?.({visibilityProperty:true, opacityProperty:true}) !== false;
    }
    function record(kind) {
      window.coolcodeSuggestionEvent?.({type:'suggestion', tool:source, kind, target});
    }
    function show() {
      if (shown || !visible()) return;
      shown = true;
      observer?.disconnect();
      document.removeEventListener('visibilitychange', watch);
      record('show');
    }
    function watch() {
      if (shown || !observer) return;
      observer.disconnect();
      if (prompt.parentNode && document.visibilityState === 'visible') observer.observe(fact);
    }
    if (question) {
      if ('IntersectionObserver' in window) {
        observer = new IntersectionObserver(entries => {
          if (entries.at(-1).intersectionRatio >= 0.5) show();
        }, {threshold:0.5});
        document.addEventListener('visibilitychange', watch);
        if (document.prerendering) document.addEventListener('prerenderingchange', watch, {once:true});
      }
      let followed = false;
      function follow(event) {
        if (followed || !event.isTrusted || event.defaultPrevented ||
            event.button !== (event.type === 'click' ? 0 : 1) || !visible()) return;
        followed = true;
        show();
        record('follow');
      }
      fact.addEventListener('click', follow);
      fact.addEventListener('auxclick', follow);
    }
    function draw() {
      const suggest = question && position++ % 4 === 0;
      close.title = suggest ? 'Dismiss question' : 'Hide this fact';
      close.setAttribute('aria-label', close.title);
      if (suggest) {
        const [name, text, path = ''] = question;
        brand.replaceWith(prompt);
        fact.href = location.origin + '/' + target + '/' + path;
        fact.referrerPolicy = 'no-referrer';
        fact.replaceChildren(text + ' ', element('span', name + ' →'));
        watch();
        return;
      }
      prompt.replaceWith(brand);
      observer?.disconnect();
      const item = another();
      fact.href = location.origin + item.href;
      fact.replaceChildren(element('strong', item.topic + ' · '), item.fact + ' ',
        element('span', settings.evidenceLabel + ' →'));
    }
    row.append(brand, fact);
    if (question || facts.length > 1) row.append(next);
    row.append(close);
    bar.append(row);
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
    close.addEventListener('click', () => {
      observer?.disconnect();
      document.removeEventListener('visibilitychange', watch);
      const target = document.querySelector('main') || heading;
      if (target) {
        if (!target.hasAttribute('tabindex')) target.tabIndex = -1;
        target.focus({preventScroll:true});
      }
      row.remove();
      if (!bar.children.length) top.remove();
    });
  }
  const slot = document.querySelector('[data-coolcode-header]');
  const mast = !isTool && body.querySelector(':scope > header');
  const main = document.querySelector('main');
  if (isTool && !slot) afterResult(top);
  else if (slot) slot.append(top);
  else if (mast) mast.after(top);
  else if (getComputedStyle(body).display.includes('grid') && main) main.prepend(top);
  else {
    const first = Array.from(body.children).find(el =>
      !el.matches('script,style,link,noscript,template,[hidden],a[href^="#"],.skip,.skip-link,cc-links'));
    if (first) first.before(top);
    else body.prepend(top);
  }
})();
