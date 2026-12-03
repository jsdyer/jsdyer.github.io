import {loadLight} from '../api.js';
import {renderScene, setLit, colours} from '../scene.js?v=architecture';

const $ = id => document.getElementById(id);
const id = new URL(location.href).searchParams.get('id');

async function openLight() {
  if (!/^[a-f0-9]{32}$/.test(id || '')) {
    $('message').textContent = 'Use the complete link from the person who made this light.';
    return;
  }
  const design = await loadLight(id);
  const {name, keeper, times, lamp, scene, sky, tower, paint, extra, shape='classic', house='cottage'} = design;
  const svg = $('scene'), slider = $('position'), play = $('play');
  const total = times.reduce((a,b) => a+b, 0);
  const tint = colours[lamp];
  const intervals = times.map((t,i) => (t / 10) + ' s ' + (i % 2 ? 'dark' : 'lit')).join(', ');
  const pattern = 'The ' + lamp + ' light repeats every ' + total/10 + ' seconds. ' + intervals + '.';
  document.title = name + ' · CoolCode lighthouses';
  $('name').textContent = $('full-name').textContent = name;
  $('name').title = name;
  $('keeper').textContent = $('byline').textContent = keeper ? 'Keeper · ' + keeper : '';
  $('pattern').textContent = pattern;
  $('summary').textContent = pattern + ' For illustration only. Never use for navigation.';
  $('copy').href = '../?copy=' + id;
  renderScene(svg, design);
  svg.setAttribute('aria-label', 'Fictional ' + shape + ' lighthouse (' + tower + ', ' + paint + ' paint, ' +
    ({cottage:'separate cottage',attached:'attached home',none:'no house'})[house] + ') on the ' + scene +
    ' coast at ' + sky + (extra !== 'none' ? ' with a ' + extra : '') + '. ' + pattern);
  document.documentElement.style.setProperty('--lamp', tint);
  slider.max = total - 1;
  let end = 0;
  const stops = times.map((t,i) => {
    const from = end;
    end += t;
    return (i % 2 ? '#506d7c' : tint) + ' ' + 100*from/total + '% ' + 100*end/total + '%';
  });
  slider.style.setProperty('--bars', 'linear-gradient(to right,' + stops.join(',') + ')');

  let timer = null, start, last;
  function show(t) {
    let boundary = 0;
    const lit = times.findIndex(length => t < (boundary += length)) % 2 === 0;
    if (last !== lit) setLit(svg, lit);
    last = lit;
    slider.value = t;
    const state = (lit ? 'Lit' : 'Dark') + ' · ' + t/10 + ' s';
    slider.setAttribute('aria-valuetext', state + ' of ' + total/10 + ' s');
    $('state').textContent = state;
  }
  function pause() {
    clearTimeout(timer);
    timer = null;
    play.textContent = 'Play';
  }
  function tick() {
    const elapsed = performance.now() - start;
    show(Math.floor(elapsed/100) % total);
    timer = setTimeout(tick, 101 - elapsed%100);
  }
  play.onclick = () => {
    if (timer !== null) return pause();
    start = performance.now() - Number(slider.value)*100;
    play.textContent = 'Pause';
    tick();
  };
  slider.oninput = () => { pause(); show(Number(slider.value)); };
  $('details').onclick = () => { pause(); document.querySelector('dialog').showModal(); };
  document.addEventListener('visibilitychange', () => { if (document.hidden) pause(); });
  addEventListener('pagehide', pause);
  matchMedia('(prefers-reduced-motion: reduce)').addEventListener('change', pause);
  show(0);
  $('notice').hidden = true;
  $('card').hidden = false;
}

openLight().catch(() => {
  $('message').textContent = 'This lighthouse could not be opened. Check the link or try again later. Its keeper may have removed it.';
});
