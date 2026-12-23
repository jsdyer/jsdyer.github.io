(() => {
  const panel = document.getElementById('dd-archiveweight');
  const find = selector => panel.querySelector(selector);
  const {responseFormats: count, responseBlockBytesByFormat: bytes} =
    JSON.parse(find('script[type="application/json"]').textContent);
  const total = Object.values(count).reduce((sum, n) => sum + n, 0);
  const format = find('#aw-format');
  const buttons = panel.querySelectorAll('[data-measure]');
  const number = n => Math.round(n).toLocaleString('en-CA');
  let measure = 'count';

  function draw() {
    const key = format.value;
    const label = format.selectedOptions[0].textContent;
    const name = ['css','javascript','pdf'].includes(key) ? label : label.toLowerCase();
    const value = k => measure === 'count' ? count[k] :
      measure === 'bytes' ? bytes[k] : bytes[k] / count[k];
    const html = value('html'), other = value(key);
    const maximum = Math.max(html, other);
    const unit = measure === 'count' ? '' : ' B';
    find('#aw-reference').textContent = number(html) + unit;
    find('#aw-selected').textContent = number(other) + unit;
    find('#aw-html').style.transform = 'scaleX(' + html / maximum + ')';
    find('#aw-other').style.transform = 'scaleX(' + other / maximum + ')';
    for (const button of buttons) button.setAttribute('aria-pressed', button.dataset.measure === measure);
    const [larger, smaller] = other > html ? [name,'HTML'] : ['HTML',name];
    const ratio = (maximum / Math.min(html, other)).toLocaleString('en-CA',{maximumFractionDigits:1});
    let message;
    if (measure === 'count') {
      message = label + ' accounted for ' + number(count[key]) + ' of the ' +
        number(total) + ' responses (' + (100 * count[key] / total).toFixed(2) + '%).';
    } else if (measure === 'bytes') {
      const extra = (100 * (other / html - 1)).toFixed(1);
      message = other > html ?
        'The ' + number(count[key]) + ' ' + name + ' responses contain ' + extra +
          '% more bytes than all ' + number(count.html) + ' HTML responses combined.' :
        'HTML responses contain about ' + ratio + ' times as many bytes as ' + name + ' responses combined.';
    } else {
      message = 'On average, ' + larger + ' responses contain about ' + ratio +
        ' times as many bytes as ' + smaller + ' responses.';
    }
    find('#aw-summary').textContent = message;
  }
  for (const button of buttons) {
    button.disabled = false;
    button.onclick = () => { measure = button.dataset.measure; draw(); };
  }
  format.onchange = draw;
  format.disabled = false;
  find('.aw-controls').hidden = false;
  draw();
})();
