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

  function licence(item) {
    const credit = item.copyright || '';
    if (/^(NASA|NASA Goddard Space Flight Center|Public Domain)$/i.test(credit.trim())) return true;
    const cc = credit.match(/\bCC (BY(?:-SA)?) ([34]\.0)( IGO)?\s*$/i);
    if (!cc) return false;
    return 'https://creativecommons.org/licenses/' + cc[1].toLowerCase() + '/' + cc[2] + (cc[3] ? '/igo/' : '/');
  }
  const canShow = a => a.media_type === 'image' && nasa(a.url) && licence(a);
  // Match both date and title. These photographs have their own provenance.
  // A directly previewable daily original always takes precedence.
  const companions = {
    '2026-12-07': {
      title:'Deep Andromeda', file:'galex-m31.jpg', label:'Andromeda in ultraviolet',
      credit:'NASA/JPL-Caltech · GALEX', source:'https://science.nasa.gov/photojournal/andromeda/',
      intro:'Kay Ogetay’s photograph reveals faint clouds around the Andromeda Galaxy. The view shown here traces young, hot stars in the same galaxy using ultraviolet light.'
    },
    '2026-12-06': {
      title:'Parker: Sounds of the Solar Wind', file:'parker.png', label:'The solar wind seen by Parker’s WISPR cameras',
      credit:'NASA/Johns Hopkins APL/Naval Research Lab',
      source:'https://science.nasa.gov/science-research/heliophysics/nasas-parker-solar-probe-snaps-closest-ever-images-to-sun/'
    },
    '2026-12-05': {
      title:"MESSENGER's First Day", file:'messenger.jpg', label:'MESSENGER’s first image from Mercury orbit',
      credit:'NASA/Johns Hopkins APL/Carnegie Institution of Washington',
      source:'https://science.nasa.gov/photojournal/first-image-ever-obtained-from-mercury-orbit/'
    },
    '2026-12-03': {
      title:"The Dragon's Egg", file:'eso2407a.jpg', label:'The nebula around HD 148937 in visible light',
      credit:'ESO/VPHAS+ team. Acknowledgement: CASU', terms:'https://creativecommons.org/licenses/by/4.0/',
      source:'https://www.eso.org/public/images/eso2407a/'
    },
    '2026-12-01': {
      title:'Asteroids Didymos and Dimorphos After Impact', file:'dimorphos.jpg',
      label:'Dimorphos two seconds before impact, seen by DART', credit:'NASA/APL',
      source:'https://science.nasa.gov/asset/hubble/surface-image-of-dimorphos/'
    }
  };
  const fallback = [find('figure'), find('.astro-copy [aria-live]')].map(n => n.cloneNode(true));
  const dateLabel = a => dateFormat.format(new Date(a.date));
  const failed = new Set();
  function anchor(href, text) {
    const a = document.createElement('a');
    a.href = href;
    a.textContent = text;
    return a;
  }
  function preview(a) {
    if (canShow(a)) {
      const url = nasa(a.url);
      if (url.hostname === 'assets.science.nasa.gov' && url.pathname.startsWith('/dynamicimage/')) {
        url.search = 'w=900&fit=clip';
      }
      return {src:url.href, credit:a.copyright, terms:licence(a), source:nasa(a.page_url)};
    }
    const c = companions[a.date];
    return c && c.title === a.title ? {...c, src:'/assets/astronomy/'+c.file} : null;
  }
  function show(item, entries) {
    const view = preview(item), link = find('#astro-photo'), caption = find('figcaption');
    const image = new Image();
    image.alt = view.label || item.title;
    image.loading = 'lazy';
    image.referrerPolicy = 'no-referrer';
    image.onerror = () => {
      if (find('#astro-photo img') !== image) return;
      failed.add(item);
      browse(entries);
    };
    link.href = view.source;
    link.replaceChildren(image);
    caption.replaceChildren();
    if (view.label) caption.append('Another view · '+view.label+' · ', anchor(view.source,view.credit));
    else caption.append(view.credit);
    if (typeof view.terms === 'string') caption.append(' · ',anchor(view.terms,'Licence'));
    find('#astro-title').textContent = item.title;
    const summary = (item.explanation || '').replace(/\s+([,.!?])/g, '$1').split(/Tomorrow.s picture/i)[0].trim();
    const excerpt = summary.slice(0,225);
    const stop = Math.max(...['. ', '? ', '! '].map(mark => excerpt.lastIndexOf(mark)));
    const lead = view.intro || (summary.length <= 225 ? summary : stop > 45 ? excerpt.slice(0,stop+1) : excerpt.replace(/\s+\S*$/, '') + '…');
    find('#astro-summary').textContent = dateLabel(item) + (lead ? ' · ' + lead : '');
    const video = item.media_type === 'video';
    const story = find('#astro-story'), credit = find('#astro-credit');
    story.href = nasa(item.page_url);
    story.textContent = (video ? 'Watch ' : 'Read about ') + item.title + ' at NASA ↗';
    credit.replaceChildren();
    if (view.label) {
      const direct = !video && (nasa(item.hdurl) || nasa(item.url));
      const by = item.copyright ? ' · '+item.copyright : '';
      if (direct) credit.append(anchor(direct,'See the original photograph ↗'),by);
      else if (by) credit.textContent = (video ? 'Video' : 'Daily selection')+by;
    }
    image.src = view.src;
  }
  function browse(entries) {
    const illustrated = entries.filter(a => !failed.has(a) && preview(a));
    const latest = find('#astro-latest'), other = find('#astro-other'), list = find('#astro-other ul');
    const external = entries.filter(a => !illustrated.includes(a));
    function addEdition(parent, a) {
      parent.append(anchor(nasa(a.page_url),dateLabel(a)+' · '+a.title+' ↗'));
      const original = a.media_type === 'image' && (nasa(a.hdurl) || nasa(a.url));
      if (original) parent.append(' · ',anchor(original,a.copyright || 'Original image'));
    }
    latest.hidden = illustrated[0] === entries[0];
    latest.replaceChildren();
    if (!latest.hidden) {
      latest.append('Latest at NASA · ');
      addEdition(latest,external.shift());
    }
    list.replaceChildren();
    for (const item of external) {
      const li = document.createElement('li');
      addEdition(li,item);
      list.append(li);
    }
    other.hidden = !list.children.length;
    days.replaceChildren(...illustrated.map(a => new Option(dateLabel(a),a.date)));
    days.parentElement.hidden = illustrated.length < 2;
    days.onchange = () => show(illustrated[days.selectedIndex],entries);
    if (illustrated.length) show(illustrated[0],entries);
    else {
      find('figure').replaceWith(fallback[0].cloneNode(true));
      find('.astro-copy [aria-live]').replaceWith(fallback[1].cloneNode(true));
      find('#astro-title').textContent = 'From the NASA archive · Andromeda in ultraviolet';
      find('#astro-summary').textContent = 'NASA’s Galaxy Evolution Explorer traced young, hot stars along the galaxy’s spiral arms.';
    }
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
        browse(entries);
        return;
      } catch { /* Try the preceding successful capture. */ }
    }
  }
  // The permanent links work even during a NASA or Pages outage.
  load().catch(() => {});
})();
