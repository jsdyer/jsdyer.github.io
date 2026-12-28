// Shared by tool pages and editorial pages. The full search index loads on demand.
(function finder() {
  if (location.origin !== 'https://coolcode.ca' || window.top !== window) return;
  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', finder, {once:true});
    return;
  }
  const names = /*NAMES*/null;
  const picks = /*PICKS*/null;
  // Preserve catalogue offsets even when a tool opts out of the header.
  const ids = [];
  for (const [id,title,neighbours] of /*TOOLS*/[]) {
    ids.push(id);
    if (title) names[id] = title;
    picks[id] = neighbours;
  }
  const hints = /*HINTS*/null;
  const reviewed = /*RELATED*/null;
  const section = location.pathname.split('/')[1];
  const homepage = ["/","/index.html"].includes(location.pathname);
  const name = homepage || Object.hasOwn(names, section) && names[section];
  if (!name || !document.body || document.body.hasAttribute('data-no-coolcode-layout') ||
      document.querySelector('cc-finder, [data-site-finder] #matches')) return;
  const node = (tag, text) => {
    const el = document.createElement(tag);
    if (text) el.textContent = text;
    return el;
  };
  function link(title, href) {
    const a = node('a', title);
    a.href = href;
    a.referrerPolicy = 'no-referrer';
    return a;
  }
  const path = location.pathname.replace(/index[.]html$/, '');
  const suggestions = (picks[path] || picks[section] || picks['']).map(i => ids[i])
    .filter(id => names[id]).map(owner => ({
      href:'/' + owner + '/', title:names[owner], group:'Tool', kind:'tool', owner
    }));
  // The homepage and its visual routes already have a catalogue search form.
  // Enhance that input with the same suggestions instead of adding another bar.
  const form = document.querySelector('form[data-site-finder]');
  if (form) {
    attach(form, form.querySelector('#tool-search'), document);
    return;
  }
  const host = node('cc-finder');
  host.hidden = true;
  host.setAttribute('data-nosnippet','');
  const root = host.attachShadow({mode:'open'});
  const css = node('link');
  css.rel = 'stylesheet';
  css.href = '/assets/tool-finder.css';
  css.referrerPolicy = 'no-referrer';
  css.onload = () => { host.hidden = false; };
  css.onerror = () => host.remove();
  const bar = node('nav');
  bar.setAttribute('aria-label','CoolCode navigation');
  const trail = node('div');
  const home = '/' + section + '/';
  const current = link(name, home);
  const paths = /*MARKS*/null;
  const pathIcon = paths[ids.indexOf(section)];
  const mark = pathIcon === '' ? '/assets/browser-icons/' + section + '.svg' : pathIcon;
  if (mark) {
    const icons = [...document.querySelectorAll('link[rel~="icon" i]')];
    if (icons.every(el => !el.getAttribute('href') || el.href === 'data:,' ||
        (new URL(el.href,location.href).origin === location.origin &&
         /^\/favicon[.](svg|ico)$/.test(new URL(el.href,location.href).pathname)))) {
      const icon = node('link');
      icon.rel = 'icon';
      icon.href = mark;
      icon.referrerPolicy = 'no-referrer';
      icons.forEach(el => el.remove());
      document.head.append(icon);
    }
    const image = node('img');
    image.alt = '';
    image.width = image.height = 24;
    image.referrerPolicy = 'no-referrer';
    image.onerror = () => image.remove();
    image.src = mark;
    current.prepend(image);
  }
  const subpage = ![home,home+'index.html'].includes(location.pathname) || !!location.search || !!location.hash;
  if (subpage) current.append(node('small','Home'));
  else current.setAttribute('aria-current','page');
  current.title = 'Open ' + name + ' home';
  const sep = node('span','/');
  sep.setAttribute('aria-hidden','true');
  trail.append(link('CoolCode','/'));
  if (!homepage) trail.append(sep,current);
  const search = node('div');
  search.setAttribute('role','search');
  search.setAttribute('aria-label','Across CoolCode');
  const input = node('input');
  input.type = 'search';
  const count = Number(reviewed?.[ids.indexOf(section)] || 0);
  input.placeholder = count ? 'Find a tool…' : 'Find a tool or page…';
  input.setAttribute('aria-label','Find a CoolCode tool or page');
  input.autocomplete = 'off';
  input.spellcheck = false;
  input.enterKeyHint = 'go';
  search.append(input);
  // The tool's own search should be the first visible input. Only expand
  // the site search when someone asks to leave this tool.
  const toggle = node('button','All tools');
  toggle.type = 'button';
  toggle.setAttribute('aria-controls','catalogue');
  // On a missing page the directory itself is the primary task. Keep
  // it visible without stealing keyboard focus or opening the keyboard.
  const missing = document.body.hasAttribute('data-coolcode-missing');
  toggle.setAttribute('aria-expanded', String(missing));
  const drawer = node('div');
  drawer.id = 'catalogue';
  drawer.hidden = !missing;
  bar.append(trail,toggle,drawer);
  // Only a catalogue identifier leaves the page, even on a personal result.
  if (count && Object.hasOwn(picks, section)) {
    const directory = '/connections/#tool=' + section;
    const more = link('Related tools →', directory);
    more.className = 'related';
    drawer.append(more);
    const footer = document.querySelector('cc-links')?.shadowRoot?.querySelector('nav');
    if (footer && !document.querySelector('[data-no-coolcode-discovery]')) {
      const next = node('section');
      next.className = 'next-tools';
      next.setAttribute('aria-label', 'Related tools');
      const title = node('div');
      title.append(node('strong', 'Explore related tools'), link('See all connections →', directory));
      const cards = node('div');
      for (const i of picks[section].slice(0, count)) {
        const other = ids[i];
        const card = link('', '/' + other + '/');
        card.append(node('strong', names[other]), node('span', hints[i]));
        cards.append(card);
      }
      next.append(title, cards);
      footer.before(next);
    }
  }
  function homeOnly(example) {
    // Keep saved selections and in-page links undisturbed. Never rewrite tool history.
    const sync = () => { example.hidden = !!(location.search || location.hash); };
    sync();
    window.navigation?.addEventListener('currententrychange',sync);
    window.addEventListener('hashchange',sync);
    window.addEventListener('popstate',sync);
  }
  const examples = /*CANADA*/null;
  if (Object.hasOwn(examples,section) && path === home) {
    const [label,href] = examples[section];
    const example = node('div');
    example.className = 'canada';
    example.append(node('strong','Explore Canada'), ' · ', link(label,href));
    drawer.append(example);
    homeOnly(example);
  }
  if (!document.querySelector('[data-no-coolcode-discovery]')) {
    // An activity owns exactly one public path. All its modes share the same links.
    const [activities,trails] = /*EXPERIENCES*/[[],[]];
    const index = activities.findIndex(([href]) => href === path);
    const here = activities[index];
    const owner = ids.indexOf(section);
    const nearby = here ? here.slice(3).map(i => activities[i])
      : path === home ? activities.filter(row => row[2] === owner) : [];
    if (nearby.length) {
      const group = node('div');
      group.className = 'activities';
      group.setAttribute('role','group');
      group.setAttribute('aria-label',here ? 'Related activities' : 'Activities in ' + name);
      // Position describes the current page, independent of visit history.
      const route = here && trails.find(([, ,stops]) => stops.includes(index));
      let onward = false;
      if (route) {
        const [slug,title,stops] = route;
        const step = stops.indexOf(index) + 1;
        onward = step < stops.length;
        const label = (onward ? 'Trail ' : 'Trail end · ') + step + '/' + stops.length;
        const guide = link(label,'/explore/#trail-' + slug);
        guide.className = 'trail';
        guide.title = title + ' · Stop ' + step + ' of ' + stops.length;
        guide.setAttribute('aria-label',label + ' · ' + title);
        group.append(guide);
      } else group.append(node('strong',here ? 'Try next' : 'Try here'));
      // Keep the same footprint as a two-activity tool. Offer the complete
      // collection using only the catalogue ID, without carrying over state.
      for (const [i,[href,title]] of nearby.slice(0,2).entries()) {
        group.append(link(onward && i === 0 ? 'Next → ' + title : title,href));
      }
      if (!here && nearby.length > 2) {
        const label = 'All ' + nearby.length + ' activities';
        const more = link(label + ' →','/explore/#from-' + ids[owner]);
        more.setAttribute('aria-label',label + ' in ' + name);
        group.append(more);
      } else group.append(link('Explore all →','/explore/'));
      drawer.append(group);
      if (!here) homeOnly(group);
    }
  }
  // Keep cross-links above the suggestion popup so all can be reached.
  drawer.append(search);
  function expand(show) {
    drawer.hidden = !show;
    toggle.setAttribute('aria-expanded', String(show));
    if (show) input.focus({preventScroll:true});
    else toggle.focus({preventScroll:true});
  }
  toggle.addEventListener('click', () => expand(drawer.hidden));
  bar.addEventListener('keydown', event => {
    // The searchbox gets the first Escape to dismiss the suggestions.
    if (event.key === 'Escape' && !event.defaultPrevented && !drawer.hidden) {
      event.preventDefault();
      expand(false);
    }
  });
  root.append(css,bar);
  const strip = document.querySelector('cc-discovery');
  const slot = document.querySelector('[data-coolcode-header]');
  const body = document.body;
  const main = document.querySelector('main');
  // A discovery slot can be much further down the document. Keep the
  // breadcrumb and directory control at the entry point on tool pages.
  if (slot?.id === 'quiz-facts' && main) main.before(host);
  else if (strip && !ids.includes(section)) strip.before(host);
  else if (slot && !ids.includes(section)) slot.prepend(host);
  else if (main && getComputedStyle(body).display.includes('grid')) main.prepend(host);
  else {
    const first = [...body.children].find(el => !el.matches('script,style,link,noscript,template,[hidden],a[href^="#"],.skip,.skip-link'));
    if (first) first.before(host);
    else body.prepend(host);
  }

  attach(search, input, root);

  function attach(search, input, root) {
    input.setAttribute('aria-controls','matches');
    input.setAttribute('aria-describedby',form ? 'search-hint finder-status' : 'finder-status');
    const box = node('div');
    box.id = 'matches';
    box.hidden = true;
    const floating = typeof box.showPopover === 'function';
    if (floating) box.popover = 'manual';
    const status = node('p','Try a name, topic or question.');
    status.id = 'finder-status';
    status.setAttribute('role','status');
    const results = node('ul');
    const all = link('Browse all tools →','/#directory');
    box.append(status,results,all);
    const preview = node('span');
    preview.className = 'finder-preview';
    preview.hidden = true;
    preview.setAttribute('aria-hidden','true');
    if (form) {
      all.href = '#directory';
      all.addEventListener('click', event => {
        if (event.ctrlKey || event.metaKey || event.altKey || event.shiftKey) return;
        event.preventDefault();
        form.requestSubmit();
      });
      form.addEventListener('submit', close);
      form.querySelector('.find-row').prepend(preview);
      form.append(box);
    } else search.append(preview,box);

    // A top-layer panel clears sticky headers, maps and clipped tool containers.
    function place() {
      if (!floating || box.hidden) return;
      const r = (form || input).getBoundingClientRect();
      const width = Math.min(Math.max(r.width,440),document.documentElement.clientWidth-20);
      const height = window.visualViewport?.height || innerHeight;
      const offset = window.visualViewport?.offsetTop || 0;
      const above = r.top-offset > height/2 && offset+height-r.bottom < 240;
      box.style.width = width+'px';
      box.style.left = Math.max(10,Math.min(r.right-width,document.documentElement.clientWidth-width-10))+'px';
      box.style.top = above ? 'auto' : (r.bottom+4)+'px';
      box.style.bottom = above ? (innerHeight-r.top+4)+'px' : 'auto';
      box.style.maxHeight = Math.max(96,(above ? r.top-offset : offset+height-r.bottom)-14)+'px';
    }
    function close() {
      if (box.hidden) return;
      if (floating && box.matches(':popover-open')) box.hidePopover();
      box.hidden = true;
      if (form) preview.hidden = true;
      window.removeEventListener('scroll',place,true);
      window.removeEventListener('resize',place);
      window.visualViewport?.removeEventListener('resize',place);
      window.visualViewport?.removeEventListener('scroll',place);
    }
    let find, loading = false, failed = false;
    function render() {
      const q = input.value.trim();
      const rows = !q ? suggestions : find ? find(q, 7, Boolean(form)) : [];
      results.replaceChildren();
      for (const {href,title,group,kind,owner} of rows) {
        const url = new URL(href, location.origin);
        if (url.origin !== location.origin || !/^https?:$/.test(url.protocol)) continue;
        const li = node('li'), a = link(title,url.href);
        const tool = owner || url.pathname.split('/')[1];
        if (ids.includes(tool)) a.dataset.finderTool = tool;
        a.dataset.finderKind = kind || (a.dataset.finderTool ? 'record' : 'site');
        const hint = kind === 'tool' && hints[ids.indexOf(tool)];
        if (hint || group) {
          const detail = node('span',hint || group);
          if (hint) {
            detail.className = 'hint';
            detail.title = hint;
          }
          a.append(detail);
        }
        li.append(a);
        results.append(li);
      }
      if (form) all.textContent = q ? 'See directory results →' : 'Browse all tools →';
      const first = results.querySelector('a');
      preview.hidden = !(q && first) || (form && box.hidden);
      delete preview.dataset.finderTool;
      delete preview.dataset.finderKind;
      if (!preview.hidden) Object.assign(preview.dataset,first.dataset);
      status.textContent = !q ? 'Suggested tools · Type to search or use the arrow keys'
        : failed ? 'Search could not load. Browse the catalogue or focus the box to retry.'
        : !find ? 'Loading the catalogue…'
        : !results.children.length ? 'No match. Try fewer words or a different spelling.'
        : results.children.length + (results.children.length === 1 ? ' match' : ' matches') + ' · Enter opens the first';
      box.scrollTop = 0;
      place();
    }
    function open() {
      if (box.hidden) {
        box.hidden = false;
        if (floating) box.showPopover();
        window.addEventListener('scroll',place,true);
        window.addEventListener('resize',place);
        window.visualViewport?.addEventListener('resize',place);
        window.visualViewport?.addEventListener('scroll',place);
      }
      // One fixed public asset, even on pages whose policy disallows fetch.
      // Neither the current URL nor any search terms go into the request.
      if (!find && !loading) {
        loading = true;
        failed = false;
        if (!form && !root.querySelector('link[data-artwork]')) {
          const art = node('link');
          art.rel = 'stylesheet';
          art.dataset.artwork = '';
          art.href = '/assets/catalogue-marks.css';
          art.referrerPolicy = 'no-referrer';
          root.append(art);
        }
        const script = node('script');
        script.referrerPolicy = 'no-referrer';
        script.src = '/assets/tool-finder-index.js';
        script.receive = fn => { find = fn; };
        script.onload = script.onerror = () => {
          loading = false;
          failed = !find;
          script.remove();
          // Preserve keyboard focus on an existing suggestion while the index loads.
          if (input.value.trim()) render();
        };
        document.head.append(script);
      }
      render();
    }
    input.addEventListener('focus',open);
    input.addEventListener('click',open);
    input.addEventListener('input',open);
    search.addEventListener('keydown',event => {
      if (event.isComposing || event.altKey || event.metaKey || event.ctrlKey) return;
      if (event.key === 'Escape' && !box.hidden) {
        event.preventDefault();
        input.focus({preventScroll:true});
        close();
      } else if (event.target === input && event.key === 'Enter') {
        if (form && (box.hidden || !input.value.trim() || !results.querySelector('a'))) return;
        event.preventDefault();
        if (box.hidden) open();
        results.querySelector('a')?.click();
      } else if (['ArrowDown','ArrowUp'].includes(event.key)) {
        event.preventDefault();
        if (box.hidden) open();
        const links = [input,...box.querySelectorAll('a')];
        const step = event.key === 'ArrowDown' ? 1 : -1;
        links[(links.indexOf(event.target)+step+links.length)%links.length].focus({preventScroll:true});
        root.activeElement?.scrollIntoView({block:'nearest'});
      }
    });
    document.addEventListener('focusin',e => {
      if (!e.composedPath().includes(search)) close();
    });
    document.addEventListener('pointerdown',e => {
      if (!e.composedPath().includes(search)) close();
    },true);
    window.addEventListener('pagehide',close);
  }
})();
