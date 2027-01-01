const $ = name => document.getElementById('ec-' + name);
const {mondays, hours} = JSON.parse($('data').textContent);
const modes = {
  solar: {label:'Grid solar', min:0, max:450},
  demand: {label:'Ontario demand', min:13000, max:17000},
};
const buttons = [...$('metric').querySelectorAll('button')];
const fmt = n => n.toLocaleString('en-CA');
const letter = i => String.fromCharCode(65 + i);
const localTime = hour => ((hour + 1) % 12 || 12) + (hour < 11 ? ' am' : ' pm');
const middle = hours.indexOf(15);
let mode, order, picked;

function scramble(previous) {
  const next = [...mondays];
  for (let i = next.length - 1; i > 0; --i) {
    const j = Math.floor(Math.random() * (i + 1));
    [next[i], next[j]] = [next[j], next[i]];
  }
  // Replaying should always put the eclipse in a new position.
  if (previous && next.findIndex(d => d.day === 8) === previous.findIndex(d => d.day === 8)) {
    next.push(next.shift());
  }
  return next;
}

function change(values, hour) {
  if (hour === 0) return '';
  const diff = values[hour] - values[hour - 1];
  return (diff > 0 ? '+' : '') + fmt(diff);
}

function plot(day, index) {
  const revealed = picked !== null;
  const answer = revealed && day.day === 8;
  const line = day[mode];
  const {min, max, label} = modes[mode];
  const points = line.map((n, i) => [6 + i * 180 / (line.length - 1), 82 - (n - min) * 76 / (max - min)]);
  const hour = $('hour').valueAsNumber;
  const [x, y] = points[hour];
  const values = points.map(pair => pair.join(',')).join(' ');
  const card = document.createElement(revealed ? 'div' : 'button');
  card.className = 'ec-chart';
  const name = letter(index);
  if (revealed) {
    card.setAttribute('role', 'img');
    card.classList.toggle('ec-eclipse', answer);
  } else {
    card.type = 'button';
    card.addEventListener('click', () => reveal(index));
  }
  const tag = answer ? 'Eclipse' : index === picked ? 'Your pick' : '';
  const title = revealed ? name + ' · Apr ' + day.day : name;
  const delta = revealed && hour ? '<small>' + change(line, hour) + ' MW</small>' : '';
  const series = line.map((n, i) => localTime(hours[i]) + ' ' + fmt(n)).join('; ');
  card.setAttribute('aria-label', [title, tag, label + ' in MW by hour ending EDT', series].filter(Boolean).join('. '));
  card.innerHTML = `<span class="ec-id">${title}<small>${tag}</small></span>
    <svg viewBox="0 0 192 88" aria-hidden="true">
      <path d="M6 6H186 M6 44H186 M6 82H186" fill="none" stroke="#3c5275" stroke-dasharray="4 3"/>
      <polygon points="6,82 ${values} 186,82" fill="currentColor" opacity=".12"/>
      <polyline points="${values}" stroke="currentColor" fill="none" stroke-width="3.2" stroke-linejoin="round" stroke-linecap="round"/>
      <line x1="${x}" y1="4" x2="${x}" y2="85" stroke="white" stroke-width="1.5"/>
      <circle cx="${x}" cy="${y}" r="5" fill="white" stroke="#101c35" stroke-width="2"/>
    </svg>
    <span class="ec-value">${fmt(line[hour])} MW${delta}</span>`;
  return card;
}

function draw() {
  const {min, max, label} = modes[mode];
  $('board').dataset.metric = mode;
  $('scale').textContent = `${label} · ${fmt(min)}–${fmt(max)} MW · April 2024`;
  const hour = $('hour').valueAsNumber;
  const time = localTime(hours[hour]) + ' EDT';
  $('time').textContent = time;
  const compared = picked !== null && hour > 0;
  if (compared) $('scale').textContent += ' · Changes since ' + localTime(hours[hour - 1]) + ' EDT';
  $('hour').setAttribute('aria-valuetext', time + '. ' + order.map((d, i) => {
    const title = picked === null ? letter(i) : 'April ' + d.day;
    const delta = compared ? ' (change of ' + change(d[mode], hour) + ' MW)' : '';
    return title + ' ' + fmt(d[mode][hour]) + ' MW' + delta;
  }).join('; '));
  for (const btn of buttons) btn.setAttribute('aria-pressed', String(btn.dataset.mode === mode));
  $('charts').replaceChildren(...order.map(plot));
  $('solar-note').hidden = mode !== 'solar';
  $('demand-note').hidden = mode !== 'demand';
}

function reveal(index) {
  picked = index;
  const solution = order.findIndex(d => d.day === 8);
  $('question').textContent = 'Five Mondays in April';
  $('hour').value = middle;
  $('verdict').textContent = index === solution
    ? `Right! ${letter(index)} was April 8.`
    : `You picked April ${order[index].day}. ${letter(solution)} was April 8.`;
  draw();
  $('result').hidden = false;
  $('verdict').focus({preventScroll:true});
  $('result').scrollIntoView({block:'nearest'});
}

function start() {
  mode = 'solar';
  picked = null;
  order = scramble(order);
  $('hour').value = middle;
  $('question').textContent = 'Which curve is April 8?';
  $('result').hidden = true;
  $('records').open = false;
  draw();
  $('board').hidden = false;
}

$('hour').addEventListener('input', draw);
for (const btn of buttons) btn.addEventListener('click', () => {
  mode = btn.dataset.mode;
  draw();
});
$('replay').addEventListener('click', () => {
  start();
  $('question').focus();
});
start();
