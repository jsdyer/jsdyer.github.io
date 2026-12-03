(() => {
  const byId = id => document.getElementById(id);
  const gallery = byId('gallery');
  const snippet = byId('snippet');
  const motion = byId('motion');
  const play = byId('play');
  const local = byId('local');
  const reduce = matchMedia('(prefers-reduced-motion: reduce)');
  let active;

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
    const {slug, label} = active.dataset;
    const animated = active.hasAttribute('data-gif');
    const useGif = animated && motion.checked;
    const png = slug + '.png';
    const retina = slug + '@2x.png';
    const gif = slug + '.gif';
    const base = local.checked ? '' : 'https://coolcode.ca/v2/link/buttons/';
    const alt = label === 'CoolCode.ca' ? label : 'CoolCode.ca · ' + label;
    byId('chosen').textContent = label;
    byId('motion-option').hidden = !animated;
    byId('motion-hint').hidden = !useGif;
    byId('png').href = 'buttons/' + png;
    byId('retina').href = 'buttons/' + retina;
    byId('gif').href = 'buttons/' + gif;
    byId('gif').hidden = !animated;
    byId('large').src = 'buttons/' + retina;
    preview(byId('sample'), slug, useGif && !reduce.matches);
    byId('instructions').textContent = local.checked
      ? 'Save ' + retina + (useGif ? ' and ' + gif : '') + ' beside your HTML page. The code displays the larger PNG at 88 × 31.'
      : 'Paste the HTML as it is. CoolCode hosts the files and supplies a sharper PNG for high-density displays.';
    const source = local.checked ? 'src="' + retina + '"'
      : 'src="' + base + png + '" srcset="' + base + retina + ' 2x"';
    const image = '<img ' + source + ' width="88" height="31" alt="' + alt + '">';
    const body = useGif
      ? '<picture>\n    <source media="(prefers-reduced-motion: no-preference)" srcset="' +
        base + gif + '">\n    ' + image + '\n  </picture>'
      : image;
    snippet.value = '<a href="https://coolcode.ca/">\n  ' + body + '\n</a>';
    byId('result').textContent = '';
  }

  function select(button, move) {
    active = button;
    for (const choice of gallery.children) {
      choice.setAttribute('aria-pressed', String(choice === button));
    }
    motion.checked = button.hasAttribute('data-gif');
    update();
    if (move && matchMedia('(max-width: 850px)').matches) {
      byId('chosen').focus({preventScroll:true});
      byId('maker').scrollIntoView({block:'start'});
    }
  }

  // The original links remain direct downloads when scripting is unavailable.
  for (const link of [...gallery.children]) {
    const button = document.createElement('button');
    button.type = 'button';
    button.dataset.slug = link.getAttribute('href').split('/').pop().split('.')[0];
    button.dataset.label = link.textContent;
    if (link.hasAttribute('data-gif')) button.dataset.gif = '';
    button.append(...link.childNodes);
    button.addEventListener('click', () => select(button, true));
    link.replaceWith(button);
  }
  motion.addEventListener('change', update);
  local.addEventListener('change', update);
  play.addEventListener('change', playGallery);
  reduce.addEventListener('change', () => {
    if (reduce.matches) {
      play.checked = false;
      playGallery();
    }
    update();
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
  byId('play-option').hidden = false;
  byId('maker').hidden = false;
  select(gallery.firstElementChild, false);
})();
