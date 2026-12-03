(() => {
  const panel = document.getElementById('dd-lock');
  if (!panel) return;

  const scene = panel.querySelector('#lk-scene');
  const slider = panel.querySelector('#lk-range');
  const progress = panel.querySelector('#lk-progress');
  const description = panel.querySelector('#lk-desc');
  const metres = new Intl.NumberFormat('en-CA', { minimumFractionDigits: 1, maximumFractionDigits: 1 });
  const locks = [...scene.querySelectorAll('[data-lock]')].map(group => ({
    height: Number(group.dataset.metres),
    chamber: group.querySelector('.lk-lift'),
    grip: group.querySelector('.lk-grip'),
    ram: group.querySelector('.lk-ram'),
    reading: panel.querySelector('#lk-' + group.dataset.lock + '-height')
  }));
  // The scene's three ruler marks are 50 drawing units (ten metres) apart.
  const unitsPerMetre = 5;

  function update() {
    const percent = Number(slider.value);
    const readings = locks.map(lock => {
      const height = lock.height * percent / 100;
      const rise = height * unitsPerMetre;
      lock.chamber.setAttribute('transform', 'translate(0,' + (-rise) + ')');
      lock.ram.setAttribute('y', 10 - rise);
      lock.ram.setAttribute('height', 8 + rise);
      const label = metres.format(height) + ' m';
      lock.reading.textContent = label;
      return label;
    });
    progress.value = percent + '%';
    panel.querySelector('#lk-calculation').textContent = 'At ' + percent + '%, Peterborough rises ' +
      locks[0].height + ' m × ' + percent / 100 + ' ≈ ' + readings[0] + ' and Kirkfield rises ' +
      locks[1].height + ' m × ' + percent / 100 + ' ≈ ' + readings[1] + '. Heights are rounded to 0.1 m.';
    const detail = 'Peterborough ' + readings[0] + ', Kirkfield ' + readings[1] + ' above their lower levels.';
    description.textContent = detail;
    slider.setAttribute('aria-valuetext', percent + ' percent of average lift. ' + detail);
  }

  slider.disabled = false;
  panel.querySelector('#lk-instruction').textContent = 'Drag either boat to raise both water-filled chambers.';
  slider.addEventListener('input', update);
  for (const lock of locks) {
    let drag;
    lock.grip.addEventListener('pointerdown', event => {
      if (!event.isPrimary || event.button !== 0) return;
      const scale = scene.getScreenCTM();
      if (!scale || !scale.d) return;
      drag = { pointer: event.pointerId, y: event.clientY, initial: Number(slider.value),
        travel: lock.height * unitsPerMetre * scale.d };
      lock.grip.setPointerCapture(event.pointerId);
    });
    lock.grip.addEventListener('pointermove', event => {
      if (!drag || drag.pointer !== event.pointerId) return;
      const fraction = (drag.y - event.clientY) / drag.travel;
      slider.value = Math.round(drag.initial + fraction * 100);
      update();
    });
    lock.grip.addEventListener('lostpointercapture', () => { drag = undefined; });
  }
  update();
})();
