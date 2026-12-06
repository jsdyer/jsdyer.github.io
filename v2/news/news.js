(() => {
  const filters = document.getElementById('news-filters');
  const form = document.getElementById('news-search');
  const query = document.getElementById('news-query');
  const buttons = [...filters.querySelectorAll('button')];
  const clean = text => text.normalize('NFKD').replace(/\p{M}/gu,'').toLowerCase().replace(/[^\p{L}\p{N}]+/gu,' ').trim();
  const cards = [...document.querySelectorAll('article[data-kind]')].map(card => ({
    card, text: clean([card.id, card.innerText, card.querySelector('a').pathname].join(' '))
  }));
  let active = buttons[0];
  function show() {
    const words = clean(query.value).split(' ');
    let count = 0;
    for (const button of buttons) button.setAttribute('aria-pressed', String(button === active));
    for (const {card,text} of cards) {
      card.hidden = (!!active.dataset.kind && card.dataset.kind !== active.dataset.kind) ||
        !words.every(word => text.includes(word));
      if (!card.hidden) count++;
    }
    document.getElementById('news-count').textContent = count ?
      count + (count === 1 ? ' entry' : ' entries') : 'No matches. Try fewer words or show everything.';
  }
  for (const button of buttons) button.addEventListener('click', () => { active = button; show(); });
  query.addEventListener('input', show);
  form.addEventListener('submit', event => event.preventDefault());
  form.addEventListener('reset', event => {
    event.preventDefault();
    query.value = '';
    active = buttons[0];
    show();
    query.focus();
  });
  filters.hidden = form.hidden = false;
  show();

  const status = document.getElementById('copy-status');
  const address = document.getElementById('feed-url');
  for (const link of document.querySelectorAll('#subscribe li a')) {
    const copy = document.createElement('button');
    copy.type = 'button';
    copy.textContent = 'Copy URL';
    copy.setAttribute('aria-label', 'Copy URL for ' + link.textContent);
    copy.addEventListener('click', async () => {
      address.hidden = true;
      try {
        await navigator.clipboard.writeText(link.href);
        status.textContent = 'Copied the feed address for “' + link.textContent + '”.';
      } catch {
        address.value = link.href;
        address.hidden = false;
        address.focus();
        address.select();
        status.textContent = 'Copy this address into your reader.';
      }
    });
    link.parentElement.append(copy);
  }
})();
