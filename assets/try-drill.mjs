// The feet on the original logs are authoritative, including exact boundaries.
const get = id => document.getElementById('dr-' + id);
const {cards, wells, limit} = JSON.parse(get('logs').textContent);
const slider = get('depth');
const game = document.querySelector('.dr-game');
const tracks = game.querySelectorAll('.dr-track');
const collected = new Map();
let index = 0, deepest = 0;
function make(type, text = '') {
  const node = document.createElement(type);
  node.textContent = text;
  return node;
}
function texture(name) {
  const material = name.toLowerCase();
  const colour = ['red','white','blue','brown','gray','grey'].find(c => material.includes(c));
  const kind = ['granite','slate','till','gravel','sand','silt','clay'].find(k => material.includes(k)) || 'soil';
  return 'dr-stone dr-' + kind + (colour ? ' dr-' + colour : '');
}
function choose(i) {
  index = i;
  deepest = 0;
  const {tags,targets} = cards[index];
  get('number').textContent = 'Card ' + (i+1) + ' · Find both at one depth';
  get('wanted').replaceChildren();
  get('now').replaceChildren();
  tags.forEach((tag, n) => {
    const well = wells[tag];
    const goal = make('div');
    goal.append(make('small', well.place + ', ' + well.province), make('strong', targets[n].toLowerCase()));
    get('wanted').append(goal);
    const reading = make('div');
    reading.append(make('small',well.province + ' · ' + tag),make('strong'));
    get('now').append(reading);
    const core = tracks[n].querySelector('.dr-core');
    core.replaceChildren();
    for (const [start, end, name] of well.layers) {
      const stripe = make('i');
      stripe.className = texture(name);
      stripe.style.height = (Math.min(end,limit) - start) * 100/limit + '%';
      core.append(stripe);
    }
  });
  slider.value = collected.get(index) ?? 0;
  updateTray();
  move();
}
function move() {
  const depth = Number(slider.value);
  const {tags,targets} = cards[index];
  deepest = Math.max(depth, deepest);
  game.style.setProperty('--bit', depth * 100/limit + '%');
  game.style.setProperty('--cut', 100 - deepest * 100/limit + '%');
  const metres = (depth * .3048).toFixed(2);
  get('read').textContent = depth + ' ft · ' + metres + ' m';
  let matches = 0;
  for (const [n, tag] of tags.entries()) {
    const row = wells[tag].layers.find(([a, b]) => a <= depth && depth < b);
    const hit = targets[n] === row[2];
    if (hit) matches++;
    const cell = get('now').children[n];
    cell.classList.toggle('dr-hit',hit);
    cell.querySelector('strong').textContent = (hit ? '✓ ' : '') + row[2].toLowerCase();
  }
  const materials = Array.from(get('now').children, cell => [cell.firstChild.textContent, cell.lastChild.textContent.replace('✓', 'match')].join(' '));
  slider.setAttribute('aria-valuetext', [depth + ' feet', metres + ' metres', ...materials].join(', '));
  const href = new URL('/welllayers/', location.origin);
  href.search = new URLSearchParams({left:'BC-'+tags[0], right:'NS-'+tags[1], units:'ft', depth});
  href.hash = 'depth-probe';
  get('check').href = href.href;
  get('check').textContent = 'Check both logs at ' + depth + ' ft in Well Layers';
  let advice = ['Slide to lower both drills. Stop when both materials match.',
    'One match. Try a different depth in this layer.',
    'Both match! Take a sample to fill your tray.'][matches];
  if (collected.has(index)) {
    advice = 'Collected at ' + collected.get(index) + ' ft. ' +
      (collected.size === cards.length ? 'Your tray is full! Revisit any sample.' : 'Try another card.');
  }
  get('message').textContent = advice;
  get('collect').textContent = collected.has(index) ? (collected.size === cards.length ? 'Play again' : 'Next card →') : 'Take sample';
}
function updateTray() {
  get('count').textContent = collected.size + ' of ' + cards.length + ' collected';
  Array.from(get('slots').children).forEach((slot, i) => {
    slot.setAttribute('aria-pressed', String(i === index));
    slot.setAttribute('aria-label','Card ' + (i+1) + (collected.has(i) ? ', collected at ' + collected.get(i) + ' feet' : ', empty'));
    slot.replaceChildren(make('b', (collected.has(i) ? '✓ ' : '') + (i+1)));
    if (collected.has(i)) {
      for (const target of cards[i].targets) {
        const sample = make('i');
        sample.className = texture(target);
        slot.append(sample);
      }
    }
  });
}
function reset() {
  collected.clear();
  choose(0);
}
function hint() {
  const {start,end} = cards[index];
  const d = Number(slider.value);
  get('message').textContent = d < start ? 'Go deeper. The overlap starts below you.' :
    d >= end ? 'Raise the drills. The overlap is above you.' :
    'You found both materials. They overlap from ' + start + ' ft to just under ' + end + ' ft.';
}
get('collect').onclick = () => {
  if (collected.size === cards.length) return reset();
  if (collected.has(index)) {
    let next = index;
    do { next = (next+1) % cards.length; } while (collected.has(next));
    return choose(next);
  }
  const d = Number(slider.value);
  const {start,end} = cards[index];
  if (d < start || d >= end) return hint();
  collected.set(index,d);
  updateTray();
  move();
  get('message').textContent = (collected.size === cards.length ? 'Full tray! ' : 'Sample saved. ') +
    'Both match from ' + start + ' ft to just under ' + end + ' ft.';
};
get('hint').onclick = hint;
get('reset').onclick = reset;
slider.oninput = move;
get('less').onclick = () => { slider.stepDown(); move(); };
get('more').onclick = () => { slider.stepUp(); move(); };
cards.forEach((card,i) => {
  const slot = make('button');
  slot.onclick = () => choose(i);
  get('slots').append(slot);
});
choose(0);
game.hidden = false;
