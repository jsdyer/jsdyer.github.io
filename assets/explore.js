// Filtering never sends search terms or appends them to a link. Only named
// categories and stable cards can be bookmarked.
(() => {
  const root = document.querySelector('.directory');
  const list = document.getElementById('experience-list');
  const search = document.getElementById('filter');
  const reset = document.getElementById('reset');
  const result = document.getElementById('found');
  const surprise = document.getElementById('surprise');
  const buttons = [...root.querySelectorAll('[data-filter]')];
  const normalize = text => text.normalize('NFKD').replace(/\p{M}/gu,'').toLowerCase()
    .replace(/[^\p{L}\p{N}]+/gu,' ').trim();
  const entries = [...list.children].map(card => ({
    card, text: normalize(['.identity span','h2','p','.origin'].map(s => card.querySelector(s).textContent)
      .concat(card.dataset.terms).join(' '))
  }));
  const picks = [...document.querySelectorAll('.pick')];
  const another = document.getElementById('another');
  let selected = 'all', current = 0;
  function present(index) {
    picks[current].hidden = true;
    current = index;
    picks[current].hidden = false;
    picks[current].querySelector('.buttons').append(another);
  }
  present(0);
  another.hidden = false;
  another.addEventListener('click', () => {
    present((current+1) % picks.length);
    another.focus({preventScroll:true});
  });
  function update() {
    const words = normalize(search.value).split(' ').filter(Boolean);
    let count = 0;
    for (const {card, text} of entries) {
      card.hidden = (selected !== 'all' && card.dataset.kind !== selected) ||
        !words.every(word => text.includes(word));
      if (!card.hidden) count++;
    }
    result.textContent = count ? count + (count === 1 ? ' experience' : ' experiences') :
      'No matches. Try a broader search or clear the filters.';
    reset.hidden = !search.value && selected === 'all';
    surprise.disabled = !count;
    for (const button of buttons) button.setAttribute('aria-pressed', String(button.dataset.filter === selected));
  }
  function setAnchor(key) {
    history.replaceState(null, '', location.pathname + location.search + (key && key !== 'all' ? '#' + key : ''));
  }
  function openBookmark() {
    const key = location.hash.slice(1);
    const target = entries.find(({card}) => card.id === key);
    selected = buttons.some(b => b.dataset.filter === key) ? key : 'all';
    search.value = '';
    update();
    if (target) {
      target.card.focus({preventScroll:true});
      target.card.scrollIntoView({block:'center'});
    } else if (selected !== 'all') root.scrollIntoView();
  }
  root.querySelector('.tools').hidden = false;
  for (const button of buttons) button.addEventListener('click', () => {
    selected = button.dataset.filter;
    setAnchor(selected);
    update();
  });
  search.addEventListener('input', () => { setAnchor(selected); update(); });
  reset.addEventListener('click', () => {
    selected = 'all';
    search.value = '';
    setAnchor(selected);
    update();
    search.focus();
  });
  surprise.addEventListener('click', () => {
    const visible = entries.filter(({card}) => !card.hidden);
    if (!visible.length) return;
    const {card} = visible[Math.floor(Math.random() * visible.length)];
    setAnchor(card.id);
    card.focus({preventScroll:true});
    card.scrollIntoView({block:'center'});
  });
  window.addEventListener('hashchange', openBookmark);
  window.addEventListener('pageshow', event => { if (event.persisted) update(); });
  openBookmark();
})();
