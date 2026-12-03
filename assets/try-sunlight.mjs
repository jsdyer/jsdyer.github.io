// The page contains the reviewed monthly values. No network or audio work on load.
const room = document.querySelector('.sun-room');
const el = id => room.querySelector('#sun-' + id);
const selectors = [el('a'), el('b')];
const months = [...room.querySelectorAll('[data-sun-month]')];
const places = new Map([...room.querySelectorAll('[data-sun-city]')].map(node =>
  [node.dataset.sunCity, JSON.parse(node.dataset.values)]));
const hz = energy => 110 * 2 ** (energy / 2);
const period = .52; // seconds per note, always first city then second
const params = new URLSearchParams(location.search);
const incoming = ['first','second'].map(k => params.get(k));
if (incoming.every(slug => places.has(slug)) && incoming[0] !== incoming[1]) {
  selectors.forEach((select, i) => { select.value = incoming[i]; });
}
let cities = selectors.map(select => select.value);
let month = months[Number(params.get('month')) - 1] ? Number(params.get('month')) - 1 : 0;
let audio;
let active;
const name = i => selectors[i].selectedOptions[0].textContent;
const value = (i, m) => places.get(cities[i])[m];
const reading = (i, m) => name(i) + ' ' + value(i,m).toFixed(3) + ' kWh/m²/day · ' + hz(value(i,m)).toFixed(1) + '\u00a0Hz';

function selectMonth(m, playing = -1) {
  month = m;
  months.forEach((button, j) => {
    button.setAttribute('aria-pressed', String(j === month));
    button.querySelectorAll('i').forEach((bar, i) => bar.classList.toggle('sun-playing', j === m && i === playing));
  });
  el('month').textContent = months[m].dataset.name;
  el('first').textContent = reading(0, m);
  el('second').textContent = reading(1, m);
  const query = '?' + new URLSearchParams({first: cities[0], second: cities[1], month: m + 1});
  el('link').search = query;
  el('share').href = location.pathname + query;
}

function draw() {
  const gaps = months.map((_, m) => Math.abs(value(0,m) - value(1,m)));
  const closest = months[gaps.indexOf(Math.min(...gaps))].dataset.name;
  const widest = months[gaps.indexOf(Math.max(...gaps))].dataset.name;
  el('cue').textContent = 'Listen for ' + closest + ', when the pitches are closest. In ' + widest + ' the gap is widest.';
  months.forEach((button, m) => {
    button.disabled = false;
    button.setAttribute('aria-label', [button.dataset.name, reading(0, m), reading(1, m)].join(', '));
    button.querySelectorAll('i').forEach((bar, i) => {
      bar.style.height = (100 * value(i,m) / Number(room.dataset.top)) + '%';
    });
  });
  selectMonth(month);
}

function stop(message = '') {
  if (active) {
    cancelAnimationFrame(active.frame);
    for (const voice of active.voices) {
      voice.stop();
      voice.disconnect();
    }
    active = null;
    selectMonth(month);
  }
  el('play').textContent = 'Play year';
  el('month-play').textContent = 'Hear month';
  el('message').textContent = message;
}

async function play(year) {
  if (active) {
    const sameButton = active.year === year;
    stop();
    if (sameButton) return;
  }
  const run = {year, voices: []};
  active = run;
  (year ? el('play') : el('month-play')).textContent = 'Stop';
  try {
    audio ??= new (window.AudioContext || window.webkitAudioContext)();
    await audio.resume();
    if (active !== run) return;
    const start = audio.currentTime + .05;
    const first = year ? 0 : month;
    const count = year ? 24 : 2;
    el('message').textContent = 'Playing ' + (year ? 'January through December' : months[first].dataset.name)
      + '. ' + name(0) + ' first, then ' + name(1) + '.';
    // Schedule against the audio clock so slow rendering cannot distort the rhythm.
    for (let j = 0; j < count; j++) {
      const i = j % 2;
      const at = start + period * j;
      const voice = audio.createOscillator();
      const envelope = audio.createGain();
      voice.type = i ? 'triangle' : 'sine';
      voice.frequency.value = hz(value(i, first + Math.floor(j / 2)));
      envelope.gain.setValueAtTime(0, at);
      envelope.gain.linearRampToValueAtTime(.14, at + .024);
      envelope.gain.exponentialRampToValueAtTime(.0001, at + period);
      voice.connect(envelope).connect(audio.destination);
      voice.start(at);
      voice.stop(at + period);
      run.voices.push(voice);
    }
    let shown = -1;
    function mark() {
      if (active !== run) return;
      const j = Math.max(0, Math.floor((audio.currentTime - start) / period));
      if (j >= count) return stop('Finished. Choose another month or pair of cities.');
      if (j !== shown) {
        selectMonth(first + Math.floor(j / 2), j % 2);
        shown = j;
      }
      run.frame = requestAnimationFrame(mark);
    }
    mark();
  } catch {
    if (active === run) stop('Audio is unavailable here. Choose any month to compare its energy and pitch on the chart.');
  }
}

selectors.forEach((select, i) => select.addEventListener('change', () => {
  stop();
  const other = selectors[1-i];
  if (other.value === select.value) other.value = cities[i];
  cities = selectors.map(input => input.value);
  draw();
}));
months.forEach((button, i) => button.addEventListener('click', () => {
  stop();
  selectMonth(i);
}));
el('play').addEventListener('click', () => play(true));
el('month-play').addEventListener('click', () => play(false));
window.addEventListener('pagehide', () => {
  stop();
  if (audio) audio.close().catch(() => {});
  audio = undefined;
});
draw();
room.querySelectorAll('.sun-controls,.sun-readout,.sun-hint,#sun-share').forEach(node => { node.hidden = false; });
