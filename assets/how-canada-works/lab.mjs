import { energy, fridges, listing, flow, sale, trip } from './model.mjs';
import { fridge, fibre, replay, river, till } from './art.mjs';
const $ = (id) => document.getElementById(id),
  fmt = (v, d = 3) => v.toLocaleString('en-CA', { maximumFractionDigits: d }),
  money = (v) =>
    v.toLocaleString('en-CA', { style: 'currency', currency: 'CAD' });
const form = $('controls'),
  svg = $('scene'),
  kind = form.dataset.lesson;
const fields = [...form.querySelectorAll('select,input')];
let frame = 0,
  clock = null;
let updateCourse;
const modes = {
  applianceplate(v) {
    const m = energy(v),
      a = fridges[v.one],
      b = fridges[v.two];
    const note =
      m.annual > 0
        ? 'B saves ' +
          money(m.annual) +
          ' a year. ' +
          (v.premium
            ? 'Simple payback takes ' + fmt(m.payback, 2) + ' years.'
            : 'There is no premium to recover.')
        : m.annual < 0
          ? 'B costs ' + money(-m.annual) + ' more a year to run.'
          : 'Both have the same running cost at this rate.';
    $('sourceLinks').replaceChildren(
      ...[a, b].map(([name, k, l, id], i) => {
        const a = document.createElement('a');
        a.href = listing(id);
        a.textContent =
          (i ? 'B' : 'A') + ' · AEG ' + name + ' · NRCan listing ' + id;
        return a;
      }),
    );
    return [
      fridge(v),
      m.net === 0
        ? 'A and B cost the same'
        : (m.net > 0 ? 'B' : 'A') + ' saves ' + money(Math.abs(m.net)),
      note +
        ' The total includes B’s extra purchase cost over ' +
        v.years +
        (v.years === 1 ? ' year.' : ' years.'),
      'A averages ' +
        fmt((a[1] * 1000) / 8760, 1) +
        ' W and B averages ' +
        fmt((b[1] * 1000) / 8760, 1) +
        ' W. Spread each annual kWh figure over 8,760 hours. A running compressor can draw much more. The net saving from choosing B is (' +
        a[1] +
        ' − ' +
        b[1] +
        ') × ' +
        v.rate +
        '/100 × ' +
        v.years +
        ' − ' +
        v.premium +
        ' = ' +
        money(m.net) +
        '. A negative result favours A.',
    ];
  },
  fibrefloor(v) {
    clock = trip(v);
    const m = clock;
    return [
      fibre(v, m),
      fmt(m.total, 6) + ' ms round trip',
      fmt(2 * m.wire) +
        ' ms travelling through glass, ' +
        fmt(2 * m.send, 6) +
        ' ms putting bits on the links, ' +
        v.extra +
        ' ms of other delay. Even an unlimited link rate leaves ' +
        fmt(2 * m.wire + v.extra) +
        ' ms.',
      'One way takes ' +
        v.km +
        ' ÷ 200 = ' +
        fmt(m.wire) +
        ' ms of travel plus ' +
        v.bytes +
        ' × 8 ÷ (' +
        v.mb +
        ' × 1,000) = ' +
        fmt(m.send, 6) +
        ' ms to transmit. Double their sum and add the other delay once. The replay follows the last bit and groups other delays at the far end.',
    ];
  },
  riversection(v) {
    const m = flow(v),
      q = m.strips[1].q;
    updateCourse?.(m);
    return [
      river(v, m),
      fmt(m.total) + ' m³/s',
      fmt(1000 * m.total) +
        ' litres pass the section every second. The centre carries ' +
        fmt((q / m.total) * 100, 1) +
        '% of the flow through ' +
        fmt((100 * v.wide * v.deep) / m.area, 1) +
        '% of the area.',
      'Each outer strip contributes 5 × 0.5 × 0.4 = 1 m³/s. The middle contributes ' +
        v.wide +
        ' × ' +
        v.deep +
        ' × ' +
        v.speed +
        ' = ' +
        fmt(q) +
        ' m³/s. Across ' +
        fmt(m.area) +
        ' m², the area-weighted mean speed is ' +
        fmt(m.total / m.area) +
        ' m/s. Taking a simple average of the three speeds would give each strip equal weight.',
    ];
  },
  marginlab(v) {
    const m = sale(v);
    return [
      till(v, m),
      money(m.target) + ' target price',
      'For a ' +
        v.goal +
        '% gross margin at this cost, charge at least ' +
        money(m.target) +
        ' before tax. The current sale gives a ' +
        fmt(m.margin * 100, 2) +
        '% margin and a ' +
        fmt(m.markup * 100, 2) +
        '% markup.',
      'Gross profit = ' +
        money(v.price) +
        ' − ' +
        money(v.cost) +
        ' = ' +
        money(m.profit) +
        '. Divide by ' +
        money(v.price) +
        ' for margin, or by ' +
        money(v.cost) +
        ' for markup. Solve (price − cost) ÷ price = target to get price = cost ÷ (1 − target). Round up to the next cent when needed.',
    ];
  },
};
function stop() {
  cancelAnimationFrame(frame);
  frame = 0;
  if ($('play')) $('play').textContent = 'Play round trip';
}
const ticks = 10_000_000_000;
function seek() {
  const f = +$('progress').value / ticks;
  const status = replay(svg, clock, f);
  $('elapsed').textContent = fmt(f * clock.total, 8) + ' ms · ' + status;
  $('progress').setAttribute('aria-valuetext', $('elapsed').textContent);
}
function play() {
  if (frame) {
    stop();
    return;
  }
  const p = $('progress');
  if (+p.value === ticks) p.value = 0;
  const start = performance.now() - (10000 * Number(p.value)) / ticks;
  $('play').textContent = 'Pause';
  function tick(now) {
    p.value = ticks * Math.min(1, (now - start) / 10000);
    seek();
    if (+p.value >= ticks) stop();
    else frame = requestAnimationFrame(tick);
  }
  frame = requestAnimationFrame(tick);
}
if ($('play')) {
  $('play').onclick = play;
  // Make arrow keys useful even though a very short transmission needs fine time resolution.
  $('progress').onkeydown = (e) => {
    const step = { ArrowRight: 1, ArrowUp: 1, ArrowLeft: -1, ArrowDown: -1 }[
      e.key
    ];
    if (!step) return;
    e.preventDefault();
    stop();
    e.target.value = Number(e.target.value) + (step * ticks) / 100;
    seek();
  };
  $('progress').oninput = () => {
    stop();
    seek();
  };
  $('step').onclick = () => {
    stop();
    const p = $('progress');
    const stops = [0];
    for (const d of clock.stages) stops.push(stops.at(-1) + d);
    p.value =
      stops
        .map((t) =>
          Math.min(
            ticks,
            Math.ceil((ticks * t) / clock.total) + (t > 0 ? 1 : 0),
          ),
        )
        .find((x) => x > +p.value) ?? 0;
    seek();
  };
}
for (const id of ['one', 'two'])
  if ($(id))
    fridges.forEach(([name, k, l], i) =>
      $(id).add(
        new Option(
          'AEG ' + name + ' · ' + l + ' L',
          i,
          i === (id === 'two' ? 1 : 0),
          i === (id === 'two' ? 1 : 0),
        ),
      ),
    );
function draw() {
  stop();
  $('feedback').textContent = '';
  const valid = form.checkValidity();
  $('share').disabled = !valid;
  $('result').textContent = '';
  $('math').textContent = '';
  svg.replaceChildren();
  if (!valid) {
    if ($('sourceLinks')) $('sourceLinks').replaceChildren();
    $('result').textContent =
      'Enter a value in the range shown, with at most two decimal places for dollars.';
    return;
  }
  const values = {};
  for (const f of fields) {
    values[f.id] = +f.value;
    if ($(f.id + 'Value'))
      $(f.id + 'Value').textContent = fmt(+f.value) + ' ' + f.dataset.unit;
  }
  const [art, headline, detail, math] = modes[kind](values);
  svg.innerHTML = art;
  const title = document.createElement('strong');
  title.textContent = headline;
  $('result').replaceChildren(title, detail);
  $('math').textContent = math;
  if (clock) seek();
}
function restore() {
  form.reset();
  const params = new URLSearchParams(location.hash.slice(1));
  for (const f of fields) {
    const v = params.get(f.id);
    if (!v || !Number.isFinite(+v)) continue;
    const old = f.value;
    f.value = v;
    if (!f.value || !f.checkValidity()) f.value = old;
  }
  if ($('progress')) $('progress').value = ticks * 0.225;
  draw();
}
form.oninput = draw;
form.onsubmit = (e) => e.preventDefault();
$('reset').onclick = () => {
  history.replaceState(null, '', location.pathname + location.search);
  restore();
};
$('share').onclick = async () => {
  const params = new URLSearchParams(fields.map((f) => [f.id, f.value]));
  history.replaceState(null, '', '#' + params);
  try {
    await navigator.clipboard.writeText(location.href);
    $('feedback').textContent = 'Link copied with these inputs.';
  } catch {
    $('feedback').textContent =
      'Copy the address in your browser to share these inputs.';
  }
};
addEventListener('hashchange', restore);
restore();

if (kind === 'riversection' && $('float-course')) {
  import('./drift.mjs').then(({floatCourse}) => {
    updateCourse = floatCourse($('float-course'));
    draw();
  }).catch(() => { $('float-course').hidden = true; });
}
