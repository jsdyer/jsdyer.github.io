// The geometry comes from the archived network. Animation is just a way of tracing it.
const game = document.querySelector('#cf-game');
const cards = [...game.querySelectorAll('.cf-card')];
const buttons = [...game.querySelectorAll('.cf-nav button')];
const results = new Map();
let current = 0;

function show(index, moveFocus = true) {
  current = index;
  const card = cards[current];
  for (const item of cards) item.hidden = item !== card;
  for (const [i, button] of buttons.entries()) {
    const scored = results.get(cards[i]);
    button.textContent = String(i + 1) + (scored === undefined ? '' : scored ? ' ✓' : ' ×');
    button.setAttribute('aria-label', 'Pair ' + (i + 1) + (scored === undefined ? '' : scored ? ', correct' : ', missed'));
    button.setAttribute('aria-current', String(i === current));
  }
  game.querySelector('#cf-count').textContent = 'Pair ' + (index + 1) + ' of ' + cards.length;
  const score = [...results.values()].filter(Boolean).length;
  game.querySelector('#cf-score').textContent = results.size ? score + ' of ' + results.size + ' correct' : '';
  const done = results.size === cards.length;
  game.querySelector('.cf-complete').hidden = !done;
  if (done) game.querySelector('.cf-complete span').textContent = 'You got ' + score + ' of ' + cards.length + ' pairs right.';
  const revealed = results.has(card);
  card.classList.toggle('cf-wait', !revealed);
  for (const path of card.querySelectorAll('.cf-trace .cf-a, .cf-trace .cf-b')) {
    // Give short streams a visible lead beyond the start marker too.
    path.style.setProperty('--cf-lead', String(Math.min(65, 4500 / path.getTotalLength())));
  }
  card.querySelector('.cf-guess').hidden = revealed;
  card.querySelector('.cf-result').hidden = !revealed;
  card.querySelector('.cf-result .cf-actions').hidden = !revealed;
  card.querySelector('.cf-next').hidden = done;
  if (moveFocus) {
    card.querySelector('h3').focus({preventScroll:true});
    card.scrollIntoView({block:'nearest'});
  }
}

function trace(card) {
  card.classList.remove('cf-running');
  // Restart the CSS stroke reveal even if the previous replay is still running.
  void card.offsetWidth;
  card.classList.add('cf-running');
}
buttons.forEach((button, i) => button.addEventListener('click', () => show(i)));
for (const card of cards) {
  for (const guess of card.querySelectorAll('.cf-guess button')) {
    guess.addEventListener('click', () => {
      if (results.has(card)) return;
      const correct = guess.value === card.dataset.join;
      results.set(card, correct);
      card.querySelector('.cf-verdict').textContent = correct ? 'Right! ' : 'Missed it. ';
      show(current, false);
      card.querySelector('h4').focus({preventScroll:true});
      trace(card);
    });
  }
  card.querySelector('.cf-replay').addEventListener('click', () => {
    card.querySelector('.cf-field').scrollIntoView({block:'nearest'});
    trace(card);
  });
  card.querySelector('.cf-next').addEventListener('click', () => {
    let next = current;
    do next = (next + 1) % cards.length;
    while (results.has(cards[next]) && next !== current);
    show(next);
  });
}

game.querySelector('#cf-reset').addEventListener('click', () => {
  const previousFirst = cards[0];
  for (let i = cards.length-1; i > 0; i--) {
    const j = Math.floor(Math.random() * (i+1));
    [cards[i], cards[j]] = [cards[j], cards[i]];
  }
  if (cards.length > 1 && previousFirst === cards[0]) cards.push(cards.shift());
  results.clear();
  for (const card of cards) {
    card.querySelector('details').open = false;
    card.classList.remove('cf-running');
  }
  show(0);
});
game.querySelector('.cf-status').hidden = false;
game.querySelector('.cf-nav').hidden = false;
show(0, false);
