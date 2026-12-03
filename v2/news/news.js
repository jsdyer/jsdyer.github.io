(() => {
  const filters = document.getElementById('news-filters');
  const cards = document.querySelectorAll('article[data-kind]');
  const buttons = filters.querySelectorAll('button');
  function select(active) {
    let count = 0;
    for (const button of buttons) button.setAttribute('aria-pressed', String(button === active));
    for (const card of cards) {
      card.hidden = !!active.dataset.kind && card.dataset.kind !== active.dataset.kind;
      if (!card.hidden) count++;
    }
    document.getElementById('news-count').textContent = count + (count === 1 ? ' entry' : ' entries');
  }
  for (const button of buttons) button.addEventListener('click', () => select(button));
  select(buttons[0]);
  filters.hidden = false;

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
