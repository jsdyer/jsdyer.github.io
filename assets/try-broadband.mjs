// Every answer comes from the same readable rows that supply the source links.
const $ = id => document.getElementById('bb-' + id);
const years = [...document.querySelectorAll('.bb-years button')];
const reports = [...$('reports').querySelectorAll('li')];
const lamps = [...document.querySelectorAll('.bb-lights i')];
const choices = new Map();
let selected = 0;
const current = () => choices.get(selected);

function illuminate() {
  const { guess, revealed } = current();
  const value = revealed ? Number(reports[selected].dataset.share) : guess;
  $('mode').textContent = revealed ? 'Survey result' : 'Your guess';
  $('total').textContent = value + '%';
  $('count').textContent = guess + ' of 100';
  $('slider').setAttribute('aria-valuetext', guess + ' out of 100');
  $('play').classList.toggle('bb-known', revealed);
  lamps.forEach((lamp, i) => lamp.classList.toggle('lit', i < value));
}

function show(index) {
  selected = index;
  if (!choices.has(index)) choices.set(index, { guess: 50, revealed: false });
  const { guess, revealed } = current();
  const row = reports[index];
  const { year, age, share } = row.dataset;
  years.forEach((button, i) => button.setAttribute('aria-pressed', String(i === index)));
  $('year').textContent = 'Canada / ' + year;
  $('base').textContent = 'Imagine 100 home internet users aged ' + age + ' or older in ' + year + '.';
  $('slider').value = guess;
  $('guess').hidden = revealed;
  $('result').hidden = !revealed;
  $('next').hidden = !revealed;
  $('reset').hidden = ![...choices.values()].some(choice => choice.revealed);
  if (revealed) {
    const gap = guess - Number(share);
    const units = Math.abs(gap) === 1 ? 'point' : 'points';
    $('verdict').textContent = year + ' · ' + share + ' out of 100 used high speed.';
    $('gap').textContent = gap === 0 ? 'Exactly right. Your guess matched the published percentage.' :
      'You guessed ' + guess + '%. That was ' + Math.abs(gap) + ' percentage ' + units + ' too ' + (gap > 0 ? 'high.' : 'low.');
    $('page').href = row.querySelector('a').href;
    const next = reports.findIndex((_, i) => !choices.get(i)?.revealed);
    $('next').textContent = next < 0 ? 'Compare all three years ↓' : 'Try ' + reports[next].dataset.year + ' →';
  }
  illuminate();
}

years.forEach((button, i) => button.addEventListener('click', () => show(i)));
$('slider').addEventListener('input', event => {
  current().guess = Number(event.target.value);
  illuminate();
});
$('check').addEventListener('click', () => {
  current().revealed = true;
  show(selected);
  $('verdict').focus();
});
$('next').addEventListener('click', () => {
  const next = reports.findIndex((_, i) => !choices.get(i)?.revealed);
  if (next === -1) {
    $('reports').open = true;
    $('reports').querySelector('summary').focus();
    $('reports').scrollIntoView({ block: 'start' });
    return;
  }
  show(next);
  years[next].focus();
});
$('reset').addEventListener('click', () => {
  choices.clear();
  $('reports').open = false;
  show(0);
  years[0].focus();
});
show(0);
$('reports').open = false;
$('play').hidden = false;
