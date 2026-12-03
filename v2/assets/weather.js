(() => {
  const panel = document.getElementById('dd-weather');
  if (!panel) return;

  const find = id => panel.querySelector('#wx-' + id);
  const chart = find('chart');
  const day = find('day');
  const choice = find('choice');
  const examples = JSON.parse(find('data').textContent).examples;
  const monthFormat = new Intl.DateTimeFormat('en-CA', { month: 'long', year: 'numeric', timeZone: 'UTC' });
  const dayFormat = new Intl.DateTimeFormat('en-CA', { month: 'short', day: 'numeric', year: 'numeric', timeZone: 'UTC' });
  const tickFormat = new Intl.DateTimeFormat('en-CA', { month: 'short', day: 'numeric', timeZone: 'UTC' });
  const number = new Intl.NumberFormat('en-CA', { maximumFractionDigits: 2 });
  const left = 24;
  const right = 354;
  let example;
  let dates;
  let width;

  // The archive supplies 0 with flag T for a trace. Only unflagged or estimated
  // numeric readings may be drawn to scale, matching Weather Archive.
  function status(reading) {
    if (!reading) return 'missing';
    const [value, flag] = reading;
    if (flag === 'T') return 'trace';
    if (!Number.isFinite(value) || flag === 'M') return 'missing';
    return !flag || flag === 'E' ? 'numeric' : 'flagged';
  }

  function readingLabel(reading) {
    const [value, flag] = reading || [];
    const kind = status(reading);
    if (kind === 'trace') return 'Trace (T)';
    if (kind === 'missing') return flag ? 'Missing (' + flag + ')' : 'No reading';
    if (kind === 'flagged') return 'Flag ' + flag;
    return number.format(value) + ' ' + example.unit + (flag ? ' (' + flag + ')' : '');
  }

  function plotSeries(station, seriesIndex, ceiling) {
    const bottom = seriesIndex === 0 ? 81 : 163;
    const shapes = { bars: [], zeros: [], trace: [], missing: [] };
    for (const [i, date] of dates.entries()) {
      const reading = station.readings[date];
      const kind = status(reading);
      const x = left + (i + 0.5) * width;
      if (kind === 'trace') {
        shapes.trace.push('M' + (x - 2) + ' ' + (bottom - 2) + 'l2 -2 2 2 -2 2Z');
      } else if (kind !== 'numeric') {
        shapes.missing.push('M' + (x - 2) + ' ' + (bottom - 4) + 'l4 4m0 -4l-4 4');
      } else if (reading[0] === 0) {
        shapes.zeros.push('M' + (x - 2) + ' ' + (bottom - 1) + 'h4');
      } else {
        const bar = width * 0.68;
        const height = reading[0] / ceiling * 45;
        shapes.bars.push('M' + (x - bar / 2) + ' ' + bottom + 'v-' + height + 'h' + bar + 'v' + height + 'Z');
      }
    }
    const group = chart.querySelector('[data-wx-series="' + seriesIndex + '"]');
    for (const [kind, path] of Object.entries(shapes)) {
      group.querySelector('.wx-' + kind).setAttribute('d', path.join(' '));
    }
  }

  function showDay() {
    const index = Number(day.value) - 1;
    const date = dates[index];
    const label = dayFormat.format(new Date(date));
    const x = left + index * width;
    find('date').textContent = label;
    const record = find('record');
    record.href = 'https://coolcode.ca/weatherarchive/comparisons/' + example.slug + '/#:~:text=' + date;
    record.textContent = 'Weather Archive · ' + label;
    find('band').setAttribute('x', x);
    find('band').setAttribute('width', width);
    find('line').setAttribute('d', 'M' + (x + width / 2) + ' 30V165');
    const descriptions = example.stations.map((station, i) => {
      const value = readingLabel(station.readings[date]);
      const source = find('source-' + i);
      source.href = 'https://api.weather.gc.ca/collections/climate-daily/items/' + station.id + '.' + date.replaceAll('-', '.') + '?f=json';
      source.textContent = station.city + ' · ECCC ' + station.id;
      const labelGroup = chart.querySelector('[data-wx-label="' + i + '"]');
      labelGroup.firstElementChild.textContent = station.city + ' · ' + station.region;
      labelGroup.lastElementChild.textContent = value;
      return station.city + ' ' + value;
    });
    const summary = label + ', ' + example.measure.toLowerCase() + '. ' + descriptions.join(' and ') + '.';
    chart.setAttribute('aria-label', summary);
    day.setAttribute('aria-valuetext', summary);
  }

  function selectPair() {
    example = examples.find(item => item.slug === choice.value);
    dates = [];
    for (let stamp = Date.parse(example.start); stamp <= Date.parse(example.end); stamp += 86400000) {
      dates.push(new Date(stamp).toISOString().slice(0, 10));
    }
    width = (right - left) / dates.length;
    const values = example.stations.flatMap(station => Object.values(station.readings)
      .filter(reading => status(reading) === 'numeric').map(reading => reading[0]));
    const highest = Math.max(1, ...values);
    const step = 10 ** Math.floor(Math.log10(highest));
    const ceiling = Math.ceil(highest / step) * step;
    chart.querySelectorAll('.wx-scale text').forEach((text, i) => {
      if (i < 2) text.textContent = number.format(ceiling);
    });
    const ticks = chart.querySelector('.wx-days');
    ticks.firstElementChild.textContent = tickFormat.format(new Date(example.start));
    ticks.lastElementChild.textContent = tickFormat.format(new Date(example.end));
    find('month').textContent = monthFormat.format(new Date(example.start));
    find('measure').textContent = example.measure + ' (' + example.unit + ')';
    find('field').textContent = example.field;
    find('related').hidden = example.slug !== 'halifax-st-johns-rainfall';
    day.max = dates.length;
    day.value = example.focus;
    example.stations.forEach((station, index) => plotSeries(station, index, ceiling));
    showDay();
  }

  function pickFromChart(event) {
    const matrix = chart.getScreenCTM();
    if (!matrix) return;
    const point = new DOMPoint(event.clientX, event.clientY).matrixTransform(matrix.inverse());
    if (point.x < left || point.x > right || point.y < 30 || point.y > 166) return;
    day.value = Math.min(dates.length, 1 + Math.floor((point.x - left) / width));
    showDay();
  }

  chart.addEventListener('click', pickFromChart);
  chart.addEventListener('pointermove', event => {
    if (event.buttons === 1 && event.pointerType === 'mouse') pickFromChart(event);
  });
  choice.addEventListener('change', selectPair);
  day.addEventListener('input', showDay);
  selectPair();
  day.disabled = false;
  choice.disabled = false;
})();
