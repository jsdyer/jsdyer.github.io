(() => {
  const panel = document.getElementById('dd-spectrum');
  if (!panel) return;
  const field = id => panel.querySelector('#sp-' + id);
  const slider = field('frequency');
  const presets = [...panel.querySelectorAll('[data-sp-mhz]')];
  const record = field('record');
  const recordUrl = new URL(record.href);
  const { table, source, bandsMHz } = JSON.parse(field('data').textContent);
  const mhz = new Intl.NumberFormat('en-CA', { maximumFractionDigits: 4 });
  const lightMetresPerMicrosecond = 299.792458;
  const exact = field('exact');
  const min = Number(exact.min), max = Number(exact.max);
  const ruler = [...field('ruler').querySelectorAll('text')];
  const units = m => m >= 1 ? [1, 'm'] : m >= .01 ? [100, 'cm'] : [1000, 'mm'];
  const round = n => Number(n.toPrecision(4));
  let screenMetres = 6;
  let frequency = 100;
  const screenLeft = 20, screenWidth = 480;
  let previousBand;

  function tune(value, dragging = false) {
    frequency = Math.min(max, Math.max(min, value));
    slider.value = slider.max * Math.log(frequency / min) / Math.log(max / min);
    if (exact.valueAsNumber !== frequency) exact.value = frequency;
    const wavelength = lightMetresPerMicrosecond / frequency;
    // Each ruler fits one to six waves. Hold its scale during a drag so the
    // crest follows the pointer, then choose a new ruler on release.
    if (!dragging) screenMetres = [.003, .015, .06, .3, 1.5, 6].find(width => width >= wavelength);
    const [factor, unit] = units(screenMetres);
    ruler.forEach((tick, i) => {
      tick.textContent = i ? round(screenMetres * factor * i / 3) + ' ' + unit : '0';
    });
    const [scale, suffix] = units(wavelength);
    const length = (wavelength * scale).toFixed(2) + ' ' + suffix;
    const periodOnScreen = screenWidth * wavelength / screenMetres;
    const frequencyText = frequency >= 1000 ? Number((frequency / 1000).toPrecision(9)) + ' GHz' : mhz.format(frequency) + ' MHz';
    const points = [];
    for (let x = 0; x <= screenWidth; x += 2) {
      const y = 64 - 29 * Math.cos(2 * Math.PI * x / periodOnScreen);
      points.push((screenLeft + x) + ',' + y.toFixed(2));
    }
    field('wave').setAttribute('d', 'M' + points.join(' '));
    const nextCrest = (screenLeft + periodOnScreen).toFixed(2);
    field('bracket').setAttribute('d', 'M20 30V20H' + nextCrest + 'V30');
    field('crest').setAttribute('cx', nextCrest);
    field('grip').setAttribute('cx', nextCrest);
    recordUrl.searchParams.set('mhz', String(frequency));
    record.href = recordUrl.href;
    record.textContent = 'Check ' + frequencyText + ' in Spectrum Explorer';
    field('equation').textContent = '299,792,458 m/s ÷ ' + mhz.format(Math.round(frequency * 1e6)) +
      ' Hz ≈ ' + length + '. The wave uses the speed of light in vacuum.';
    field('frequency-value').textContent = frequencyText;
    field('wavelength').textContent = length;
    field('compare').textContent = frequency === 100 ?
      'One FM wave spans about 3 metres. Try Wi-Fi and see how many of its waves fit in that same distance.' :
      'About ' + round(frequency / 100) + ' of these waves fit in the length of one 100 MHz FM wave (about 3 m).';
    const reading = 'At ' + frequencyText + ', neighbouring crests are ' + length + ' apart in free space. The ruler spans ' + ruler[3].textContent + '.';
    field('desc').textContent = reading + ' The amber bracket spans one wavelength.';
    slider.setAttribute('aria-valuetext', frequencyText + ', wavelength ' + length);
    for (const button of presets) {
      button.setAttribute('aria-pressed', String(Number(button.dataset.spMhz) === frequency));
    }
    const band = bandsMHz.find(([low, high]) => low <= frequency && frequency < high);
    // The last row ends at 300 GHz, exclusive. Keep the physical result there
    // without claiming an allocation or linking to an unmatched lookup.
    record.hidden = !band;
    if (!band) {
      field('band').textContent = 'Table boundary';
      field('services').textContent = 'No row at this frequency';
      field('original').textContent = field('row').textContent = 'The last saved band covers frequencies below 300 GHz. The wavelength calculation still applies.';
      previousBand = undefined;
    } else if (band !== previousBand) {
      const [low, high, description] = band;
      const services = description.split(';').map(s => s.trim()).filter(s => s && !s.startsWith('['));
      const first = services[0].split(' [')[0];
      const shortName = first[0] + first.slice(1).toLowerCase().replace(/\(r\)/g, '(R)').replace(/\(or\)/g, '(OR)');
      field('services').textContent = shortName + (services.length > 1 ? ' + ' + (services.length - 1) + ' more' : '');
      field('band').textContent = low >= 1000
        ? mhz.format(low / 1000) + '–' + mhz.format(high / 1000) + ' GHz'
        : mhz.format(low) + '–' + mhz.format(high) + ' MHz';
      field('original').textContent = description;
      field('row').textContent = 'ISED’s ' + table + ' table lists the band from ' +
        mhz.format(low * 1000) + ' to ' + mhz.format(high * 1000) + ' kHz. The allocation above uses its English services column.';
      previousBand = band;
    }
  }

  field('edition').textContent = table;
  field('source').href = source;
  exact.disabled = slider.disabled = false;
  slider.addEventListener('input', () => tune(round(min * (max / min) ** (slider.valueAsNumber / slider.max))));
  exact.addEventListener('input', () => {
    if (exact.validity.valid && exact.value) tune(exact.valueAsNumber);
  });
  exact.addEventListener('change', () => {
    if (!exact.value || !exact.reportValidity()) exact.value = frequency;
  });
  const screen = field('screen');
  const grip = field('grip');
  let offset = 0;
  function pointerX(event) {
    return new DOMPoint(event.clientX, event.clientY).matrixTransform(screen.getScreenCTM().inverse()).x;
  }
  grip.addEventListener('pointerdown', event => {
    if (!event.isPrimary || event.button !== 0) return;
    offset = pointerX(event) - Number(grip.getAttribute('cx'));
    grip.setPointerCapture(event.pointerId);
  });
  grip.addEventListener('pointermove', event => {
    if (!grip.hasPointerCapture(event.pointerId)) return;
    const metres = (pointerX(event) - offset - screenLeft) * screenMetres / screenWidth;
    // Limit the drag to a readable number of cycles even at the left edge.
    tune(round(lightMetresPerMicrosecond / Math.max(screenMetres / 10, Math.min(screenMetres, metres))), true);
  });
  grip.addEventListener('lostpointercapture', () => tune(frequency));
  field('tip').textContent = 'Drag the amber crest to change its wavelength.';
  for (const button of presets) {
    button.disabled = false;
    button.addEventListener('click', () => {
      tune(Number(button.dataset.spMhz));
    });
  }
  tune(100);
})();
