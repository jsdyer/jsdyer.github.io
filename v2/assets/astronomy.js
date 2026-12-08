(() => {
  const panel = document.querySelector('#astronomy');
  if (!panel) return;
  const entries = JSON.parse(panel.dataset.editions || '[]');
  const find = selector => panel.querySelector(selector);
  const days = find('select');
  const photo = find('#astro-photo');
  const story = find('#astro-story');
  const format = new Intl.DateTimeFormat('en-CA', {dateStyle:'long', timeZone:'UTC'});
  const date = r => format.format(new Date(r.date));
  const safe = value => {
    try {
      const u = new URL(value);
      return u.protocol === 'https:' && u.hostname.endsWith('.nasa.gov') && !u.username && !u.password;
    } catch { return false; }
  };
  const rows = entries.filter(r => safe(r.page));
  function show(r) {
    const action = r.video ? 'Watch the video at NASA ↗' : 'Open this APOD at NASA ↗';
    photo.href = story.href = r.page;
    story.textContent = action;
    find('#astro-title').textContent = r.title;
    find('#astro-summary').textContent = date(r);
    find('figcaption').textContent = r.credit || 'See NASA for the full credit.';
    if (!r.video && r.credit && safe(r.photo)) {
      const img = photo.querySelector('img')?.src === r.photo ? photo.firstElementChild : new Image();
      img.alt = r.title;
      img.loading = 'lazy';
      img.referrerPolicy = 'no-referrer';
      const missing = () => {
        if (photo.contains(img)) photo.textContent = 'View the photograph at NASA ↗';
      };
      img.onerror = missing;
      photo.replaceChildren(img);
      if (img.src !== r.photo) img.src = r.photo;
      else if (img.complete && !img.naturalWidth) missing();
    } else photo.textContent = action;
  }
  if (!rows.length) return;
  days.replaceChildren(...rows.map(r => new Option(date(r) + ' · ' + r.title, r.date)));
  days.parentElement.hidden = rows.length < 2;
  function pick() {
    days.value = rows.some(r => '#astronomy-' + r.date === location.hash) ? location.hash.slice(11) : rows[0].date;
    show(rows[days.selectedIndex]);
    if (location.hash.startsWith('#astronomy-')) panel.scrollIntoView();
  }
  days.onchange = () => {
    show(rows[days.selectedIndex]);
    history.replaceState(null, '', '#astronomy-' + days.value);
  };
  window.addEventListener('hashchange', () => {
    if (location.hash.startsWith('#astronomy')) pick();
  });
  pick();
})();
