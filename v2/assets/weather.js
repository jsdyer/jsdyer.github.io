(() => {
  const panel = document.getElementById('dd-weather');
  if (!panel) return;

  const find = id => panel.querySelector('#wx-' + id);
  const chart = find('chart');
  const day = find('day');
  const choice = find('choice');
  const saved = JSON.parse(find('data').textContent);
  const examples = saved.examples;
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
    record.hidden = !examples.includes(example);
    record.href = 'https://coolcode.ca/weatherarchive/comparisons/' + example.slug + '/#:~:text=' + date;
    record.textContent = 'Weather Archive · ' + label;
    find('band').setAttribute('x', x);
    find('band').setAttribute('width', width);
    find('line').setAttribute('d', 'M' + (x + width / 2) + ' 30V165');
    const descriptions = example.stations.map((station, i) => {
      const value = readingLabel(station.readings[date]);
      const source = find('source-' + i);
      source.href = 'https://api.weather.gc.ca/collections/climate-daily/items/' + station.id + '.' + date.split('-').map(Number).join('.') + '?f=json';
      if (!Object.hasOwn(station.readings, date)) {
        const query = new URLSearchParams({ CLIMATE_IDENTIFIER: station.id, datetime: date, f: 'json' });
        source.href = 'https://api.weather.gc.ca/collections/climate-daily/items?' + query;
      }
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

  function display(pair) {
    example = pair;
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
  const target = find('target');
  const message = find('status');
  const recent = JSON.parse(find('recent').textContent);
  const pairs = [...examples, ...recent.filter(pair => !examples.some(old => old.slug === pair.slug))]
    .sort((a, b) => Number(Boolean(a.stations[0].last)) - Number(Boolean(b.stations[0].last)));
  const today = () => new Date().toISOString().slice(0, 10);
  let request;

  function cancel() {
    request?.abort();
    request = null;
    find('load').disabled = false;
    find('current').disabled = false;
  }

  function showSaved(pair) {
    cancel();
    target.value = pair.start.slice(0, 7);
    display(pair);
    message.textContent = 'Saved example · retrieved ' + (pair.retrieved || saved.retrieved) + '.';
  }

  function selectPair() {
    const pair = pairs.find(item => item.slug === choice.value);
    const newer = recent.find(item => item.slug === pair.slug);
    target.min = pair.stations.map(s => s.first).sort().at(-1).slice(0, 7);
    target.max = pair.stations.map(s => s.last || today()).sort()[0].slice(0, 7);
    find('current').hidden = pair.stations.some(s => s.last);
    find('snapshot').hidden = !newer || newer === pair;
    if (newer) {
      find('snapshot').textContent = 'Saved ' + monthFormat.format(new Date(newer.start));
      find('snapshot').onclick = () => showSaved(newer);
    }
    find('reset').textContent = 'Saved ' + monthFormat.format(new Date(pair.start));
    find('reset').onclick = () => showSaved(pair);
    find('coverage').textContent = 'Daily station records can have gaps. ' + pair.stations.map(s =>
      s.name + ' (' + s.id + ') from ' + s.first + (s.last ? ' to ' + s.last : '') + '.').join(' ') +
      (pair.stations.some(s => s.last) ? ' Choose the newer station pair for recent months.' : '');
    showSaved(pair);
  }

  async function loadStation(station, field, start, end, signal) {
    const url = new URL('https://api.weather.gc.ca/collections/climate-daily/items');
    url.search = new URLSearchParams({ CLIMATE_IDENTIFIER: station.id, datetime: start + '/' + end, limit: 31, f: 'json' });
    const response = await fetch(url, { signal, credentials: 'omit', referrerPolicy: 'no-referrer' });
    if (!response.ok) throw new Error('Archive unavailable');
    const data = await response.json();
    if (!Array.isArray(data.features) || data.links?.some(link => link.rel === 'next')) throw new Error('Incomplete month');
    const readings = {};
    for (const { properties: row } of data.features) {
      const date = row.LOCAL_DATE.slice(0, 10);
      if (row.CLIMATE_IDENTIFIER !== station.id || date < start || date > end || readings[date] ||
          !(field in row) || !(row[field] === null || Number.isFinite(row[field]))) throw new Error('Unexpected record');
      readings[date] = [row[field], row[field + '_FLAG'] || ''];
    }
    return { ...station, readings };
  }

  async function loadMonth() {
    cancel();
    const month = target.value;
    if (!/^\d{4}-(0[1-9]|1[0-2])$/.test(month) || month < target.min || month > target.max) {
      message.textContent = 'Choose a month from ' + target.min + ' to ' + target.max + '.';
      return;
    }
    const start = month + '-01';
    const last = new Date(Date.UTC(+month.slice(0, 4), +month.slice(5), 0)).toISOString().slice(0, 10);
    const end = last < today() ? last : today();
    const pair = pairs.find(item => item.slug === choice.value);
    const controller = request = new AbortController();
    const timer = setTimeout(() => controller.abort(), 20000);
    find('load').disabled = find('current').disabled = true;
    message.textContent = 'Looking up ' + month + ' at both stations…';
    try {
      const stations = await Promise.all(pair.stations.map(s => loadStation(s, pair.field, start, end, controller.signal)));
      if (request !== controller) return;
      const latest = stations.map(s => Object.keys(s.readings)
        .filter(date => ['trace', 'numeric'].includes(status(s.readings[date]))).sort().at(-1));
      const lastReading = latest.filter(Boolean).sort().at(-1);
      const coverage = stations.map((s, i) => s.city + (latest[i] ?
        ' through ' + dayFormat.format(new Date(latest[i])) : ' has no plottable readings')).join('. ');
      display({ ...pair, stations, start, end, focus: lastReading ? +lastReading.slice(-2) : 1 });
      message.textContent = 'Latest readings in this month · ' + coverage + '.';
    } catch {
      if (request === controller) message.textContent = 'Couldn’t load both ECCC records. The chart is unchanged. Try again or use a saved example.';
    } finally {
      clearTimeout(timer);
      if (request === controller) cancel();
    }
  }

  choice.replaceChildren(...pairs.map(pair => new Option(pair.choice, pair.slug)));
  find('load').addEventListener('click', loadMonth);
  find('current').addEventListener('click', () => {
    target.value = today().slice(0, 7);
    loadMonth();
  });
  target.addEventListener('input', () => {
    if (request) {
      cancel();
      message.textContent = 'Month changed. Select Load month to update the chart.';
    }
  });
  find('picker').hidden = false;
  choice.addEventListener('change', selectPair);
  day.addEventListener('input', showDay);
  selectPair();
  day.disabled = false;
  choice.disabled = false;
})();
