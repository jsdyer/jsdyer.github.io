import factDeck from '/assets/fact-deck.mjs';

const bar = document.querySelector('.factbar');
if (bar) {
  const hide = bar.querySelector('.factbar-hide');
  const next = bar.querySelector('.factbar-next');
  const proof = bar.querySelector('.factbar-proof');
  const source = bar.querySelector('.factbar-source');
  hide.hidden = false;
  hide.addEventListener('click', () => {
    bar.remove();
    const main = document.querySelector('main');
    main.tabIndex = -1;
    main.focus({preventScroll:true});
  });
  // Resolve from the script, even if switching exhibits changed the page address.
  const url = new URL(bar.dataset.cards, import.meta.url);
  fetch(url).then(response => {
    if (!response.ok) throw Error('No fact deck');
    return response.json();
  }).then(cards => {
    const another = factDeck(cards);
    function show() {
      const card = another();
      proof.href = card.href;
      bar.querySelector('.factbar-card').href = '/v2/fact-postcards/?fact=' + encodeURIComponent(card.id);
      proof.querySelector('strong').textContent = card.topic;
      proof.querySelector('span').textContent = card.fact;
      source.href = card.source;
      source.title = card.publisher;
      source.setAttribute('aria-label', 'Original source, ' + card.publisher);
    }
    show();
    next.addEventListener('click', show);
    next.hidden = cards.length < 2;
  }).catch(() => {
    // The built-in fact, evidence and original publisher still work offline.
  });
}
