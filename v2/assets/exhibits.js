(() => {
  const desk = document.getElementById('data-desk');
  const tablist = desk.querySelector('[role="tablist"]');
  const tabs = [...desk.querySelectorAll('[data-desk-tab]')];
  const chooser = document.getElementById('visual-choice');
  const visualRoot = new URL('../', document.currentScript.src);
  const assets = new URL('assets/', visualRoot);
  const manifest = JSON.parse(document.getElementById('visual-assets').textContent);
  const requested = new Map();
  const homeTitle = desk.dataset.homeTitle;
  let active = tabs.find(tab => tab.getAttribute('aria-selected') === 'true');
  let opening = tabs[0];
  let canSetOpening = currentPath() === '/' && !location.hash && !location.search;
  const stopOpening = () => { canSetOpening = false; };
  // A slow settings response or panel download must never take over a desk
  // someone has already started using, including its keyboard controls.
  for (const event of ['pointerdown', 'keydown', 'input', 'change', 'wheel', 'focusin']) {
    desk.addEventListener(event, stopOpening, {once:true, passive:true, capture:true});
  }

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
    let panel;
    try {
      const [response] = await Promise.all([fetch(new URL(files.panel, assets)), styled]);
      if (!response.ok) throw new Error('Visual unavailable');
      const fragment = document.createElement('template');
      fragment.innerHTML = await response.json();
      panel = fragment.content.firstElementChild;
      if (panel?.id !== placeholder.id) throw new Error('Unexpected visual');
    } catch (error) {
      style.remove();
      throw error;
    }
    for (const node of panel.querySelectorAll('[src^="./assets/"]')) {
      node.src = new URL(node.getAttribute('src'), visualRoot);
    }
    panel.hidden = placeholder.hidden;
    panel.tabIndex = 0;
    placeholder.replaceWith(panel);
    updateControls();
    const script = document.createElement('script');
    script.src = new URL(files.js, assets);
    await new Promise((resolve, reject) => {
      script.onload = resolve;
      script.onerror = () => { script.remove(); style.remove(); reject(new Error('Visual unavailable')); };
      document.head.append(script);
    });
  }

  function openVisual(tab) {
    const slug = tab.dataset.deskTab;
    if (!manifest[slug] || document.querySelector(`script[data-visual-code="${slug}"]`)) return true;
    if (requested.has(slug)) return requested.get(slug);
    const ready = mountVisual(tab).then(() => true, () => {
      // The static route contains its full exhibit even when an on-demand file fails.
      const panel = document.getElementById(tab.getAttribute('aria-controls'));
      const link = document.createElement('a');
      link.href = tab.href;
      link.textContent = 'Open ' + tab.textContent + ' directly';
      const message = document.createElement('p');
      message.className = 'visual-noscript';
      const retry = document.createElement('button');
      retry.type = 'button';
      retry.dataset.retryVisual = '';
      retry.className = 'dd-play';
      retry.textContent = 'Try again';
      message.setAttribute('role','status');
      message.append('The interactive controls could not load.', document.createElement('br'), retry, link);
      retry.onclick = async () => {
        const keyboard = document.activeElement === retry;
        if (keyboard) panel.focus({preventScroll:true});
        panel.dataset.pendingPanel = '';
        message.textContent = 'Loading ' + tab.textContent + '…';
        requested.delete(slug);
        await openVisual(tab);
        if (keyboard && tab === active && document.activeElement === document.body)
          activePanel().focus({preventScroll:true});
      };
      delete panel.dataset.pendingPanel;
      panel.replaceChildren(message);
      updateControls();
      return false;
    });
    requested.set(slug, ready);
    return ready;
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

  function activePanel() {
    return document.getElementById(active.getAttribute('aria-controls'));
  }
  const controls = document.createElement('div');
  controls.className = 'dd-window-controls';
  controls.dataset.noPrint = '';
  const sources = document.createElement('button');
  sources.type = 'button';
  sources.addEventListener('click', () => {
    const target = desk.hasAttribute('data-compact') ? activePanel().querySelector('.dd-proof') : active;
    if (!target) return;
    if (target !== active) target.tabIndex = -1;
    target.focus({preventScroll:true});
    target.scrollIntoView({block:target === active ? 'start' : 'nearest', inline:'nearest'});
  });
  const size = document.createElement('button');
  size.type = 'button';
  size.addEventListener('click', () => {
    desk.toggleAttribute('data-compact');
    activePanel().scrollTop = 0;
    updateControls();
    active.focus({preventScroll:true});
    active.scrollIntoView({block:'nearest', inline:'nearest'});
  });
  controls.append(sources, size);
  desk.append(controls);
  function updateControls() {
    const panel = activePanel();
    const compact = desk.hasAttribute('data-compact');
    sources.textContent = compact ? 'Jump to sources ↓' : 'Back to visuals ↑';
    sources.disabled = compact && !panel.querySelector('.dd-proof');
    size.textContent = compact ? 'Show full height' : 'Use compact window';
    size.setAttribute('aria-controls', panel.id);
  }

  // On phones the changing question sits above the window. Measure the
  // actual wrapping in this font and width, without downloading other panels.
  const copy = document.querySelector('.hero-copy');
  const links = document.querySelector('.visual-links');
  const number = copy.querySelector('.visual-number');
  const shuffle = document.getElementById('shuffle-visual');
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
      sample.querySelector('.visual-question span').textContent = dataset.lead;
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
      desk.style.setProperty('--previous-height', activePanel().getBoundingClientRect().height + 'px');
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
    number.textContent = String(tabs.indexOf(tab) + 1).padStart(2, '0') + ' / ' + tabs.length;
    for (const link of links.querySelectorAll('a')) {
      if (link.pathname === tab.pathname) link.setAttribute('aria-current', 'page');
      else link.removeAttribute('aria-current');
    }
    const discussion = document.getElementById('discuss-view');
    if (discussion) discussion.href = new URL('community/?view=' + tab.dataset.deskTab, visualRoot);
    openVisual(tab);
    document.getElementById('experiment-lead').textContent = tab.dataset.lead;
    document.getElementById('experiment-accent').textContent = tab.dataset.accent;
    document.getElementById('experiment-intro').textContent = tab.dataset.intro;
    document.title = currentPath() === '/' ? homeTitle : tab.textContent + ' · CoolCode.ca';
    revealActiveTab();
  }

  function navigate(tab) {
    stopOpening();
    const target = new URL(tab.href);
    if (target.pathname !== currentPath()) {
      const lake = target.searchParams.get('lake');
      target.search = location.search;
      target.searchParams.delete('view');
      target.searchParams.delete('lake');
      if (tab.dataset.deskTab !== 'tides') target.searchParams.delete('tide');
      if (lake && tab.dataset.deskTab === 'lakes') target.searchParams.set('lake', lake);
      history.pushState(null, '', target);
    }
    display(tab);
  }

  function fromAddress() {
    stopOpening();
    const tab = tabs.find(item => new URL(item.href).pathname === currentPath());
    display(tab || opening);
  }

  // Prepare the configured panel offscreen. Keep the fully rendered default
  // visible if any of its replacement's files fail. Back restores the opening
  // panel without creating an extra entry or changing the landing page URL.
  function remember(tab) {
    opening = tab;
    try { history.replaceState({...history.state, ccOpening:tab.dataset.deskTab}, ''); } catch {}
  }

  // The original default now requests a varied opening. A deliberate editorial
  // pin still wins, unless a visitor has already interacted with the visual.
  const fixed = settings => settings?.opening === 'fixed-shopfronts' ? 'shopfronts' :
    settings?.opening === 'shopfronts' ? null : settings?.opening;
  let openingRequested = false;
  async function configureOpening(settings) {
    if (openingRequested || !canSetOpening || !settings) return;
    const tab = tabs.find(item => item.dataset.deskTab === fixed(settings));
    if (!tab) return;
    openingRequested = true;
    if (tab === active || !await openVisual(tab)) return;
    if (!canSetOpening || currentPath() !== '/' || location.hash) return;
    remember(tab);
    display(tab);
  }

  // Also handle shortcuts added by the homepage editor after initial load.
  shuffle.hidden = tabs.length < 2;
  shuffle.addEventListener('click', () => {
    const others = tabs.filter(tab => tab !== active);
    navigate(others[Math.floor(Math.random() * others.length)]);
  });
  links.addEventListener('click', event => {
    const link = event.target.closest('.new-exhibits a, .fresh-visuals a');
    if (!link || event.defaultPrevented || event.button !== 0 || event.ctrlKey ||
        event.metaKey || event.shiftKey || event.altKey) return;
    const tab = tabs.find(item => item.origin === link.origin && item.pathname === link.pathname);
    if (!tab) return;
    event.preventDefault();
    navigate(tab);
    tab.focus({preventScroll:true});
    desk.scrollIntoView({block:stacked.matches ? 'start' : 'nearest'});
  });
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
  const previous = document.getElementById('previous-visual');
  const next = document.getElementById('next-visual');
  previous.addEventListener('click', () => advance(-1));
  next.addEventListener('click', () => advance(1));

  // Browse titles without fetching a panel. Over the arrows, open each visual.
  // One discrete wheel notch should move a whole tab despite CSS scroll snapping.
  tablist.title = 'Roll the wheel to browse titles. Select a title to open it.';
  previous.title = next.title = 'Roll the wheel here to open the previous or next visual.';
  let lastWheel = -Infinity, lastDirection = 0, lastArea, distance = 0;
  desk.querySelector('.dd-nav').addEventListener('wheel', event => {
    if (event.defaultPrevented || !event.cancelable || event.ctrlKey || event.metaKey ||
        event.altKey || event.shiftKey || Math.abs(event.deltaX) >= Math.abs(event.deltaY)) return;
    const browse = tablist.contains(event.target);
    if (!browse && !previous.contains(event.target) && !next.contains(event.target)) return;
    const direction = Math.sign(event.deltaY);
    const limit = browse ? tablist.scrollWidth - tablist.clientWidth : tabs.length - 1;
    const position = browse ? tablist.scrollLeft : tabs.indexOf(active);
    if (direction > 0 ? position >= limit - 0.5 : position <= 0.5) return;
    event.preventDefault();
    const fresh = event.timeStamp - lastWheel > 180 || lastDirection !== direction || lastArea !== browse;
    lastWheel = event.timeStamp;
    lastDirection = direction;
    lastArea = browse;
    // Group small, high-frequency trackpad deltas while responding to the first tick.
    distance = fresh ? 0 : distance + Math.abs(event.deltaY);
    if (!fresh && event.deltaMode === 0 && distance < 40) return;
    distance = 0;
    if (browse) {
      const stride = tabs[1].getBoundingClientRect().left - tabs[0].getBoundingClientRect().left;
      tablist.scrollLeft = (Math.round(position / stride) + direction) * stride;
    } else {
      advance(direction);
    }
  }, {passive:false});
  window.addEventListener('popstate', fromAddress);
  const start = document.documentElement.dataset.opening;
  const fallback = active;
  if (canSetOpening && start) {
    const pinned = tabs.find(tab => tab.dataset.deskTab === fixed(window.coolCodeV2Settings));
    const choice = pinned || tabs.find(tab => tab.dataset.deskTab === start) || fallback;
    remember(choice);
    display(choice);
    Promise.resolve(openVisual(choice)).then(ok => {
      if (!ok && canSetOpening && active === choice) {
        remember(fallback);
        display(fallback);
      }
    });
  } else display(active);
  delete document.documentElement.dataset.opening;
  document.documentElement.classList.remove('choosing-visual');
  desk.dataset.routeReady = '';
  window.addEventListener('coolcode:v2-settings', event => configureOpening(event.detail));
  configureOpening(window.coolCodeV2Settings);
  new ResizeObserver(revealActiveTab).observe(tablist);
})();
