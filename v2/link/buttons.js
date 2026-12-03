(() => {
  const byId = id => document.getElementById(id);
  const gallery = byId('gallery');
  const snippet = byId('snippet');
  const motion = byId('motion');
  const local = byId('local');
  const reduce = matchMedia('(prefers-reduced-motion: reduce)');
  let active;

  function update() {
    const {slug, label} = active.dataset;
    const animated = active.hasAttribute('data-gif');
    const useGif = animated && motion.checked;
    const png = slug + '.png';
    const gif = slug + '.gif';
    const base = local.checked ? '' : 'https://coolcode.ca/v2/link/buttons/';
    const alt = 'CoolCode.ca · ' + label;
    byId('chosen').textContent = label;
    byId('motion-option').hidden = !animated;
    byId('motion-hint').hidden = !useGif;
    byId('png').href = 'buttons/' + png;
    byId('gif').href = 'buttons/' + gif;
    byId('gif').hidden = !animated;
    byId('large').src = 'buttons/' + (useGif && !reduce.matches ? gif : png);
    byId('instructions').textContent = local.checked
      ? 'Download ' + (useGif ? png + ' and ' + gif : png) + ' and put ' +
        (useGif ? 'both files' : 'the file') + ' beside your HTML page.'
      : 'The image loads from CoolCode. You can paste the code as it is.';
    const image = '<img src="' + base + png + '" width="88" height="31" alt="' + alt + '">';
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
    motion.checked = false;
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
  reduce.addEventListener('change', update);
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
  byId('maker').hidden = false;
  select(gallery.firstElementChild, false);
})();
