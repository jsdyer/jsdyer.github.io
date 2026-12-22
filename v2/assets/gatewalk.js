(() => {
  const el = id => document.getElementById('gw-' + id);
  const wait = el('wait'), checked = el('check');
  const pad = n => String(n).padStart(2,'0');
  function draw() {
    const bag = checked.checked ? 20 : 0;
    const queue = wait.valueAsNumber, limit = 85 - bag - 10 - 15;
    const left = limit - queue, at = 580 - left;
    el('at').textContent = pad(Math.floor(at/60)) + ':' + pad(at%60);
    el('bag').style.width = bag / 120 * 100 + '%';
    el('line').style.width = queue / 120 * 100 + '%';
    el('value').textContent = queue + ' min';
    wait.setAttribute('aria-valuetext',queue + ' min');
    el('delay').disabled = queue + 15 > Number(wait.max);
    el('result').textContent = left < 0 ? -left + ' min past the gate deadline.' :
        left === 0 ? 'Right at the deadline. No time to spare.' :
        left + ' min to spare. ' + (left >= 15 ? 'You keep your 15-minute reserve.' :
          'You’ve used ' + (15-left) + ' min of your reserve.');
    el('limit').textContent = (bag ? 'Allow 20 minutes for bag drop, 10 for screening' : 'Allow 10 minutes for screening') +
      ' and 15 for the walk. That leaves ' + limit + ' minutes for the line, or ' + (limit-15) + ' with a 15-minute reserve.';
  }
  el('controls').hidden = false;
  el('controls').addEventListener('input',draw);
  el('delay').onclick = () => { wait.stepUp(15); draw(); };
  el('reset').onclick = () => { wait.value = wait.defaultValue; checked.checked = true; draw(); };
  draw();
})();
