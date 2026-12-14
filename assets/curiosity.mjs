// All the exhibits are ordinary links. Filtering needs no network request.
const bar = document.querySelector('.cab-picks');
const cards = [...document.querySelectorAll('.cab-index .cab-card')];
const filters = [...bar.querySelectorAll('[data-picks]')];
function apply(active) {
  const keys = active.dataset.picks.split(' ');
  for (const button of filters) button.setAttribute('aria-pressed', String(active === button));
  for (const card of cards) {
    card.hidden = Boolean(active.dataset.picks) && !keys.some(k => card.classList.contains('cab-' + k));
  }
}
for (const button of filters) button.addEventListener('click', () => apply(button));
document.querySelector('#cab-shuffle').addEventListener('click', () => {
  const visible = cards.filter(card => !card.hidden);
  location.assign(visible[Math.floor(Math.random() * visible.length)].href);
});
bar.hidden = false;
