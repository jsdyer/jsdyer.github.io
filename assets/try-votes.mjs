const el = id => document.getElementById('vote-' + id);
const fmt = n => n.toLocaleString('en-CA');
const votes = n => fmt(n) + (n === 1 ? ' vote' : ' votes');
const selector = el('riding');
const range = el('range');
const marker = document.querySelector('.vt-track');
let row, gap;

function show(amount) {
  range.value = String(amount);
  const moved = range.valueAsNumber;
  const lead = gap - 2 * moved;
  const leader = lead > 0 ? row.first : row.second;
  for (const [side, candidate, sign] of [['a', row.first, -1], ['b', row.second, 1]]) {
    el(side + '-count').textContent = fmt(candidate[2] + sign * moved);
    el(side + '-delta').textContent = moved ? (sign < 0 ? '−' : '+') + fmt(moved) : 'Unchanged';
  }
  el('status').textContent = lead === 0 ? 'A tie at ' + fmt(row.first[2] - moved) + ' votes each.'
    : leader[0] + ' leads by ' + votes(Math.abs(lead)) + '.';
  marker.dataset.side = lead > 0 ? 'a' : lead < 0 ? 'b' : 'tie';
  marker.style.setProperty('--position', 100 * moved / gap + '%');
  el('moved').textContent = votes(moved) + ' moved';
  range.setAttribute('aria-valuetext', votes(moved) + ' moved. ' + el('status').textContent);
  el('less').disabled = moved === 0;
  el('more').disabled = moved === gap;
  const link = new URL(location.href);
  link.search = new URLSearchParams({riding: selector.value, moved});
  link.hash = '';
  el('share').href = link.href;
}

function choose(moved = 0) {
  row = JSON.parse(selector.selectedOptions[0].dataset.row);
  gap = row.first[2] - row.second[2];
  const threshold = Math.floor(gap / 2) + 1;
  range.max = gap;
  el('title').textContent = row.name;
  el('region').textContent = row.region + ' · Federal election · April 28, 2025';
  for (const [side, candidate] of [['a', row.first], ['b', row.second]]) {
    el(side + '-name').textContent = candidate[0];
    el(side + '-party').textContent = candidate[1];
    el(side + '-actual').textContent = fmt(candidate[2]);
  }
  el('left').textContent = el('right').textContent = fmt(gap) + ' ahead';
  el('tie').hidden = gap % 2 !== 0;
  const tie = gap % 2 ? 'An odd gap skips straight past a tie.'
    : 'Moving ' + votes(gap / 2) + ' produces a tie.';
  el('math').textContent = 'Each switch cuts the original gap by two. ' + tie +
    ' It takes ' + votes(threshold) + ' to put ' + row.second[0] + ' ahead.';
  el('total').textContent = 'All ' + fmt(row.total) + ' valid votes stay in the count, including ' +
    fmt(row.total - row.first[2] - row.second[2]) + ' for other candidates.';
  el('record').href = '/ballothistory/?group=Federal+2025&q=fed-2025-' + selector.value;
  show(moved);
}

selector.addEventListener('change', () => choose());
range.addEventListener('input', () => show(range.valueAsNumber));
el('more').onclick = () => show(range.valueAsNumber + 1);
el('less').onclick = () => show(range.valueAsNumber - 1);
el('flip').onclick = () => show(Math.floor(gap / 2) + 1);
el('tie').onclick = () => show(gap / 2);
el('reset').onclick = () => show(0);
el('random').onclick = () => {
  selector.selectedIndex = (selector.selectedIndex + 1 + Math.floor(Math.random() * (selector.length - 1))) % selector.length;
  choose();
};

const params = new URLSearchParams(location.search);
const match = Array.from(selector.options).find(option => option.value === params.get('riding'));
selector.value = match ? match.value : selector.querySelector('[selected]').value;
const moved = Number(params.get('moved'));
choose(match && Number.isSafeInteger(moved) && moved >= 0 ? moved : 0);
for (const node of document.querySelectorAll('.vt-controls, #vote-share')) node.hidden = false;
