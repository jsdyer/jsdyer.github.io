// Keep the live exhibit in the document so its current SVG, images, labels
// and links survive printing. Temporary labels are removed even on cancel.
(() => {
  const root = document.documentElement;
  const desk = document.getElementById('data-desk');
  const directory = document.getElementById('directory');
  const mast = document.querySelector('.mast');
  let requested = '';
  if (!desk && mast && !document.querySelector('[data-print]')) {
    const button = document.createElement('button');
    button.type = 'button';
    button.dataset.print = '';
    button.textContent = 'Print page';
    mast.append(button);
  }
  document.addEventListener('click', event => {
    const trigger = event.target.closest?.('[data-print]');
    if (!trigger) return;
    event.preventDefault();
    requested = trigger.dataset.print || (desk ? 'visual' : 'page');
    window.print();
  });

  function cleanup() {
    delete root.dataset.printScope;
    document.querySelectorAll('[data-paper-label]').forEach(node => node.remove());
    document.querySelectorAll('[data-paper-url]').forEach(node => delete node.dataset.paperUrl);
  }
  function label(text) {
    const node = document.createElement('span');
    node.dataset.paperLabel = '';
    node.textContent = text;
    node.hidden = true;
    return node;
  }
  window.addEventListener('beforeprint', () => {
    cleanup();
    const filtered = directory && (!directory.querySelector('#directory-reset')?.hidden ||
      directory.querySelector('.dir-compact, #directory-results > :nth-child(5)') ||
      location.hash.startsWith('#directory'));
    root.dataset.printScope = requested || (desk ? (filtered ? 'both' : 'visual') : 'page');
    const panel = desk?.querySelector('[role="tabpanel"]:not([hidden])');
    const view = panel?.id.replace(/^dd-/, '');
    const path = view && root.dataset.printScope !== 'directory' ? '/' + view + '/' : location.pathname;
    const stamp = label('coolcode.ca' + path + '   ·   Printed ' +
      new Date().toLocaleDateString('en-CA', {dateStyle:'long'}));
    stamp.className = 'paper-stamp';
    (document.querySelector('main') || document.body).prepend(stamp);

    for (const select of panel?.querySelectorAll('select') || []) {
      const selected = label(select.selectedOptions[0]?.textContent || '');
      selected.className = 'paper-choice';
      select.after(selected);
    }
    const bars = panel?.querySelector('#rg-bars');
    if (bars) {
      const years = label(Array.from(bars.children, bar => bar.getAttribute('aria-label')).join('  ·  '));
      years.className = 'paper-years';
      bars.parentElement.after(years);
    }
    // Only annotate public links. Never copy search fields, reply drafts,
    // composer text or URL parameters from the current address into a heading.
    for (const a of document.querySelectorAll('main a[href]')) {
      if (a.closest('[hidden],form,dialog,nav') || !/^https?:$/.test(a.protocol) ||
          a.getAttribute('href').startsWith('#')) continue;
      const destination = a.origin === location.origin
        ? 'coolcode.ca' + a.pathname + a.search + a.hash
        : a.href.replace(/^https?:\/\//, '');
      if (!a.textContent.includes(destination)) a.dataset.paperUrl = destination;
    }
  });
  window.addEventListener('afterprint', () => {
    requested = '';
    cleanup();
  });
})();
