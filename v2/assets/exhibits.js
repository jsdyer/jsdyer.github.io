(() => {
  const desk = document.getElementById('data-desk');
  const tablist = desk.querySelector('[role="tablist"]');
  const tabs = [...desk.querySelectorAll('[data-desk-tab]')];
  const chooser = document.getElementById('visual-choice');
  const home = new URL('../', document.currentScript.src);
  const assets = new URL('assets/', home);
  const manifest = JSON.parse(document.getElementById('visual-assets').textContent);
  const requested = new Set();
  const homeTitle = 'CoolCode.ca · Interactive homepage preview';
  let active = tabs.find(tab => tab.getAttribute('aria-selected') === 'true');

  // Keep relative URLs portable at build time. Resolve them before history changes
  // the document URL so lazy images and links still work after switching visuals.
  for (const link of tabs) link.href = link.href;
  for (const image of document.querySelectorAll('img[src]')) image.src = image.src;
  for (const link of document.querySelectorAll('link[href]')) link.href = link.href;
  for (const script of document.querySelectorAll('script[src]')) script.src = script.src;

  async function mountVisual(tab) {
    const slug = tab.dataset.deskTab;
    const files = manifest[slug];
    const placeholder = document.getElementById(tab.getAttribute('aria-controls'));
    const style = document.createElement('link');
    style.rel = 'stylesheet';
    style.href = new URL(files.css, assets);
    const styled = new Promise((resolve, reject) => {
      style.onload = resolve;
      style.onerror = reject;
      document.head.append(style);
    });
    const [response] = await Promise.all([fetch(new URL(files.panel, assets)), styled]);
    if (!response.ok) throw new Error('Visual unavailable');
    const fragment = document.createElement('template');
    fragment.innerHTML = await response.json();
    const panel = fragment.content.firstElementChild;
    if (panel?.id !== placeholder.id) throw new Error('Unexpected visual');
    for (const node of panel.querySelectorAll('[src^="./assets/"]')) {
      node.src = new URL(node.getAttribute('src'), home);
    }
    panel.hidden = placeholder.hidden;
    panel.tabIndex = 0;
    placeholder.replaceWith(panel);
    updateControls();
    const script = document.createElement('script');
    script.src = new URL(files.js, assets);
    await new Promise((resolve, reject) => {
      script.onload = resolve;
      script.onerror = reject;
      document.head.append(script);
    });
  }

  function openVisual(tab) {
    const slug = tab.dataset.deskTab;
    if (!manifest[slug] || requested.has(slug) || document.querySelector(`script[data-visual-code="${slug}"]`)) return;
    requested.add(slug);
    mountVisual(tab).catch(() => {
      // The static route contains its full exhibit even when an on-demand file fails.
      const panel = document.getElementById(tab.getAttribute('aria-controls'));
      const link = document.createElement('a');
      link.href = tab.href;
      link.textContent = 'Open ' + tab.textContent + ' directly';
      const message = document.createElement('p');
      message.className = 'visual-noscript';
      message.append('The interactive controls could not load. ', link);
      delete panel.dataset.pendingPanel;
      panel.replaceChildren(message);
      updateControls();
    });
  }

  function currentPath() {
    return location.pathname.replace(/\/index\.html$/, '/');
  }

  function revealActiveTab() {
    const strip = tablist.getBoundingClientRect();
    const tab = active.getBoundingClientRect();
    // Scroll only the strip. Opening a deep link or rotating a phone should
    // leave the reader's vertical position on the page alone.
    if (tab.left < strip.left) tablist.scrollLeft += tab.left - strip.left;
    else if (tab.right > strip.right) tablist.scrollLeft += tab.right - strip.right;
  }

  // Keep the window independent of the current panel, including the tiny
  // loading placeholder. Readers can still follow the sources immediately
  // or switch to the full document flow for long entries.
  function activePanel() {
    return document.getElementById(active.getAttribute('aria-controls'));
  }
  const controls = document.createElement('div');
  controls.className = 'dd-window-controls';
  controls.dataset.noPrint = '';
  const sources = document.createElement('button');
  sources.type = 'button';
  sources.textContent = 'Jump to sources ↓';
  sources.addEventListener('click', () => {
    const proof = activePanel().querySelector('.dd-proof');
    if (!proof) return;
    proof.tabIndex = -1;
    proof.focus({preventScroll:true});
    proof.scrollIntoView({block:'nearest'});
  });
  const size = document.createElement('button');
  size.type = 'button';
  size.textContent = 'Show full height';
  size.setAttribute('aria-pressed', 'false');
  size.addEventListener('click', () => {
    const full = desk.toggleAttribute('data-full-height');
    size.setAttribute('aria-pressed', String(full));
    size.textContent = full ? 'Restore window size' : 'Show full height';
    if (!full) size.scrollIntoView({block:'nearest'});
  });
  controls.append(sources, size);
  desk.append(controls);
  function updateControls() {
    const panel = activePanel();
    sources.disabled = !panel.querySelector('.dd-proof');
    size.setAttribute('aria-controls', panel.id);
  }

  // On phones the changing question sits above the window. Measure the
  // actual wrapping in this font and width, without downloading other panels.
  const copy = document.querySelector('.hero-copy');
  const stacked = matchMedia('(max-width:720px)');
  function reserveHeading() {
    if (!matchMedia('screen').matches) return;
    copy.style.removeProperty('--question-height');
    if (!stacked.matches) return;
    const samples = document.createElement('div');
    samples.className = 'dd-measure';
    samples.inert = true;
    samples.style.width = copy.getBoundingClientRect().width + 'px';
    for (const {dataset} of tabs) {
      const sample = copy.cloneNode(true);
      for (const node of sample.querySelectorAll('[id]')) node.removeAttribute('id');
      sample.querySelector('span').textContent = dataset.lead;
      sample.querySelector('em').textContent = dataset.accent;
      sample.querySelector('.intro').textContent = dataset.intro;
      samples.append(sample);
    }
    copy.after(samples);
    const height = Math.max(...Array.from(samples.children, item => item.getBoundingClientRect().height));
    samples.remove();
    copy.style.setProperty('--question-height', Math.ceil(height) + 'px');
  }
  let measuredWidth;
  new ResizeObserver(([entry]) => {
    if (entry.contentRect.width === measuredWidth) return;
    measuredWidth = entry.contentRect.width;
    reserveHeading();
  }).observe(copy);
  stacked.addEventListener('change', reserveHeading);
  document.fonts.ready.then(reserveHeading);
  new MutationObserver(reserveHeading).observe(document.documentElement, {attributeFilter:['data-mode']});

  function display(tab) {
    // Even in full-height mode hold the last reading's space while loading.
    if (tab !== active) {
      desk.style.setProperty('--previous-height', activePanel().offsetHeight + 'px');
      desk.dispatchEvent(new Event('exhibitchange'));
    }
    active = tab;
    for (const item of tabs) {
      const selected = item === tab;
      item.setAttribute('aria-selected', String(selected));
      item.tabIndex = selected ? 0 : -1;
      document.getElementById(item.getAttribute('aria-controls')).hidden = !selected;
    }
    activePanel().tabIndex = 0;
    activePanel().scrollTop = 0;
    updateControls();
    chooser.value = tab.dataset.deskTab;
    const discussion = document.getElementById('discuss-view');
    if (discussion) discussion.href = new URL('community/?view=' + tab.dataset.deskTab, home);
    openVisual(tab);
    document.getElementById('experiment-lead').textContent = tab.dataset.lead;
    document.getElementById('experiment-accent').textContent = tab.dataset.accent;
    document.getElementById('experiment-intro').textContent = tab.dataset.intro;
    document.title = currentPath() === home.pathname ? homeTitle : tab.textContent + ' · CoolCode.ca';
    revealActiveTab();
  }

  function navigate(tab) {
    const target = new URL(tab.href);
    if (target.pathname !== currentPath()) {
      const lake = target.searchParams.get('lake');
      target.search = location.search;
      target.searchParams.delete('view');
      target.searchParams.delete('lake');
      if (lake && tab.dataset.deskTab === 'lakes') target.searchParams.set('lake', lake);
      history.pushState(null, '', target);
    }
    display(tab);
  }

  function fromAddress() {
    const tab = tabs.find(item => new URL(item.href).pathname === currentPath());
    display(tab || tabs[0]);
  }

  for (const [index, tab] of tabs.entries()) {
    tab.addEventListener('click', event => {
      if (event.button !== 0 || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
      event.preventDefault();
      navigate(tab);
    });
    tab.addEventListener('keydown', event => {
      const step = {' ': 0, ArrowLeft: -1, ArrowRight: 1, Home: -index, End: tabs.length - 1 - index}[event.key];
      if (step === undefined) return;
      event.preventDefault();
      const next = tabs[(index + step + tabs.length) % tabs.length];
      navigate(next);
      next.focus({preventScroll:true});
    });
  }

  chooser.addEventListener('change', () => navigate(tabs.find(tab => tab.dataset.deskTab === chooser.value)));
  function advance(step) {
    navigate(tabs[(tabs.indexOf(active) + step + tabs.length) % tabs.length]);
  }
  document.getElementById('previous-visual').addEventListener('click', () => advance(-1));
  document.getElementById('next-visual').addEventListener('click', () => advance(1));
  window.addEventListener('popstate', fromAddress);
  desk.dataset.routeReady = '';
  display(active);
  new ResizeObserver(revealActiveTab).observe(tablist);
})();
