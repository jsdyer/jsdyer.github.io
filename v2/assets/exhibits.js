(() => {
  const desk = document.getElementById('data-desk');
  const tablist = desk.querySelector('[role="tablist"]');
  const tabs = [...desk.querySelectorAll('[data-desk-tab]')];
  const chooser = document.getElementById('visual-choice');
  const home = new URL('../', document.currentScript.src);
  const homeTitle = 'CoolCode.ca · Interactive homepage preview';
  let active = tabs.find(tab => tab.getAttribute('aria-selected') === 'true');

  // Keep relative URLs portable at build time. Resolve them before history changes
  // the document URL so lazy images and links still work after switching visuals.
  for (const link of tabs) link.href = link.href;
  for (const image of document.querySelectorAll('img[src]')) image.src = image.src;
  for (const link of document.querySelectorAll('link[href]')) link.href = link.href;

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
    document.getElementById('experiment-lead').textContent = tab.dataset.lead;
    document.getElementById('experiment-accent').textContent = tab.dataset.accent;
    document.getElementById('experiment-intro').textContent = tab.dataset.intro;
    document.title = currentPath() === home.pathname ? homeTitle : tab.textContent + ' · CoolCode.ca';
    revealActiveTab();
  }

  function navigate(tab) {
    const target = new URL(tab.href);
    if (target.pathname !== currentPath()) {
      target.search = location.search;
      target.searchParams.delete('view');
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

  chooser.addEventListener('change', () => navigate(tabs[chooser.selectedIndex]));
  function advance(step) {
    navigate(tabs[(chooser.selectedIndex + step + tabs.length) % tabs.length]);
  }
  document.getElementById('previous-visual').addEventListener('click', () => advance(-1));
  document.getElementById('next-visual').addEventListener('click', () => advance(1));
  window.addEventListener('popstate', fromAddress);
  desk.dataset.routeReady = '';
  display(active);
  new ResizeObserver(revealActiveTab).observe(tablist);
})();
