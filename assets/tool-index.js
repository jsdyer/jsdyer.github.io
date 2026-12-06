(() => {
  const form = document.getElementById('tool-search-form');
  const input = document.getElementById('tool-search');
  const clear = document.getElementById('clear-tools');
  const status = document.getElementById('tool-count');
  const empty = document.getElementById('tool-empty');
  const filters = [...document.querySelectorAll('[data-access-filter]')];
  const collections = [...document.querySelectorAll('[data-tool-collection]')];
  const heroForm = document.getElementById('hero-search-form');
  const heroInput = document.getElementById('hero-search');
  let access = 'all';

  const normalize = text => text.normalize('NFD').replace(/\p{Diacritic}/gu, '').toLocaleLowerCase('en-CA');
  const groups = [...document.querySelectorAll('[data-tool-group]')].map(section => {
    const heading = section.querySelector('h3').textContent;
    const entries = [...section.querySelectorAll('[data-tool]')].map(element => ({
      element,
      searchable: normalize([heading, element.textContent, element.dataset.keywords].join(' ')),
    }));
    return {
      section, entries,
      jump: document.querySelector(`[data-group-link="${section.id}"]`)?.closest('li'),
    };
  });

  // Use catalogue links and the same reviewed examples as the site finder. No requests or query logging.
  const words = text => normalize(text).replace(/[^\p{L}\p{N}]+/gu, ' ').trim();
  const compact = text => text.replaceAll(' ', '');
  const pages = [...document.querySelectorAll(
    '[data-access="browser"] .tool-entry > a:first-child, .use-case-links a, .start-examples a, .play-break a, footer a[href="/about/"]'
  )].map(link => {
    const title = link.querySelector('span')?.textContent || link.textContent;
    const path = words(link.pathname.replace(/\.html$/, ''));
    const name = words(title);
    return {link, title, name, path, text:name+' '+path, compactName:compact(name), compactPath:compact(path),
      owner:link.closest('[data-tool]')?.dataset.toolId};
  });
  const heroPages = document.getElementById('hero-pages');
  const toolPages = document.getElementById('tool-pages');

  const browserTools = new Set([...document.querySelectorAll('[data-access="browser"][data-tool]')]
    .map(el => el.dataset.toolId));
  // Include query and fragment links that do not have separate catalogue cards.
  // Keep the parent slug searchable without scoring it as an exact page title.
  const highlights = /*HIGHLIGHTS*/[];
  for (const {href,title,aliases=[]} of highlights) {
    const link = document.createElement('a');
    link.href = href;
    const owner = link.pathname.split('/')[1];
    if (link.origin !== location.origin || !browserTools.has(owner)) continue;
    const name = words(title);
    const path = words(link.pathname.split('/').slice(2).join('/'));
    const names = aliases.map(words);
    pages.push({link,title,name,path,owner,aliases:names,
      text:[name,path,words(owner),...names].join(' '),
      compactName:compact(name),compactPath:compact(path)});
  }
  const hints = /*HINTS*/{};
  const defaults = /*SUGGESTIONS*/[];
  const featured = defaults.map(id => pages.find(p => p.link.pathname === '/' + id + '/')).filter(Boolean);
  const installs = [...document.querySelectorAll('[data-access="install"] .tool-entry > a:first-child')].map(link => ({
    link, title:link.querySelector('span')?.textContent || link.textContent, install:true,
    entry:link.closest('[data-tool]')
  }));
  function mark(item, link, install) {
    const id = link.pathname.split('/')[1];
    const tool = link.origin === location.origin && browserTools.has(id);
    if (tool) item.dataset.finderTool = id;
    const sections = {topics:'topic', connections:'connection', 'field-notes':'field-note', facts:'facts', ask:'ask', results:'ask', datasets:'record'};
    item.dataset.finderKind = install ? 'install' :
      link.hash === '#play' || link.pathname.startsWith('/topics/interactive-canada/') || link.pathname.startsWith('/facts/try/') ? 'interactive' :
      tool ? (link.pathname === '/' + id + '/' && !link.search && !link.hash ? 'tool' : 'record') :
      sections[id] || 'site';
  }

  function matchingPages(query) {
    const phrase = words(query);
    if (!phrase.length) return [];
    const terms = phrase.split(' ');
    const joined = compact(phrase);
    const matches = [];
    for (const page of pages) {
      const {name, path, text} = page;
      // In the larger example list, a short word such as IT should not match Pit.
      const matchesWords = page.aliases
        ? terms.every(term => (' ' + text).includes(' ' + term))
        : terms.every(term => text.includes(term));
      if (!matchesWords &&
          !page.compactName.includes(joined) && !page.compactPath.includes(joined)) continue;
      const score = name === phrase || path === phrase ? 6 :
        page.aliases?.includes(phrase) ? 5.5 :
        name.startsWith(phrase + ' ') ? 5 :
        (' ' + name + ' ').includes(' ' + phrase + ' ') ? 4 :
        name.includes(phrase) ? 3 : terms.every(term => name.includes(term)) ? 2 : 1;
      matches.push({...page, score});
    }
    return matches.sort((a,b) => b.score-a.score || a.title.length-b.title.length);
  }

  function showPages(box, matches, suggested = false) {
    const seen = new Set();
    box.replaceChildren();
    box.hidden = !matches.length;
    if (box.hidden) return;
    const heading = document.createElement('strong');
    heading.textContent = suggested ? 'Suggested tools' : 'Go straight to a page';
    box.append(heading);
    for (const {link,title,install} of matches) {
      if (seen.has(link.href)) continue;
      const item = document.createElement('a');
      item.href = link.href;
      mark(item, link, install);
      const arrow = link.origin === location.origin ? ' →' : ' ↗';
      item.textContent = title.endsWith('↗') ? title : title + arrow;
      const hint = item.dataset.finderKind === 'tool' && hints[item.dataset.finderTool];
      if (hint) {
        const detail = document.createElement('small');
        detail.textContent = detail.title = hint;
        item.append(detail);
      }
      box.append(item);
      seen.add(link.href);
      if (seen.size === (suggested ? 5 : 4)) break;
    }
  }

  function filterTools() {
    const matches = access === 'install' ? [] : matchingPages(input.value);

    const owners = new Set(matches.map(page => page.owner).filter(Boolean));
    const terms = normalize(input.value).trim().split(/\s+/).filter(Boolean);
    const matchedTools = new Set();
    for (const { section, entries, jump } of groups) {
      let visible = 0;
      for (const { element, searchable } of entries) {
        const match = (access === 'all' || element.dataset.access === access) &&
          (owners.has(element.dataset.toolId) || terms.every(term => searchable.includes(term)));
        element.hidden = !match;
        if (match) {
          visible++;
          matchedTools.add(element.dataset.toolId);
        }
      }
      section.hidden = visible === 0;
      if (jump) jump.hidden = visible === 0;
    }
    const total = matchedTools.size;
    const suggested = !input.value.trim();
    const links = access === 'install' ? installs.filter(p => !p.entry.hidden) : suggested ? featured : matches;
    showPages(toolPages, suggested && document.activeElement !== input ? [] : links, suggested);
    for (const collection of collections) {
      collection.hidden = ![...collection.querySelectorAll('[data-tool]')].some(element => !element.hidden);
    }
    empty.hidden = total > 0 || matches.length > 0;
    clear.disabled = !input.value;
    status.textContent = !total && matches.length ? 'See the matching pages above.' : `${total} ${total === 1 ? 'tool' : 'tools'} ${terms.length || access !== 'all' ? 'found' : 'available'}`;
  }

  function selectAccess(value) {
    access = value;
    for (const filter of filters) filter.setAttribute('aria-pressed', String(filter.dataset.accessFilter === access));
    filterTools();
  }
  for (const button of filters) {
    button.addEventListener('click', () => selectAccess(button.dataset.accessFilter));
  }

  function heroMatches() {
    const suggested = !heroInput.value.trim();
    showPages(heroPages, suggested ? featured : matchingPages(heroInput.value), suggested);
  }
  // Keep Enter on the input as the existing catalogue submit action. Focusing
  // a real link with the arrows gives it normal Enter and open-in-tab behaviour.
  for (const [field, box, update] of [[heroInput, heroPages, heroMatches], [input, toolPages, filterTools]]) {
    field.setAttribute('aria-controls',box.id);
    box.setAttribute('aria-live','polite');
    field.addEventListener('focus',update);
    field.addEventListener('click',update);
    function keys(event) {
      if (event.isComposing || event.altKey || event.metaKey || event.ctrlKey) return;
      if (event.key === 'Escape' && !box.hidden) {
        event.preventDefault();
        field.focus({preventScroll:true});
        showPages(box, []);
      } else if (event.key === 'ArrowDown' || event.key === 'ArrowUp') {
        if (box.hidden) update();
        const links = [field,...box.querySelectorAll('a')];
        if (links.length < 2) return;
        event.preventDefault();
        const step = event.key === 'ArrowDown' ? 1 : -1;
        links[(links.indexOf(event.target) + step + links.length) % links.length].focus();
      }
    }
    field.addEventListener('keydown',keys);
    box.addEventListener('keydown',keys);
    document.addEventListener('keyup',event => {
      if (event.key !== 'Tab') return;
      if (!field.value.trim() && event.target !== field && !box.contains(event.target)) showPages(box, []);
    });
    document.addEventListener('click',event => {
      if (document.activeElement === field) return;
      if (!field.value.trim() && event.target !== field && !box.contains(event.target)) showPages(box, []);
    });
  }
  heroInput.addEventListener('input',heroMatches);
  heroForm.addEventListener('submit', event => {
    event.preventDefault();
    showPages(heroPages, []);
    input.value = heroInput.value;
    selectAccess('all');
    input.focus({preventScroll: true});
    document.getElementById('workbench').scrollIntoView({block: 'start'});
  });
  heroForm.hidden = false;
  input.addEventListener('input', () => {
    showPages(heroPages, []);
    heroInput.value = input.value;
    filterTools();
  });
  form.addEventListener('submit', event => {
    event.preventDefault();
    filterTools();
  });
  clear.addEventListener('click', () => {
    input.value = '';
    heroInput.value = '';
    showPages(heroPages, []);
    input.focus();
    filterTools();
  });
  window.addEventListener('pageshow', filterTools);
  form.hidden = false;
  filterTools();
})();
