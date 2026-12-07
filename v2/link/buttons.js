(() => {
  const byId = id => document.getElementById(id);
  const gallery = byId('gallery');
  const snippet = byId('snippet');
  const motion = byId('motion');
  const play = byId('play');
  const local = byId('local');
  const reduce = matchMedia('(prefers-reduced-motion: reduce)');
  const groups = byId('groups');
  const animatedOnly = byId('animated-only');
  const key = button => '#button-' + button.dataset.slug;
  // Labels also appear in HTML that other sites paste into their pages.
  const escape = text => text.replaceAll('&', '&amp;').replaceAll('"', '&quot;')
    .replaceAll('<', '&lt;').replaceAll('>', '&gt;');
  let active, group = 'All';

  // A GIF has no pause API. Restore both PNG candidates to stop it.
  function preview(img, slug, animate) {
    const path = 'buttons/' + slug;
    if (animate) img.removeAttribute('srcset');
    else img.srcset = path + '@2x.png 2x';
    img.src = path + (animate ? '.gif' : '.png');
  }

  function playGallery() {
    for (const choice of gallery.querySelectorAll('[data-gif]')) {
      preview(choice.querySelector('img'), choice.dataset.slug, play.checked);
    }
  }

  function update() {
    const {slug, label, target} = active.dataset;
    const animated = active.hasAttribute('data-gif');
    const useGif = animated && motion.checked;
    const png = slug + '.png';
    const retina = slug + '@2x.png';
    const gif = slug + '.gif';
    const base = local.checked ? '' : 'https://coolcode.ca/v2/link/buttons/';
    const alt = label === 'CoolCode.ca' ? label : 'CoolCode.ca · ' + label;
    byId('chosen').textContent = label;
    byId('permalink').href = key(active);
    byId('visit').href = target;
    byId('visit').textContent = 'Visit ' + target.slice('https://'.length) + ' ↗';
    byId('text-link').textContent = '<a href="' + escape(target) + '">' +
      (target === 'https://coolcode.ca/' ? 'CoolCode.ca · Canadian data tools and calculators' : escape(alt)) + '</a>';
    byId('motion-option').hidden = !animated;
    byId('motion-hint').hidden = !useGif;
    byId('png').href = 'buttons/' + png;
    byId('retina').href = 'buttons/' + retina;
    byId('gif').href = 'buttons/' + gif;
    byId('gif').hidden = !animated;
    byId('large').src = 'buttons/' + retina;
    preview(byId('sample'), slug, useGif && play.checked);
    byId('instructions').textContent = local.checked
      ? 'Save ' + retina + (useGif ? ' and ' + gif : '') + ' beside your HTML page. The code displays the larger PNG at 88 × 31.'
      : 'Paste the HTML as it is. CoolCode hosts the files and supplies a sharper PNG for high-density displays.';
    const source = local.checked ? 'src="' + retina + '"'
      : 'src="' + base + png + '" srcset="' + base + retina + ' 2x"';
    const image = '<img ' + source + ' width="88" height="31" alt="' + escape(alt) + '">';
    const body = useGif
      ? '<picture>\n    <source media="(prefers-reduced-motion: no-preference)" srcset="' +
        base + gif + '">\n    ' + image + '\n  </picture>'
      : image;
    snippet.value = '<a href="' + escape(target) + '">\n  ' + body + '\n</a>';
    byId('result').textContent = '';
  }

  function select(button, move) {
    active = button;
    for (const choice of gallery.children) {
      choice.setAttribute('aria-pressed', String(choice === button));
    }
    motion.checked = button.hasAttribute('data-gif');
    update();
    if (move && (matchMedia('(max-width: 850px)').matches ||
        byId('chosen').getBoundingClientRect().bottom < 0)) {
      byId('chosen').focus({preventScroll:true});
      byId('maker').scrollIntoView({block:'start'});
    }
  }

  // The original links remain direct downloads when scripting is unavailable.
  for (const link of [...gallery.children]) {
    const button = document.createElement('button');
    button.type = 'button';
    button.dataset.slug = link.getAttribute('href').split('/').pop().split('.')[0];
    button.dataset.label = link.textContent.trim();
    button.dataset.target = link.dataset.target;
    button.dataset.group = link.dataset.group;
    button.title = button.dataset.label + (link.hasAttribute('data-gif') ? ' · GIF available' : '');
    button.setAttribute('aria-controls', 'maker');
    if (link.hasAttribute('data-gif')) button.dataset.gif = '';
    button.append(...link.childNodes);
    button.addEventListener('click', event => {
      if (location.hash !== key(button)) history.pushState(null, '', key(button));
      select(button, true);
      if (!event.detail) byId('chosen').focus();
    });
    link.replaceWith(button);
  }
  const choices = [...gallery.children];
  const defaultChoice = choices.find(button => button.dataset.slug === 'aurora') || choices[0];
  function filter() {
    for (const button of groups.children) {
      button.setAttribute('aria-pressed', String(button.textContent === group));
    }
    for (const button of choices) {
      button.hidden = (group !== 'All' && button.dataset.group !== group) ||
        (animatedOnly.checked && !button.hasAttribute('data-gif'));
    }
    const visible = choices.filter(button => !button.hidden);
    byId('count').textContent = visible.length + ' of ' + choices.length;
    if (active?.hidden && visible.length) {
      select(visible[0], false);
      history.replaceState(null, '', key(active));
    }
    byId('maker').hidden = !visible.length;
    byId('empty').hidden = !!visible.length;
  }
  for (const name of new Set(['All', ...choices.map(button => button.dataset.group)])) {
    const button = document.createElement('button');
    button.type = 'button';
    button.textContent = name;
    button.setAttribute('aria-controls', 'gallery');
    button.addEventListener('click', () => {
      group = name;
      filter();
    });
    groups.append(button);
  }
  animatedOnly.addEventListener('change', filter);
  byId('back').addEventListener('click', event => {
    event.preventDefault();
    active.focus({preventScroll:true});
    active.scrollIntoView({block:'center'});
  });
  // Arrows offer a shorter path across the wall than tabbing through every tile.
  gallery.addEventListener('keydown', event => {
    const visible = choices.filter(button => !button.hidden);
    const i = visible.indexOf(event.target);
    if (i < 0) return;
    const columns = visible.filter(button => button.offsetTop === visible[0].offsetTop).length;
    const next = {ArrowLeft:i-1, ArrowRight:i+1, ArrowUp:i-columns, ArrowDown:i+columns,
      Home:0, End:visible.length-1}[event.key];
    if (next === undefined) return;
    event.preventDefault();
    visible[Math.max(0, Math.min(next, visible.length - 1))].focus();
  });
  function restore() {
    const match = choices.find(button => key(button) === location.hash);
    if (!match && location.hash) return;
    const button = match || defaultChoice;
    if (button.hidden) {
      group = 'All';
      animatedOnly.checked = false;
    }
    select(button, !!match);
    filter();
  }
  window.addEventListener('hashchange', restore);
  motion.addEventListener('change', update);
  local.addEventListener('change', update);
  // Keep preview playback separate from the visitor’s choice of embed format.
  let paused = false;
  play.checked = !reduce.matches;
  playGallery();
  play.addEventListener('change', () => {
    paused = !play.checked;
    playGallery();
    update();
  });
  reduce.addEventListener('change', () => {
    play.checked = !reduce.matches && !paused;
    playGallery();
    update();
  });
  byId('permalink').addEventListener('click', async event => {
    if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
    event.preventDefault();
    const url = byId('permalink').href;
    try {
      await navigator.clipboard.writeText(url);
      byId('result').textContent = 'Design link copied.';
    } catch {
      byId('result').textContent = 'Copy this design link from the address bar or here. ' + url;
      history.replaceState(null, '', url);
    }
  });
  byId('copy').addEventListener('click', async () => {
    try {
      await navigator.clipboard.writeText(snippet.value);
      byId('result').textContent = 'HTML copied.';
    } catch {
      snippet.focus();
      snippet.select();
      byId('result').textContent = 'The HTML is selected. Use your browser’s Copy command.';
    }
  });
  byId('filters').hidden = false;
  select(defaultChoice, false);
  filter();
  restore();
})();
