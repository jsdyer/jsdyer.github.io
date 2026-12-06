// Use DFO's published NED2017020 set 116, species 4511, at full precision.
// The article explains the constant catch rate assumption and its limits.
(() => {
  const panel = document.querySelector('#tow-demo');
  const input = panel.querySelector('#miles');
  const output = panel.querySelector('#estimate');
  const format = new Intl.NumberFormat('en-CA', {maximumFractionDigits: 3});
  function show() {
    const miles = input.valueAsNumber;
    const ratio = miles / 1.75;
    const distance = miles.toFixed(2) + ' nautical miles';
    input.setAttribute('aria-valuetext', distance);
    output.value = distance + ' · ' + format.format(8821.7213115 * ratio) +
      ' squid · ' + format.format(1009.6352459 * ratio) + ' kg';
  }
  input.addEventListener('input', show);
  for (const button of panel.querySelectorAll('[data-distance]')) {
    button.addEventListener('click', () => {
      input.value = button.dataset.distance;
      show();
    });
  }
  show();
  panel.hidden = false;
})();
