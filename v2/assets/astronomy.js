(() => {
  const panel = document.querySelector('#astronomy');
  const find = selector => panel.querySelector(selector);
  const days = find('select');
  const dateFormat = new Intl.DateTimeFormat('en-CA', {dateStyle:'long', timeZone:'UTC'});
  const validDate = d => /^\d{4}-\d\d-\d\d$/.test(d) && Number.isFinite(Date.parse(d)) &&
    new Date(d).toISOString().startsWith(d);
  const nasa = value => {
    try {
      const url = new URL(value);
      if (url.protocol === 'https:' && url.hostname.endsWith('.nasa.gov') && !url.username && !url.password) return url;
    } catch {}
    return null;
  };

  // On video days or when reuse is unclear, keep the daily article and
  // identify the separate Earth photograph by instrument and observation date.
  function earthPhoto(earth) {
    const date = earth?.taken?.slice(0,10);
    if (!validDate(date) || !nasa(earth.image) || !nasa(earth.full)) return null;
    return {date, title:'Earth from DSCOVR', copyright:'NASA EPIC team',
      page_url:earth.full, url:earth.image};
  }
  function licence(item) {
    const credit = item.copyright || '';
    if (/^(NASA|NASA Goddard Space Flight Center|Public Domain)$/i.test(credit.trim())) return true;
    const cc = credit.match(/\bCC (BY(?:-SA)?) ([34]\.0)( IGO)?\s*$/i);
    if (!cc) return false;
    return 'https://creativecommons.org/licenses/' + cc[1].toLowerCase() + '/' + cc[2] + (cc[3] ? '/igo/' : '/');
  }
  const canShow = a => a.media_type === 'image' && nasa(a.url) && licence(a);
  function plate(item, separate) {
    const figure = find('figure'), link = find('#astro-photo'), caption = find('figcaption');
    if (!item) { figure.hidden = true; link.replaceChildren(); return; }
    const url = nasa(item.url);
    if (url.hostname === 'assets.science.nasa.gov' && url.pathname.startsWith('/dynamicimage/')) {
      url.search = 'w=900&fit=clip';
    }
    const image = new Image();
    image.alt = item.title + (separate ? ' · open the full image' : ' · open the NASA article');
    image.loading = 'lazy';
    image.referrerPolicy = 'no-referrer';
    image.onerror = () => { if (link.firstChild === image) figure.hidden = true; };
    link.href = nasa(item.page_url);
    link.replaceChildren(image);
    caption.replaceChildren((separate ? 'Earth observation · ' + item.title + ' · ' + dateFormat.format(new Date(item.date)) + ' · ' : '') + item.copyright);
    if (typeof licence(item) === 'string') {
      const terms = document.createElement('a');
      terms.href = licence(item);
      terms.textContent = 'Licence';
      caption.append(' · ', terms);
    }
    figure.hidden = false;
    image.src = url.href;
  }
  function show(item, earth) {
    const story = find('#astro-story');
    find('#astro-title').textContent = item.title;
    const summary = (item.explanation || '').replace(/\s+([,.!?])/g, '$1').split(/Tomorrow.s picture/i)[0].trim();
    const excerpt = summary.slice(0,225);
    const stop = Math.max(...['. ', '? ', '! '].map(mark => excerpt.lastIndexOf(mark)));
    const lead = summary.length <= 225 ? summary : stop > 45 ? excerpt.slice(0,stop+1) : excerpt.replace(/\s+\S*$/, '') + '…';
    find('#astro-summary').textContent = dateFormat.format(new Date(item.date)) + (lead ? ' · ' + lead : '');
    story.href = nasa(item.page_url);
    story.textContent = item.media_type === 'video' ? 'Watch at NASA ↗' : 'See the full picture and explanation at NASA ↗';
    const photo = canShow(item) ? item : earth;
    find('#astro-credit').textContent = photo !== item && item.copyright ? 'Daily feature credit · ' + item.copyright : '';
    plate(photo, photo !== item);
  }
  async function read(path) {
    const result = await fetch('/nasa/data/' + path, {signal:AbortSignal.timeout(9000)});
    if (!result.ok) throw Error('Capture unavailable');
    return result.json();
  }
  async function load() {
    const index = await read('index.json');
    const recent = index.captures.filter(c => validDate(c.date) && (!c.status?.apod || c.status.apod === 'ok'));
    for (const capture of recent.slice(0,3)) {
      try {
        const data = await read('captures/' + capture.date + '.json');
        const entries = data.apod.filter(a => a && validDate(a.date) && typeof a.title === 'string' &&
          a.title.trim() && nasa(a.page_url)).sort((a,b) => b.date.localeCompare(a.date));
        if (!entries.length) continue;
        const earth = earthPhoto(data.earth);
        show(entries[0], earth);
        days.replaceChildren(...entries.map(a => new Option(dateFormat.format(new Date(a.date)), a.date)));
        days.parentElement.hidden = entries.length < 2;
        days.onchange = () => show(entries[days.selectedIndex], earth);
        return;
      } catch { /* Try the preceding successful capture. */ }
    }
  }
  // The permanent links work even during a NASA or Pages outage.
  load().catch(() => {});
})();
