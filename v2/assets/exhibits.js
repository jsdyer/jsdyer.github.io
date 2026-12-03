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
    document.head.append(style);
    const response = await fetch(new URL(files.panel, assets));
    if (!response.ok) throw new Error('Visual unavailable');
    const fragment = document.createElement('template');
    fragment.innerHTML = await response.json();
    const panel = fragment.content.firstElementChild;
    if (panel?.id !== placeholder.id) throw new Error('Unexpected visual');
    for (const node of panel.querySelectorAll('[src^="./assets/"]')) {
      node.src = new URL(node.getAttribute('src'), home);
    }
    panel.hidden = placeholder.hidden;
    placeholder.replaceWith(panel);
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
      panel.replaceChildren(message);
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

  function display(tab) {
    if (tab !== active) desk.dispatchEvent(new Event('exhibitchange'));
    active = tab;
    for (const item of tabs) {
      const selected = item === tab;
      item.setAttribute('aria-selected', String(selected));
      item.tabIndex = selected ? 0 : -1;
      document.getElementById(item.getAttribute('aria-controls')).hidden = !selected;
    }
    chooser.value = tab.dataset.deskTab;
    document.getElementById('discuss-view').href = new URL('community/?view=' + tab.dataset.deskTab, home);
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
