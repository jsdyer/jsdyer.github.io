(() => {
  const panel = document.getElementById('dd-moonshadow');
  if (!panel) return;
  const el = id => panel.querySelector('#ms-' + id);
  const {days, craters, samples} = JSON.parse(el('data').textContent);
  const day = el('day'), crater = el('crater');
  const formatter = new Intl.DateTimeFormat('en-CA', {month:'short', day:'numeric', year:'numeric', timeZone:'UTC'});

  function setPoint(name, x, y) {
    el(name).setAttribute('cx', x);
    el(name).setAttribute('cy', y);
  }

  function draw() {
    const index = Number(day.value);
    const date = days[index], selected = craters[crater.value];
    const angle = selected.sun[index];
    const lit = angle > 0;
    el('scene').dataset.light = lit ? 'day' : 'night';
    const dateLabel = formatter.format(new Date(date + 'T12:00Z'));
    const slope = Math.tan(angle * Math.PI / 180);
    const length = lit ? 1 / slope : 0;
    const label = lit ? length.toFixed(2) + ' m' : 'Lunar night';
    el('length').textContent = label;
    el('title').textContent = 'A shadow at ' + selected.name + ' crater';
    el('desc').textContent = lit ? 'A one-metre upright post casts a ' + label + ' shadow across level ground.'
      : 'The Sun is below the crater horizon. There is no direct solar shadow.';
    el('caption').textContent = 'Sun elevation ' + angle.toFixed(1).replace('-', '−') + '° · ' +
      (!lit ? 'Sun below the crater horizon.' : length > 10 ? 'The shadow extends past the 10 m ruler.' : 'Shadow on level lunar ground.');
    for (const name of ['light','shadow','tip']) el(name).style.display = lit ? '' : 'none';
    if (lit) {
      const x = 66 + 30 * Math.min(11.2, length);
      el('shadow').setAttribute('d', 'M66 96L' + x + ' 96L' + (x - 3) + ' 100L63 100Z');
      el('tip').setAttribute('d', length <= 10 ? 'M' + x + ' 103v17m-3-3 3 3 3-3' : 'M367 106h24m-5-4 5 4-5 4');
      const left = Math.max(12, 66 - 51 / slope);
      const top = 66 - (66 - left) * slope;
      setPoint('sun', left, top);
      setPoint('halo', left, top);
      for (const [key,value] of Object.entries({x1:left,y1:top,x2:x,y2:66 + (x - 66) * slope}))
        el('beam').setAttribute(key, value);
    }
    el('date').textContent = dateLabel;
    day.setAttribute('aria-valuetext', dateLabel + ' at 9 p.m. Pacific, ' + label);
    el('record').href = 'https://coolcode.ca/otherworldnames/crater-light/?' +
      new URLSearchParams({feature:crater.value, site:'langley', date});
    const sample = samples[index];
    const stamp = sample.utc.replace('T',' ');
    el('inputs').textContent = 'At ' + stamp + ' UTC, Horizons places the Sun overhead at latitude ' +
      sample.latitude + '°, longitude ' + sample.longitude + '°. The USGS centre of ' + selected.name +
      ' is at latitude ' + selected.latitude + '°, longitude ' + selected.longitude + '° (east positive).';
    el('calculation').textContent = lit ? 'At the crater, 1 m ÷ tan(' + angle.toFixed(6) + '°) gives a ' +
      label + ' shadow on level ground.' : 'The calculated Sun elevation is ' + angle.toFixed(6) +
      '°. The post receives no direct sunlight.';
    el('usgs').href = 'https://planetarynames.wr.usgs.gov/Feature/' + crater.value;
    el('horizons').href = 'https://ssd.jpl.nasa.gov/api/horizons.api?' + new URLSearchParams({
      format:'text', COMMAND:"'301'", CENTER:"'coord@399'", COORD_TYPE:"'GEODETIC'",
      SITE_COORD:"'-122.658,49.105,0'", QUANTITIES:"'4,14,15,20'", OBJ_DATA:'NO',
      CSV_FORMAT:'YES', APPARENT:'AIRLESS', TLIST:"'" + stamp + "'",
    });
  }

  day.max = days.length - 1;
  day.disabled = crater.disabled = false;
  day.addEventListener('input', draw);
  crater.addEventListener('change', draw);
  draw();
})();
