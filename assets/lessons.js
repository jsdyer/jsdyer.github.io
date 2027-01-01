// Keep search terms local. A shared URL identifies one reviewed lesson.
(() => {
  const root = document.querySelector('.notebook');
  const $ = selector => root.querySelector(selector);
  const controls = $('.controls'), search = $('.search input'), filters = [...root.querySelectorAll('[data-filter]')];
  const list = $('#lesson-list'), picker = $('.picker'), turn = $('.turn');
  const mobile = matchMedia('(max-width: 760px)');
  const fold = text => text.replace(/\s+/g, ' ').replace(/(\d),(?=\d)/g, '$1').normalize('NFD').replace(/\p{M}/gu, '').toLowerCase();
  const entries = [...root.querySelectorAll('#reading article')].map((article, i) => ({
    article, item: list.children[i], id: article.id,
    text: fold(article.innerText + ' ' + article.dataset.keys),
  }));
  let topic = 'All', current, matches, feedback;
  function openIndex(open) {
    picker.hidden = !mobile.matches || !matches.length;
    picker.setAttribute('aria-expanded', String(open));
    list.hidden = mobile.matches && !open;
  }
  function showRow() {
    if (!current || list.hidden) return;
    const row = current.item.getBoundingClientRect(), box = list.getBoundingClientRect();
    if (row.top < box.top || row.bottom > box.bottom) list.scrollTop += row.top - box.top - box.height / 3;
  }
  function display(entry, jump) {
    current = entry;
    const i = matches.indexOf(entry);
    for (const e of entries) {
      e.article.hidden = e !== entry;
      if (e === entry) e.item.firstChild.setAttribute('aria-current', 'true');
      else e.item.firstChild.removeAttribute('aria-current');
    }
    clearTimeout(feedback);
    $('#copied').textContent = '';
    $('#permalink').hidden = true;
    turn.hidden = !entry;
    $('.empty').hidden = !!entry;
    $('#back').disabled = i <= 0;
    $('#next').disabled = i === matches.length - 1;
    openIndex(false);
    showRow();
    if (jump && entry) {
      entry.article.focus({preventScroll: true});
      const y = entry.article.getBoundingClientRect().top;
      if (mobile.matches || y < 30 || y > innerHeight * .57) {
        $('#reading').scrollIntoView({block: 'start'});
      }
    }
  }
  function filter(preferred, jump = false) {
    const words = fold(search.value).trim().split(/\s+/);
    matches = entries.filter(e => (topic === 'All' || e.article.dataset.topic === topic) &&
        words.every(word => e.text.includes(word)));
    for (const e of entries) e.item.hidden = !matches.includes(e);
    for (const button of filters) button.setAttribute('aria-pressed', String(button.dataset.filter === topic));
    $('#result-count').textContent = matches.length + (matches.length === 1 ? ' lesson' : ' lessons');
    $('#reset-list').hidden = topic === 'All' && !search.value;
    display(matches.includes(preferred) ? preferred : matches[0], jump);
  }
  function changeFilters() {
    filter();
    // Don't make a history entry for every keystroke.
    const hash = current ? '#' + current.id : '';
    if (location.hash !== hash) history.replaceState(null, '', location.pathname + location.search + hash);
  }
  function reset() {
    topic = 'All';
    search.value = '';
    changeFilters();
    search.focus();
  }
  function go(entry) {
    if (!entry) return;
    if (location.hash !== '#' + entry.id) history.pushState(null, '', '#' + entry.id);
    display(entry, true);
  }
  function followHash() {
    const entry = entries.find(e => '#' + e.id === location.hash);
    if (!entry || (matches && !matches.includes(entry))) {
      search.value = '';
      topic = 'All';
    }
    filter(entry, !!entry);
  }
  for (const e of entries) {
    e.item.firstChild.addEventListener('click', event => {
      if (event.ctrlKey || event.metaKey || event.altKey || event.shiftKey || event.button) return;
      event.preventDefault();
      go(e);
    });
  }
  for (const button of filters) button.addEventListener('click', () => {
    topic = button.dataset.filter;
    changeFilters();
  });
  picker.addEventListener('click', () => {
    openIndex(list.hidden);
    showRow();
  });
  list.addEventListener('keydown', event => {
    if (event.key === 'Escape' && mobile.matches) {
      openIndex(false);
      picker.focus();
    }
  });
  mobile.addEventListener('change', () => { openIndex(false); showRow(); });
  search.addEventListener('input', changeFilters);
  search.addEventListener('keydown', event => { if (event.key === 'Enter') go(current); });
  $('#reset-list').addEventListener('click', reset);
  $('#restore').addEventListener('click', reset);
  $('#next').addEventListener('click', () => go(matches[matches.indexOf(current) + 1]));
  $('#back').addEventListener('click', () => go(matches[matches.indexOf(current) - 1]));
  $('#copy').addEventListener('click', async () => {
    const selected = current;
    const link = location.origin + location.pathname + '#' + selected.id;
    try {
      await navigator.clipboard.writeText(link);
      if (selected !== current) return;
      $('#copied').textContent = 'Link copied';
      clearTimeout(feedback);
      feedback = setTimeout(() => { $('#copied').textContent = ''; }, 2200);
    } catch {
      if (selected !== current) return;
      const input = $('#permalink');
      input.hidden = false;
      input.value = link;
      input.select();
    }
  });
  window.addEventListener('hashchange', followHash);
  controls.hidden = false;
  root.classList.add('interactive');
  followHash();
})();
