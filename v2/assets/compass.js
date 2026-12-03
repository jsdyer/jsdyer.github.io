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
    const ends = [];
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
      ends.push(vector(heading, km));
    }
    const apart = Math.hypot(ends[0].x - ends[1].x, ends[0].y - ends[1].y);
    panel.querySelector('#co-proof').textContent = 'At '+reading+'° magnetic, add '+field.langley.toFixed(2)+
      '° in Langley or subtract '+Math.abs(field.halifax).toFixed(2)+'° in Halifax, then wrap to 0–360°. In either calculator, choose “Magnetic north → true north”. The '+
      apart.toFixed(2)+' km separation is calculated between two '+km+' km courses drawn from one starting point.';
    panel.querySelector('#co-summary').textContent = 'If both grids shared a start, the endpoints would be ' + apart.toFixed(2) + ' km apart.';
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
  bearing.disabled = distance.disabled = false;
  bearing.addEventListener('input', plot);
  distance.addEventListener('input', plot);
  plot();
})();
