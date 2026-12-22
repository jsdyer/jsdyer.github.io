(() => {
  const el = id => document.getElementById('rl-' + id);
  const frames = el('frames'), watts = el('watts');
  const number = n => n.toLocaleString('en-CA',{maximumFractionDigits:2});
  function show() {
    const n = frames.valueAsNumber, w = watts.valueAsNumber;
    const a = 12*n*80, b = 8*n*w;
    for (const [key,energy,seconds] of [['a',a,12],['b',b,8]]) {
      el(key).textContent = number(energy/3600) + ' Wh';
      el('time-'+key).textContent = seconds*n/60 + ' min';
      el('bar-'+key).style.width = 100*energy/Math.max(a,b) + '%';
    }
    el('power').textContent = el('watt-label').textContent = w + ' W';
    el('count').textContent = n;
    watts.setAttribute('aria-valuetext', w + ' watts');
    const comparison = a === b ? 'the same amount of' :
      number(Math.abs(b-a)*100/a) + (b > a ? '% more' : '% less');
    el('result').textContent = 'B finishes ' + n/15 + ' min sooner and uses ' + comparison + ' energy.';
  }
  el('controls').hidden = false;
  el('controls').addEventListener('input',show);
  el('tie').onclick = () => { watts.value = 12*80/8; show(); };
  el('reset').onclick = () => { watts.value = watts.defaultValue; frames.value = frames.defaultValue; show(); };
  show();
})();
