(() => {
  const root = document.getElementById('gift-tags');
  if (!root) return;
  const find = selector => root.querySelector(selector);
  const to = find('#gt-to'), from = find('#gt-from'), repeat = find('#gt-repeat');
  const blank = find('#gt-blank'), greeting = find('#gt-greeting'), style = find('#gt-style');
  const sheets = find('.gt-sheets'), expand = find('.gt-expand'), print = find('.gt-print');
  const error = find('.gt-error'), count = find('#gt-count');
  const perPage = 8;

  function tag(recipient, sender, position) {
    const label = find('#gt-label').content.firstElementChild.cloneNode(true);
    const design = style.value === 'mix' ? (position % 2 ? 'green' : 'post') : style.value;
    label.dataset.design = design;
    if (design !== 'post') label.querySelector('img').remove();
    const french = greeting.selectedOptions[0].lang === 'fr';
    if (french) label.lang = 'fr';
    label.querySelector('.gt-wish').textContent = greeting.value;
    const names = [recipient, sender];
    const captions = french ? ['À', 'De'] : ['To', 'From'];
    label.querySelectorAll('.gt-line').forEach((line, i) => {
      line.firstElementChild.textContent = captions[i];
      const name = line.querySelector('bdi');
      name.textContent = names[i];
      if (names[i].length > 11) name.className = 'gt-long';
    });
    return label;
  }

  function update() {
    to.disabled = from.disabled = repeat.disabled = blank.checked;
    const names = blank.checked ? [] : to.value.split(/\r?\n/).map(s => s.trim()).filter(Boolean);
    const sender = blank.checked ? '' : from.value.trim();
    const tooLong = names.findIndex(name => name.length > from.maxLength);
    error.hidden = tooLong < 0;
    error.textContent = error.hidden ? '' :
      'Shorten recipient ' + (tooLong + 1) + ' to ' + from.maxLength + ' characters so the name fits.';
    to.setAttribute('aria-invalid', String(!error.hidden));
    print.disabled = !error.hidden;
    const pages = Math.max(1, Math.ceil(names.length / perPage));
    count.textContent = pages + (pages === 1 ? ' sheet' : ' sheets') + ' · ' + pages * perPage + ' tags';
    const fragment = document.createDocumentFragment();
    for (let n = 0; n < pages; n++) {
      const sheet = document.createElement('div');
      sheet.className = 'gt-sheet';
      for (let j = 0; j < perPage; j++) {
        const index = n * perPage + j;
        const name = names[index] || (repeat.checked && names.length ? names[index % names.length] : '');
        sheet.append(tag(name, sender, j));
      }
      fragment.append(sheet);
    }
    sheets.replaceChildren(fragment);
  }
  root.addEventListener('input', update);
  expand.addEventListener('click', () => {
    const all = sheets.classList.toggle('gt-all');
    expand.setAttribute('aria-expanded', String(all));
    expand.textContent = all ? 'Show first two tags' : 'Show all tags';
    if (!all) find('.gt-preview').scrollIntoView({block:'nearest'});
  });

  // Only the tag button changes the print scope. A normal page print omits names.
  window.addEventListener('afterprint', () => document.body.classList.remove('gt-printing'));
  print.addEventListener('click', async () => {
    const illustration = sheets.querySelector('img');
    if (illustration) {
      try { await illustration.decode(); }
      catch {
        error.hidden = false;
        error.textContent = 'The postcard could not load. Try again or choose the evergreen or black and white design.';
        return;
      }
    }
    document.body.classList.add('gt-printing');
    window.print();
  });
  update();
  find('.gt-work').hidden = false;
})();
