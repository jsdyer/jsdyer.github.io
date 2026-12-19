(() => {
  const el = id => document.getElementById('dp-' + id);
  const rain = el('rainfall'), roof = el('roof'), size = el('capacity');
  const link = new URL(el('tool').href);
  const settings = new URLSearchParams(link.hash.slice(1));
  const observed = Number(rain.defaultValue);
  const litres = ml => (ml / 1000).toLocaleString('en-CA') + ' L';

  function draw() {
    const mm = rain.valueAsNumber;
    const area = roof.valueAsNumber;
    const capacity = size.valueAsNumber * 1000;
    // Rain Barrel works in integer millilitres, starting the month empty.
    // No rain fell here on July 1–7, so there is no carry-in on July 8.
    const rate = Number(settings.get('rate'));
    const inflow = Math.round(mm * 10) * area * rate;
    const toFill = capacity / (area * rate * 10);
    const threshold = (capacity * 100 % (area * rate * 10) ? 'about ' : '') +
      toFill.toLocaleString('en-CA', {maximumFractionDigits: 2});
    const kept = Math.min(inflow, capacity);
    const spill = inflow - kept;
    const fraction = kept / capacity;
    const percent = fraction * 100;
    const level = percent > 0 && percent < 1 ? '<1%' :
      percent > 99 && percent < 100 ? '>99%' : Math.round(percent) + '%';

    const rainText = mm + ' mm', roofText = area + ' m²', sizeText = litres(capacity);
    el('mm').textContent = rainText;
    el('area').textContent = roofText;
    el('size').textContent = sizeText;
    rain.setAttribute('aria-valuetext', rainText);
    roof.setAttribute('aria-valuetext', area + ' square metres');
    size.setAttribute('aria-valuetext', sizeText);
    el('mode').textContent = mm === observed ? 'Fort Langley · July 8, 2025' : 'Simulated daily rain';
    el('kept').textContent = litres(kept);
    el('spilled').textContent = litres(spill);
    el('percent').textContent = level;
    el('water').style.transform = 'translateY(' + (320 - 132 * fraction) + 'px)';
    el('overflow').setAttribute('visibility', spill ? 'visible' : 'hidden');
    el('rain').style.opacity = mm ? Math.min(.95, .22 + mm * .035) : 0;
    const result = 'An empty ' + sizeText + ' barrel holds ' + litres(kept) + ' and spills ' + litres(spill) + '.';
    el('alt').textContent = rainText + ' on a ' + roofText + ' roof. ' + result;
    el('equation').textContent = rainText + ' × ' + roofText + ' × ' + rate + '% = ' + litres(inflow) +
      '. It takes ' + threshold + ' mm of rain to fill this empty barrel.';

    settings.set('roof', area);
    settings.set('capacity', size.value);
    link.hash = settings.toString();
    el('tool').href = link.href;
  }

  for (const input of [rain, roof, size]) input.addEventListener('input', draw);
  el('light').addEventListener('click', () => {
    rain.value = '2';
    draw();
  });
  el('reset').addEventListener('click', () => {
    for (const input of [rain, roof, size]) input.value = input.defaultValue;
    draw();
  });
  draw();
  el('controls').hidden = false;
})();
