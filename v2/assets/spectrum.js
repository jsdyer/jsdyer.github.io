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
  const screenMetres = 6;
  const screenLeft = 20, screenWidth = 480;
  let previousBand;

  function tune() {
    const frequency = slider.valueAsNumber;
    const wavelength = lightMetresPerMicrosecond / frequency;
    const periodOnScreen = screenWidth * wavelength / screenMetres;
    const frequencyText = mhz.format(frequency) + ' MHz';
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
      ' Hz ≈ ' + wavelength.toFixed(2) + ' m. The wave uses the speed of light in vacuum.';
    field('frequency-value').textContent = frequencyText;
    field('wavelength').textContent = wavelength.toFixed(2) + ' m';
    const reading = 'At ' + frequencyText + ', neighbouring crests are ' + wavelength.toFixed(2) + ' metres apart in free space.';
    field('desc').textContent = reading + ' The amber bracket spans one wavelength.';
    slider.setAttribute('aria-valuetext', mhz.format(frequency) + ' megahertz, wavelength ' + wavelength.toFixed(2) + ' metres');
    for (const button of presets) {
      button.setAttribute('aria-pressed', String(Number(button.dataset.spMhz) === frequency));
    }
    const band = bandsMHz.find(([low, high]) => low <= frequency && frequency < high);
    if (band !== previousBand) {
      const [low, high, description] = band;
      const services = description.split(';').map(s => s.trim()).filter(s => s && !s.startsWith('['));
      const first = services[0].split(' [')[0];
      const shortName = first[0] + first.slice(1).toLowerCase().replace(/\(r\)/g, '(R)').replace(/\(or\)/g, '(OR)');
      field('services').textContent = shortName + (services.length > 1 ? ' + ' + (services.length - 1) + ' more' : '');
      field('band').textContent = mhz.format(low) + '–' + mhz.format(high) + ' MHz';
      field('original').textContent = description;
      field('row').textContent = 'ISED’s ' + table + ' table lists the band from ' +
        mhz.format(low * 1000) + ' to ' + mhz.format(high * 1000) + ' kHz. The allocation above uses its English services column.';
      previousBand = band;
    }
  }

  field('edition').textContent = table;
  field('source').href = source;
  slider.disabled = false;
  slider.addEventListener('input', tune);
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
    const frequency = lightMetresPerMicrosecond / Math.max(.01, metres);
    slider.value = Math.min(Number(slider.max), Math.max(Number(slider.min), frequency)).toFixed(2);
    tune();
  });
  field('tip').textContent = 'Drag the amber crest to change its wavelength.';
  for (const button of presets) {
    button.disabled = false;
    button.addEventListener('click', () => {
      slider.value = button.dataset.spMhz;
      tune();
    });
  }
  tune();
})();
