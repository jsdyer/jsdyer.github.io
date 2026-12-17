// Search only the examples on this page. No selection leaves the browser.
(() => {
  const field = document.getElementById('connection-query');
  const controls = document.getElementById('connection-filter');
  if (!field || !controls) return;
  const clear = document.getElementById('connection-clear');
  const status = document.getElementById('connection-count');
  const fold = text => text.normalize('NFD').replace(/\p{M}/gu,'').toLowerCase()
    .replace(/[^\p{N}\p{L}]+/gu,' ').trim();
  const examples = [...document.querySelectorAll('#together article')].map(card => {
    const words = [...card.querySelectorAll('h3,p,a')].map(el=>el.textContent).join(' ');
    const routes = [...card.querySelectorAll('a')].map(a=>a.pathname.split('/')[1]);
    return {card, text:fold([words,card.dataset.topics,...routes].join(' '))};
  });
  function filter() {
    const terms=fold(field.value).split(' ').filter(Boolean);
    let n=0;
    for (const {card,text} of examples) {
      card.hidden=!terms.every(term=>text.includes(term));
      if (!card.hidden) n++;
    }
    clear.hidden=!field.value;
    status.textContent=n ? (n===1 ? '1 example' : n+' examples') :
      'No matching examples. Try a tool name or a shorter search.';
  }
  function reset() {
    field.value='';
    filter();
  }
  clear.addEventListener('click',()=>{reset();field.focus();});
  field.addEventListener('input',filter);
  window.addEventListener('hashchange',()=>{
    const card=examples.find(({card})=>'#'+card.id===location.hash)?.card;
    if (card?.hidden) {reset();card.scrollIntoView();}
  });
  controls.hidden=false;
  filter();
})();
