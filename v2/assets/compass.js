(() => {
  const panel = document.getElementById('dd-compass');
  if (!panel) return;
  const field = JSON.parse(panel.querySelector('#cc-field-data').textContent);
  const bearing = panel.querySelector('#co-bearing'), distance = panel.querySelector('#co-distance');
  const dials = [...panel.querySelectorAll('[data-co-place]')];
  const rad = Math.PI / 180;
  const wrap = angle => ((angle % 360) + 360) % 360;
  function vector(angle, length) {
    return {x:length * Math.sin(angle * rad), y:-length * Math.cos(angle * rad)};
  }
  function segment(line, point) {
    line.setAttribute('d', 'M0 0L' + point.x.toFixed(3) + ' ' + point.y.toFixed(3));
  }
  function plot() {
    const reading = Number(bearing.value), km = Number(distance.value);
    const reference = vector(reading, 5.4 * km);
    const summary = [];
    const misses = [];
    for (const dial of dials) {
      const key = dial.dataset.coPlace;
      const heading = wrap(reading + field[key]);
      const tip = vector(heading, 5.4 * km);
      segment(dial.querySelector('.co-reference'), reference);
      segment(dial.querySelector('.co-leg'), tip);
      const marker = dial.querySelector('.co-dot');
      marker.setAttribute('cx', tip.x);
      marker.setAttribute('cy', tip.y);
      panel.querySelector('#co-' + key).textContent = heading.toFixed(2) + '°';
      summary.push((key === 'langley' ? 'Langley ' : 'Halifax ') + heading.toFixed(2) + '° true');
      // Straight-line distance from the intended endpoint to the actual endpoint.
      misses.push((2 * km * Math.sin(Math.abs(field[key]) * rad / 2)).toFixed(2));
    }
    const target = reading === 0 ? 'true north' : reading + '° true';
    panel.querySelector('#co-proof').textContent = 'The angle between magnetic and true north is called declination. Add ' +
      field.langley.toFixed(2) + '° in Langley or subtract ' + Math.abs(field.halifax).toFixed(2) +
      '° in Halifax to convert a compass reading to a true bearing. Reverse that adjustment to set a compass from a map. ' +
      'The distances assume straight paths and constant declination. Each outer ring is 10 km from the start.';
    panel.querySelector('#co-summary').textContent = 'After ' + km + ' km you would miss your target by ' +
      misses[0] + ' km in Langley and ' + misses[1] + ' km in Halifax.';
    panel.querySelector('#co-correct').textContent = 'To go ' + target + ', set your compass to ' +
      wrap(reading - field.langley).toFixed(2) + '° in Langley or ' + wrap(reading - field.halifax).toFixed(2) + '° in Halifax.';
    panel.querySelector('#co-desc').textContent = 'At ' + reading + '° magnetic and ' + km + ' km, the true bearings are ' + summary.join(' and ') + '.';
    panel.querySelector('#co-az').textContent = reading + '°';
    panel.querySelector('#co-km').textContent = km + ' km';
    bearing.setAttribute('aria-valuetext', reading + ' degrees magnetic');
    distance.setAttribute('aria-valuetext', km + ' kilometres');
  }
  for (const dial of dials) {
    function steer(event) {
      const point = new DOMPoint(event.clientX,event.clientY).matrixTransform(dial.getScreenCTM().inverse());
      if (Math.hypot(point.x, point.y) > 1)
        bearing.value = Math.round(wrap(Math.atan2(point.x,-point.y) / rad - field[dial.dataset.coPlace])) % 360;
      distance.value = Math.round(4 * Math.min(10, Math.hypot(point.x,point.y) / 5.4)) / 4;
      plot();
    }
    dial.dataset.ready = '';
    dial.addEventListener('pointerdown', event => {
      if (!event.isPrimary || event.button !== 0) return;
      dial.setPointerCapture(event.pointerId);
      steer(event);
    });
    dial.addEventListener('pointermove', event => { if (dial.hasPointerCapture(event.pointerId)) steer(event); });
  }
  const caption = panel.querySelector('#co-caption');
  caption.textContent = 'Drag either course to steer. ' + caption.textContent;
  const reset = panel.querySelector('#co-reset');
  reset.disabled = bearing.disabled = distance.disabled = false;
  reset.addEventListener('click', () => {
    bearing.value = 0;
    distance.value = 8;
    plot();
  });
  bearing.addEventListener('input', plot);
  distance.addEventListener('input', plot);
  plot();
})();
