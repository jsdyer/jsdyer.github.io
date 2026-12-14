const el = id => document.getElementById('xp-' + id);
const orbit = JSON.parse(el('orbit').textContent);
const lenses = [...el('lenses').querySelectorAll('button')];
const seconds = el('seconds'), timing = el('offset');
const reduced = matchMedia('(prefers-reduced-motion: reduce)');
const earned = new Set();
let lens = 85, animation, recent = [];
const showTime = offset => new Date(Date.parse(orbit.centre) + offset * 1000).toISOString().slice(11, 23);
const offsetText = n => n ? Math.abs(n) + ' s ' + (n < 0 ? 'early' : 'late') : 'Centred';

function frame(mm, duration, offset) {
  const start = offset - duration / 2;
  const from = (orbit.samples.length - 1) / 2 + start / orbit.step;
  const points = orbit.samples.slice(from, from + duration / orbit.step + 1)
    .map(([x,y]) => [450 + mm * 25 * x, 300 - mm * 25 * y]);
  // For this fixed pass y increases throughout. The short sensor edge is the
  // limiting one at every sample. See the pinned projection's regression tests.
  const first = points[0][1], last = points.at(-1)[1];
  const portion = Math.max(0, Math.min(600, last) - Math.max(0, first)) / 600;
  const cropped = points.some(([x,y]) => x <= 0 || x >= 900 || y <= 0 || y >= 600);
  const win = !cropped && portion >= .8;
  const size = Math.floor(portion * 1000) / 10 + '%';
  const label = !portion ? 'Out of frame' : cropped ? 'Clipped' : win ? 'Target reached' : 'Both ends in view';
  let advice;
  if (cropped) {
    if (last <= 0) advice = 'The shutter closed before the ISS entered. Shift the timing later.';
    else if (first >= 600) advice = 'The ISS has already crossed the picture. Shift the timing earlier.';
    else if (first <= 0 && last >= 600) advice = 'The trail crosses both edges. Shorten the exposure or switch to a wider lens.';
    else if (first <= 0) advice = 'The ISS starts above the picture. Try opening later or shortening the exposure.';
    else advice = 'The ISS ends below the picture. Try opening earlier or shortening the exposure.';
  } else if (win) {
    advice = 'The full trail fits. ' + (earned.size === lenses.length || (earned.size === lenses.length-1 && !earned.has(mm))
      ? 'You caught it with all six lenses!' : 'Try the same timing with another lens.');
  } else advice = 'Lengthen the exposure or select a longer lens to fill more of the picture.';
  return {mm,duration,offset,start,points,win,label,size,advice};
}

function paint(points) {
  const poly = points.map(([x,y]) => x.toFixed(2) + ',' + y.toFixed(2)).join(' ');
  for (const part of ['light','aura']) el(part).setAttribute('points',poly);
}
function setup(f) {
  cancelAnimationFrame(animation);
  lens = f.mm;
  seconds.value = f.duration;
  timing.value = f.offset;
  for (const btn of lenses) btn.setAttribute('aria-pressed', +btn.dataset.mm === lens);
  el('length').textContent = seconds.value + ' s';
  el('timing').textContent = offsetText(f.offset);
  timing.setAttribute('aria-valuetext', offsetText(f.offset));
  seconds.setAttribute('aria-valuetext', seconds.value + ' seconds');
  el('readout').textContent = lens + ' mm · ' + f.duration + ' s';
  el('window').textContent = 'Opens at ' + showTime(f.start) + ' UTC';
  el('stars').setAttribute('transform','translate(450 300) scale(' + Math.sqrt(lens/50) + ') translate(-450 -300)');
}
function review(f) {
  paint(f.points);
  el('guide').setAttribute('hidden','');
  el('mode').textContent = 'Simulated shot';
  el('info').textContent = f.label + ' · ' + f.size + ' of the height';
  el('verdict').textContent = f.advice;
  el('score').textContent = earned.size + ' of ' + lenses.length + ' lenses';
  for (const btn of lenses) {
    const done = earned.has(+btn.dataset.mm);
    btn.classList.toggle('xp-earned',done);
    btn.setAttribute('aria-label', btn.dataset.mm + ' mm' + (done ? ', target reached' : ''));
  }
}
function remember(f) {
  recent = [f,...recent.filter(old => old.mm !== f.mm || old.duration !== f.duration || old.offset !== f.offset)].slice(0,4);
  el('film').hidden = recent.length < 2;
  el('strip').replaceChildren(...recent.map(pic => {
    const btn = document.createElement('button');
    btn.type = 'button';
    const svg = document.createElementNS('http://www.w3.org/2000/svg','svg');
    svg.setAttribute('viewBox','0 0 900 600');
    svg.setAttribute('aria-hidden','true');
    const path = el('light').cloneNode();
    path.removeAttribute('id');
    path.setAttribute('stroke-width','14');
    path.setAttribute('points',pic.points.map(p => p.join(',')).join(' '));
    svg.append(path);
    btn.append(svg);
    for (const caption of [pic.mm + ' mm · ' + pic.duration + ' s', offsetText(pic.offset), pic.label + ' · ' + pic.size]) {
      const line=document.createElement('span');
      line.textContent=caption;
      btn.append(line);
    }
    btn.onclick=() => {
      const shot=frame(pic.mm,pic.duration,pic.offset);
      setup(shot);
      review(shot);
      el('snap').focus({preventScroll:true});
      el('camera').scrollIntoView({block:'nearest'});
    };
    return btn;
  }));
}

function current() { return frame(lens, +seconds.value, +timing.value); }
function compose() {
  setup(current());
  paint([]);
  el('mode').textContent='Viewfinder';
  el('guide').removeAttribute('hidden');
  el('info').textContent='Ready · The ISS travels from top right to bottom left.';
  el('verdict').textContent='Open the shutter to see how much of the trail fits.';
}
function shoot() {
  const f=current();
  if (el('camera').getBoundingClientRect().top < 0) el('camera').scrollIntoView({block:'start'});
  function finish() {
    if (f.win) earned.add(f.mm);
    review(f);
    remember(f);
  }
  if (reduced.matches) return finish();
  cancelAnimationFrame(animation);
  el('mode').textContent='Replay';
  el('info').textContent='Shutter open · simulation';
  el('verdict').textContent='';
  el('guide').removeAttribute('hidden');
  const start = performance.now();
  function advance(now) {
    const elapsed=Math.max(0,now-start)/1350;
    if (elapsed >= 1) return finish();
    const index=elapsed*(f.points.length-1), i=Math.floor(index);
    const head=f.points[i].map((v,j) => v+(f.points[i+1][j]-v)*(index-i));
    paint([...f.points.slice(0,i+1),head]);
    animation=requestAnimationFrame(advance);
  }
  advance(start);
}
function reset() {
  earned.clear();
  recent=[];
  const start=frame(85,10,0);
  setup(start);
  review(start);
  remember(start);
}
for (const btn of lenses) btn.onclick = () => {lens=+btn.dataset.mm; compose();};
seconds.oninput=timing.oninput=compose;
el('reset').onclick=reset;
el('snap').onclick=shoot;
reset();
el('controls').hidden=false;
