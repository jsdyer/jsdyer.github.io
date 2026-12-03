(() => {
  const $ = id => document.getElementById(id);
  const station = $('station'), slider = $('phase'), play = $('play');
  const source = document.querySelector('dialog');
  let times, period, frame = null, start;

  function show(seconds) {
    let end = 0;
    const lit = times.findIndex(length => seconds < (end += length)) % 2 === 0 || seconds >= period;
    const state = lit ? 'Lit' : 'Dark';
    const value = Number(seconds.toFixed(2));
    slider.value = value;
    slider.setAttribute('aria-valuetext', value + ' seconds, ' + state);
    $('clock').textContent = state + ' · ' + value + ' s';
    $('lamp').style.visibility = lit ? 'visible' : 'hidden';
  }

  function pause() {
    if (frame !== null) cancelAnimationFrame(frame);
    frame = null;
    play.textContent = 'Play';
  }

  function tick(now) {
    show(Math.max(0, (now - start) / 1000) % period);
    frame = requestAnimationFrame(tick);
  }

  function choose() {
    pause();
    const item = station.selectedOptions[0];
    const {colour, tint, table, edition} = item.dataset;
    const number = item.value.split('-')[1];
    times = item.dataset.times.split(',').map(Number);
    period = times.reduce((a,b) => a+b, 0);
    slider.max = period;
    document.documentElement.style.setProperty('--light', tint);
    let elapsed = 0;
    const spans = times.map((length, index) => {
      const from = 100 * elapsed / period;
      elapsed += length;
      return (index % 2 ? '#465c72' : tint) + ' ' + from + '% ' + (100 * elapsed / period) + '%';
    });
    slider.parentElement.style.setProperty('--bars', 'linear-gradient(to right,' + spans.join(',') + ')');
    $('colour').textContent = colour + ' · ' + period + ' s cycle';
    $('record').href = 'https://coolcode.ca/lightkeeper/records/' + item.value + '/';
    $('name').textContent = item.textContent;
    $('pattern').textContent = colour + ' · ' + times.map((n,i) => n + (i % 2 ? ' s dark' : ' s lit')).join(', ') +
      '. Repeats every ' + period + ' s.';
    $('official').href = 'https://notmar.gc.ca/publications/list-lights/' + table + '-en.php';
    $('official').textContent = 'Coast Guard · LL ' + number + ' · ' + edition + '';
    show(0);
  }

  const initial = Array.from(station.options).find(o => o.value === location.hash.slice(1));
  if (initial) station.value = initial.value;
  choose();
  station.disabled = slider.disabled = play.disabled = false;
  $('proof').hidden = false;
  station.addEventListener('change', choose);
  slider.addEventListener('input', () => { pause(); show(Number(slider.value)); });
  // Still by default for everyone. Only a deliberate Play starts the simulation.
  play.addEventListener('click', () => {
    if (frame !== null) return pause();
    start = performance.now() - Number(slider.value) * 1000;
    play.textContent = 'Pause';
    frame = requestAnimationFrame(tick);
  });
  $('proof').addEventListener('click', () => { pause(); source.showModal(); source.scrollTop = 0; });
  document.addEventListener('visibilitychange', () => { if (document.hidden) pause(); });
  matchMedia('(prefers-reduced-motion: reduce)').addEventListener('change', pause);
})();
