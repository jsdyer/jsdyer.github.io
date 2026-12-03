import {renderScene, setLit, colours} from './scene.js?v=architecture';

const $ = id => document.getElementById(id);
const art = $('scene-art'), phase = $('phase'), steps = $('steps');
const shapes = [...document.querySelectorAll('input[name=shape]')];
const styles = {
  'west-point': {shape:'square',house:'cottage',tower:'bands',paint:'black'},
  blockhouse: {shape:'square',house:'attached',tower:'plain',paint:'red'},
  'point-prim': {shape:'round',house:'none',tower:'plain',paint:'red'},
  'east-point': {shape:'octagonal',house:'none',tower:'plain',paint:'red'}
};
const fields = ['house','scene','sky','tower','paint','lamp','extra'];
const choices = Object.fromEntries(fields.map(k => [k, [...$(k).options].map(o => o.value)]));
const presets = {
  single:[10,40], double:[6,7,6,31], triple:[5,6,5,6,5,33],
  long:[25,8,6,31], equal:[20,20]
};
const initial = {
  name:'Little Gull Point', keeper:'', scene:'atlantic', sky:'sunset',
  tower:'stripe', paint:'red', lamp:'warm', extra:'sailboat', times:presets.double
};
const label = k => $(k).selectedOptions[0].textContent;
const looks = () => ({shape:shapes.find(r => r.checked).value, ...Object.fromEntries(fields.map(k => [k,$(k).value]))});
const seconds = tenths => String(tenths / 10);
const equal = (a,b) => a.length === b.length && a.every((v,i) => v === b[i]);
const isTime = v => Number.isInteger(v) && v >= 5 && v <= 100;
const validTimes = a => Array.isArray(a) && a.length >= 2 && a.length <= 12 &&
  a.length % 2 === 0 && a.every(isTime);
const validName = (s,n) => typeof s === 'string' && [...s.trim().normalize('NFC')].length <= n &&
  !/[<>\p{Cc}\p{Cs}\p{Bidi_Control}\p{Zl}\p{Zp}]/u.test(s);
const valid = d => d && validName(d.name,48) && !!d.name.trim() &&
  validName(d.keeper,32) && shapes.some(r => r.value === d.shape) && fields.every(k => choices[k].includes(d[k])) && validTimes(d.times);
const values = () => [...steps.querySelectorAll('input')].map(input => input.valueAsNumber * 10);
let times = [], total = 0, elapsed = 0, lit, frame = null, start = 0;

export function getDesign() {
  const design = {...looks(), name:$('name').value.trim(), keeper:$('keeper').value.trim(), times:values()};
  if (!valid(design)) return null;
  design.name = design.name.normalize('NFC');
  design.keeper = design.keeper.normalize('NFC');
  return design;
}

function updateCaption() {
  const name = $('name').value.trim(), keeper = $('keeper').value.trim();
  $('beacon-title').textContent = name || 'Unnamed light';
  $('byline').textContent = keeper ? 'Kept by ' + keeper : '';
  const nameOK = name && validName(name,48), keeperOK = validName(keeper,32);
  $('name').setAttribute('aria-invalid',String(!nameOK));
  $('keeper').setAttribute('aria-invalid',String(!keeperOK));
  $('name-error').textContent = !name ? 'Give your light a name before saving.' :
    nameOK && keeperOK ? '' : 'Use up to 48 characters for the light and 32 for the keeper. Leave out angle brackets and control characters.';
}

function paintScene() {
  const appearance = looks();
  renderScene(art, appearance);
  for (const radio of shapes) {
    const icon = radio.nextElementSibling;
    renderScene(icon, {...appearance, shape:radio.value, house:'none', extra:'none'});
    setLit(icon,false);
    icon.setAttribute('viewBox','54 26 240 240');
  }
  const extra = $('extra').value === 'none' ? 'open water' : 'a ' + label('extra').toLowerCase();
  art.setAttribute('aria-label', label('scene') + ' coast at ' + label('sky').toLowerCase() +
    ' with ' + extra + '. ' + appearance.shape + ' tower, ' +
    label('tower').toLowerCase() + ', ' + label('paint').toLowerCase() + ' paint. ' + label('house') +
    '. ' + label('lamp') + ' lamp.');
  lit = undefined;
}

function show(tenths) {
  elapsed = tenths;
  let boundary = 0;
  const part = times.findIndex(length => elapsed < (boundary += length));
  const on = part < 0 || part % 2 === 0;
  if (lit !== on) {
    lit = on;
    setLit(art,on);
    $('state').textContent = on ? 'Lit' : 'Dark';
  }
  const clock = (elapsed / 10).toFixed(2);
  phase.value = clock;
  phase.setAttribute('aria-valuetext', clock + ' seconds, ' + (on ? 'lit' : 'dark'));
  $('clock').textContent = clock + ' / ' + seconds(total) + ' s';
}

function pause() {
  if (frame !== null) cancelAnimationFrame(frame);
  frame = null;
  $('play').textContent = 'Play';
}

function tick(now) {
  show(Math.max(0, now-start) / 100 % total);
  frame = requestAnimationFrame(tick);
}

function updateRhythm() {
  pause();
  const next = values();
  const ready = validTimes(next);
  for (const input of steps.querySelectorAll('input')) {
    input.setAttribute('aria-invalid', String(!isTime(input.valueAsNumber * 10)));
  }
  $('timing-error').textContent = ready ? '' : 'Enter a time from 0.5 to 10 seconds in each box to preview and save.';
  $('preset').value = Object.keys(presets).find(k => equal(next,presets[k])) || 'custom';
  $('play').disabled = phase.disabled = !ready;
  $('add').disabled = next.length >= 12 || !ready;
  if (ready) times = next;
  total = times.reduce((a,b) => a+b,0);
  phase.max = seconds(total);
  const colour = colours[$('lamp').value];
  let end = 0;
  const stops = times.map((length,i) => {
    const from = 100 * end / total;
    end += length;
    return (i % 2 ? '#30475b' : colour) + ' ' + from + '% ' + 100*end/total + '%';
  });
  phase.style.setProperty('--bars','linear-gradient(to right,' + stops.join(',') + ')');
  $('summary').textContent = ready ? label('lamp') + ' · ' + times.length/2 +
    (times.length === 2 ? ' flash' : ' flashes') + ' every ' + seconds(total) + ' s' : 'Timing incomplete';
  $('pattern-text').textContent = ready ? times.map((n,i) =>
    seconds(n) + (i % 2 ? ' s dark' : ' s lit')).join(' · ') : 'The strip shows the last complete rhythm.';
  show(0);
}

function buildSteps(raw) {
  const rows = [];
  for (let i=0; i<raw.length; i+=2) {
    const row = document.createElement('div');
    row.className = 'beacon-step';
    const number = document.createElement('span');
    number.textContent = String(i/2 + 1).padStart(2,'0');
    row.append(number);
    for (let j=0; j<2; j++) {
      const input = document.createElement('input');
      input.type = 'number';
      input.inputMode = 'decimal';
      input.min = '0.5';
      input.max = '10';
      input.step = '0.1';
      input.required = true;
      input.value = raw[i+j];
      input.setAttribute('aria-label','Flash ' + (i/2+1) + (j ? ' dark seconds' : ' lit seconds'));
      input.setAttribute('aria-describedby','units timing-error');
      row.append(input);
    }
    const remove = document.createElement('button');
    remove.type = 'button';
    remove.textContent = '×';
    remove.title = 'Remove flash ' + (i/2+1);
    remove.setAttribute('aria-label',remove.title);
    remove.disabled = raw.length === 2;
    remove.onclick = () => {
      const keep = [...steps.querySelectorAll('input')].map(input => input.value);
      keep.splice(i,2);
      buildSteps(keep);
      updateRhythm();
      steps.querySelectorAll('input')[Math.min(i,keep.length-2)].focus();
      changed();
    };
    row.append(remove);
    rows.push(row);
  }
  steps.replaceChildren(...rows);
}

export function setDesign(input) {
  const design = {keeper:'',shape:'classic',house:'cottage', ...input};
  if (!valid(design)) throw new TypeError('This lighthouse design is incomplete.');
  shapes.find(r => r.value === design.shape).checked = true;
  for (const key of ['name','keeper',...fields]) $(key).value = design[key];
  buildSteps(design.times.map(seconds));
  paintScene();
  updateCaption();
  updateRhythm();
}

function changed() {
  document.dispatchEvent(new Event('designchange'));
}

for (const key of ['name','keeper']) $(key).addEventListener('input', () => {
  updateCaption();
  changed();
});

for (const radio of shapes) radio.addEventListener('change', () => {
  paintScene();
  show(elapsed);
  changed();
});
for (const button of document.querySelectorAll('[data-style]')) {
  button.addEventListener('click', () => {
    const {shape, ...finish} = styles[button.dataset.style];
    shapes.find(r => r.value === shape).checked = true;
    for (const [key,value] of Object.entries(finish)) $(key).value = value;
    paintScene();
    show(elapsed);
    changed();
    if (matchMedia('(max-width:860px)').matches) $('preview').focus();
  });
}
for (const key of fields) $(key).addEventListener('change', () => {
  paintScene();
  if (key === 'lamp') updateRhythm();
  else show(elapsed);
  changed();
});

steps.addEventListener('input', () => {
  updateRhythm();
  changed();
});
$('preset').onchange = () => {
  const preset = presets[$('preset').value];
  if (!preset) return;
  buildSteps(preset.map(seconds));
  updateRhythm();
  changed();
};
$('add').onclick = () => {
  const next = [...values(),5,20];
  if (!validTimes(next)) return;
  buildSteps(next.map(seconds));
  updateRhythm();
  steps.querySelectorAll('input')[next.length-2].focus();
  changed();
};
phase.oninput = () => {
  pause();
  show(phase.valueAsNumber*10);
};
$('play').onclick = () => {
  if (frame !== null) return pause();
  start = performance.now() - elapsed*100;
  $('play').textContent = 'Pause';
  frame = requestAnimationFrame(tick);
};
document.addEventListener('visibilitychange', () => { if (document.hidden) pause(); });
window.addEventListener('pagehide',pause);
window.addEventListener('beforeprint', () => { pause(); show(0); });

const query = new URL(location.href).searchParams;
const style = query.get('style');
const example = !query.has('copy') && Object.hasOwn(styles,style);
setDesign(example ? {...initial,...styles[style]} : initial);
if (example) document.querySelector('.island-ideas').open = true;
$('editor').hidden = false;
