(() => {
  const controls = document.querySelector('[data-fraud-switch]');
  if (!controls) return;
  const buttons = controls.querySelectorAll('button');
  function show(metric) {
    for (const button of buttons) button.setAttribute('aria-pressed', String(button.dataset.rank === metric));
    for (const chart of document.querySelectorAll('[data-fraud-view]')) chart.hidden = chart.dataset.fraudView !== metric;
  }
  for (const button of buttons) button.onclick = () => show(button.dataset.rank);
  show(controls.querySelector('[aria-pressed=true]').dataset.rank);
  controls.hidden = false;
})();
