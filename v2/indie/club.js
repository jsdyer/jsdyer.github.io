(() => {
  const $ = id => document.getElementById(id);
  const cards = [...$('assignments').children];
  const monday = Date.UTC(2026,10,30);
  const week = 7 * 86400000;
  const mod = i => (i % cards.length + cards.length) % cards.length;
  const selected = () => new URL(location.href).searchParams.get('walk');
  const edition = document.createElement('div');
  edition.id = 'edition';
  let index, shownWeek;
  function show() {
    shownWeek = Math.floor((Date.now() - monday) / week);
    index = cards.findIndex(card => card.id === selected());
    if (index < 0) index = mod(shownWeek);
    const date = new Date(monday + shownWeek * week).toLocaleDateString('en-CA',
      {month:'short',day:'numeric',year:'numeric',timeZone:'UTC'});
    edition.textContent = (index === mod(shownWeek) ? 'Week of ' + date : 'Photo walk') +
      ' · ' + (index + 1) + ' of ' + cards.length;
    cards.forEach((card,i) => {card.hidden = i !== index;});
    cards[index].prepend(edition);
    $('permalink').href = '?walk=' + cards[index].id + '#walk';
  }
  function choose(i) {
    const url = new URL(location.href);
    if (i === null) url.searchParams.delete('walk');
    else url.searchParams.set('walk',cards[mod(i)].id);
    url.hash = 'walk';
    history.pushState(null,'',url);
    show();
  }
  $('prev').onclick = () => choose(index-1);
  $('next').onclick = () => choose(index+1);
  $('current').onclick = () => choose(null);
  $('sheet').onclick = () => {
    document.documentElement.classList.add('sheet');
    window.print();
  };
  addEventListener('afterprint',()=>document.documentElement.classList.remove('sheet'));
  addEventListener('popstate',show);
  addEventListener('pageshow',show);
  setInterval(()=>{if (Math.floor((Date.now()-monday)/week)!==shownWeek) show();},60000);
  show();
  $('permalink').hidden = false;
  document.querySelector('.controls').hidden = false;
})();
