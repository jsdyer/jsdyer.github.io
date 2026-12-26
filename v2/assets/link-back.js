// Share only public catalogue destinations. Never copy a visitor's query or fragment.
(() => {
  const area = document.querySelector('#bookmark .link-actions');
  if (!area) return;
  const root = 'https://coolcode.ca';
  const picker = document.getElementById('link-target');
  const status = area.querySelector('[role=status]');
  const fallback = area.querySelector('textarea');
  const native = area.querySelector('[data-native]');
  const clean = value => value.replaceAll('&', '&amp;').replaceAll('"', '&quot;')
    .replaceAll('<', '&lt;').replaceAll('>', '&gt;');
  const destination = () => ({
    url: root + (picker?.value || '/'),
    title: picker?.value && picker.value !== '/'
      ? picker.selectedOptions[0].text + ' · CoolCode.ca' : 'CoolCode.ca'
  });
  const reset = () => { status.textContent = ''; fallback.hidden = true; fallback.value = ''; };
  for (const button of area.querySelectorAll('[data-copy]')) {
    button.onclick = async () => {
      reset();
      const {url, title} = destination();
      const img = root + '/link/buttons/aurora';
      const badge = '<picture><source media="(prefers-reduced-motion: no-preference)" srcset="' + img + '.gif">' +
        '<img src="' + img + '.png" srcset="' + img +
        '@2x.png 2x" width="88" height="31" alt="' + clean(title + ' · Northern lights') + '" referrerpolicy="no-referrer"></picture>';
      const kind = button.dataset.copy;
      const value = kind === 'url' ? url : '<a href="' + clean(url) + '">' +
        (kind === 'badge' ? badge : clean(title)) + '</a>';
      try {
        await navigator.clipboard.writeText(value);
        status.textContent = kind === 'url' ? 'Link copied.' : 'HTML copied. Paste it into your page.';
      } catch {
        fallback.value = value;
        fallback.hidden = false;
        fallback.select();
        status.textContent = 'Use your browser’s Copy command.';
      }
    };
  }
  native.hidden = typeof navigator.share !== 'function';
  native.onclick = async () => {
    reset();
    try { await navigator.share(destination()); }
    catch (error) { if (error.name !== 'AbortError') status.textContent = 'Use the copy link button instead.'; }
  };
  area.hidden = false;
  if (!picker) return;
  const preview = document.getElementById('link-preview');
  function render() {
    reset();
    preview.href = destination().url;
    document.getElementById('link-name').textContent = destination().title;
  }
  function restore() {
    if (!location.hash.startsWith('#tool=')) return;
    const id = location.hash.slice(6);
    const parent = new Map(/*MERGED_IDS*/[]).get(id);
    const path = parent ? '/' + parent + '/' + id + '/' : '/' + id + '/';
    if (parent && !Array.from(picker.options).some(option => option.value === path)) {
      const host = Array.from(picker.options).find(option => option.value === '/' + parent + '/');
      if (host) picker.add(new Option(host.text + ' · ' + id, path));
      else if (parent === 'directory' && id === 'doctorcompass') picker.add(new Option('Doctor Compass', path));
    }
    picker.value = path;
    if (!picker.value) picker.value = '/';
    render();
    if (picker.value === '/') status.textContent = 'That tool was unavailable. Choose another destination below.';
    picker.closest('section').scrollIntoView({block:'nearest'});
  }
  picker.onchange = () => {
    render();
    history.replaceState(null, '', picker.value === '/' ? '#bookmark' : '#tool=' + picker.value.split('/').at(-2));
  };
  fetch('/assets/tool-catalog.json', {credentials:'omit'}).then(r => r.json()).then(rows => {
    for (const row of rows.sort((a,b) => a.title.localeCompare(b.title))) {
      if (row.access === 'browser' && /^\/[a-z0-9-]+\/$/.test(row.url))
        picker.add(new Option(row.title, row.url));
    }
    picker.closest('section').hidden = false;
    restore();
    addEventListener('hashchange', restore);
  }).catch(() => {
    picker.closest('section').hidden = false;
    status.textContent = 'The tool list could not load. The homepage link and the gallery below still work.';
  });
})();
