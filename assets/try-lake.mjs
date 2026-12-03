// Use the same published readings and links as the printable table.
const el = id => document.getElementById(id);
const samples = [...document.querySelectorAll('#lk-evidence tbody tr')].map(row => {
  const pair = n => ({
    a: Number(row.cells[n].querySelector('a').firstChild.data),
    b: Number(row.cells[n + 1].textContent),
    href: row.cells[n].querySelector('a').href
  });
  return {depth: +row.dataset.depth, temperature: pair(1), oxygen: pair(3)};
});
const index = depth => samples.findIndex(row => row.depth === depth);
const ruler = document.querySelector('.lk-scale');
const ticks = [...document.querySelectorAll('.lk-tick')];
const guess = el('lake-guess');
const depth = el('lake-depth');
const measure = el('lake-metric');
const deep = samples[index(10)].temperature;
const answer = Math.abs(deep.a - deep.b);
let revealed = false;

function predict() {
  const value = Number(guess.value).toFixed(1) + ' °C';
  el('lk-estimate').value = value;
  guess.setAttribute('aria-valuetext', value + ' apart');
}

function draw() {
  const selected = samples[+depth.value];
  const metric = measure.value;
  const temp = metric === 'temperature';
  const step = temp ? 5 : 1;
  const scale = step * Math.ceil(Math.max(...samples.flatMap(row => [row[metric].a, row[metric].b])) / step);
  const unit = temp ? '°C' : 'mg/L';
  const format = value => value.toFixed(temp ? 1 : 2) + ' ' + unit;
  const {a,b,href} = selected[metric];
  const where = selected.depth === 0 ? 'the surface' : selected.depth + ' m';
  el('lk-a').textContent = format(a);
  el('lk-b').textContent = format(b);
  el('lake-record').href = href;
  el('lake-record').textContent = 'Check ' + where + ' in Lake Profiles';
  el('lk-depth-label').textContent = 'Depth · ' + selected.depth + ' m';
  depth.setAttribute('aria-valuetext', selected.depth + ' metres');
  el('lk-line').style.top = (100 * selected.depth / samples.at(-1).depth) + '%';
  el('lk-heading').textContent = revealed ? 'Compare the two visits' : 'Start at the surface';
  el('lk-gap').textContent = 'At ' + where + ', the 2022 reading was ' + format(a) +
    ' and the 2024 reading was ' + format(b) + '. The gap was ' + format(Math.abs(a-b)) + '.';
  ruler.classList.toggle('lk-open', revealed);
  el('lk-caption').textContent = revealed
    ? selected.depth + ' m selected. Longer bars mean ' + (temp ? 'warmer water' : 'more dissolved oxygen') +
      '. Both sides run from zero to ' + scale + ' ' + unit + '. Tap a depth to inspect it.'
    : 'Surface samples · 0 m below the waterline';
  // Bars extend outwards from the ruler at measured depths only.
  ticks.forEach((tick, i) => {
    tick.classList.toggle('lk-current', i === +depth.value);
    const {a,b} = samples[i][metric];
    tick.querySelectorAll('i').forEach((bar, side) => {
      const value = side ? b : a;
      bar.style.width = (revealed || i === 0 ? 100 * value / scale : 0) + '%';
      bar.style.background = temp ? '#ffbd71' : '#65efcd';
    });
  });
}

function show(withGuess) {
  revealed = true;
  el('lk-start').hidden = true;
  el('lk-explore').hidden = el('lake-reset').hidden = false;
  const off = Math.abs(+guess.value - answer);
  el('lk-verdict').textContent = (withGuess
    ? 'You guessed ' + (+guess.value).toFixed(1) + ' °C. ' +
      (off < .05 ? 'Exactly right! ' : 'You were ' + off.toFixed(1) + ' °C away. ')
    : '') + 'Move up to 7 m to see where the two visits were already pulling apart.';
  depth.value = index(10);
  measure.value = 'temperature';
  draw();
  el('lake-result').focus({preventScroll:true});
  if (document.querySelector('.lk-grid').getBoundingClientRect().top < 0) {
    document.querySelector('.lk-grid').scrollIntoView({block:'start', behavior:'instant'});
  }
}

function reset() {
  revealed = false;
  el('lk-start').hidden = false;
  el('lk-explore').hidden = el('lake-reset').hidden = true;
  el('lk-evidence').open = false;
  depth.value = 0;
  measure.value = 'temperature';
  guess.value = guess.defaultValue;
  predict();
  draw();
}
el('lk-predict').hidden = false;
guess.addEventListener('input', predict);
el('lake-reveal').addEventListener('click', () => show(true));
el('lk-skip').addEventListener('click', () => show(false));
el('lake-reset').addEventListener('click', () => { reset(); guess.focus(); });
ruler.addEventListener('click', event => {
  if (!revealed) return;
  const rect = ruler.getBoundingClientRect();
  const target = samples.at(-1).depth * (event.clientY - rect.top) / rect.height;
  depth.value = samples.reduce((best, row, i) =>
    Math.abs(row.depth - target) < Math.abs(samples[best].depth - target) ? i : best, 0);
  draw();
});
depth.addEventListener('input', draw);
measure.addEventListener('change', draw);
for (const button of document.querySelectorAll('[data-lk-jump]')) {
  button.addEventListener('click', () => { depth.value = index(+button.dataset.lkJump); draw(); });
}
reset();
