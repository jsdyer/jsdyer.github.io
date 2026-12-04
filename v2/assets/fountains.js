(() => {
  const panel = document.getElementById('dd-fountains');
  if (!panel) return;
  const get = key => panel.querySelector('#ft-' + key);
  const {line, stops, visits, bikewayDate, edition} = JSON.parse(get('data').textContent);
  const slider = get('position'), radius = get('radius'), season = get('season');
  const speed = get('speed'), times = get('times');
  const rider = get('rider'), map = get('map');
  const dots = [...map.querySelectorAll('[data-ft-stop]')];
  const metres = number => Math.round(number).toLocaleString('en-CA') + ' m';

  function pointAt(distance) {
    const i = line.findIndex(p => p[2] >= distance);
    if (i < 1) return (i < 0 ? line.at(-1) : line[0]).slice(0, 2);
    const a = line[i-1], b = line[i], t = (distance-a[2])/(b[2]-a[2]);
    return [a[0]+t*(b[0]-a[0]), a[1]+t*(b[1]-a[1])];
  }

  function minutes(distance, kmh) {
    if (distance === null) return '—';
    if (Math.round(distance) <= 0) return 'Here';
    const duration = distance * .06 / kmh;
    return duration < 1 ? '<1 min' : Math.round(duration) + ' min';
  }

  function compare(ahead, remaining) {
    const kmh = speed.valueAsNumber;
    const seconds = Math.round(3600 / kmh);
    const pace = Math.floor(seconds / 60) + ':' + String(seconds % 60).padStart(2, '0');
    get('pace').textContent = kmh + ' km/h · ' + pace + ' min/km';
    get('remaining').textContent = metres(remaining);
    for (const row of times.rows) {
      const rate = row.dataset.speed === 'custom' ? kmh : Number(row.dataset.speed);
      row.querySelector('span').textContent = rate + ' km/h';
      row.cells[1].textContent = minutes(ahead, rate);
      row.cells[2].textContent = minutes(remaining, rate);
    }
    const custom = times.rows[times.rows.length - 1];
    speed.setAttribute('aria-valuetext', kmh + ' kilometres per hour. ' +
      (ahead === null ? 'No matching fountain ahead.' : 'Fountain passing point ' + custom.cells[1].textContent + '.') +
      ' Route end ' + custom.cells[2].textContent + '.');
  }

  function draw() {
    const d = slider.valueAsNumber;
    const record = new URL('https://coolcode.ca/lastrefill/');
    record.search = new URLSearchParams({radius:radius.value, filter:season.value, from:d});
    record.hash = 'stops';
    get('record').href = record.href;
    const shown = visits[radius.value].filter(([index]) => season.value === 'all' || stops[index].year);
    const next = shown.find(([, at]) => Math.round(at) >= d);
    for (const [i, dot] of dots.entries()) {
      dot.style.display = shown.some(([index]) => index === i) ? '' : 'none';
      dot.setAttribute('class', next && next[0] === i ? 'ft-chosen' : 'ft-station');
      dot.setAttribute('r', next && next[0] === i ? '5' : '3.6');
    }
    rider.setAttribute('transform', 'translate(' + pointAt(d).join(' ') + ')');
    get('distance').textContent = metres(d);
    slider.setAttribute('aria-valuetext', metres(d) + ' from English Bay');
    get('lead').style.display = next ? '' : 'none';
    const remaining = Math.max(0, line.at(-1)[2] - d);
    compare(next ? Math.max(0, next[1] - d) : null, remaining);
    get('leg').style.display = next ? '' : 'none';
    if (next) {
      const [index, at, offset] = next, f = stops[index];
      const leg = [pointAt(d), ...line.filter(p => p[2] > d && p[2] < at), pointAt(at)];
      get('leg').setAttribute('d', 'M' + leg.map(([x,y]) => x + ' ' + y).join('L'));
      get('lead').setAttribute('d', 'M' + pointAt(at).join(' ') + 'L' + f.xy.join(' '));
      get('ahead').textContent = metres(Math.max(0, at-d));
      get('next').textContent = f.name;
      get('offset').textContent = metres(offset) + ' off route · ' + (f.season || 'season unlisted') + ' (' + edition.slice(0,4) + ' listing)';
      get('description').textContent = 'You are ' + metres(d) + ' from English Bay. ' + f.name +
        ' is ' + get('ahead').textContent + ' ahead and ' + metres(offset) + ' off the route.';
      get('proof').textContent = 'City fountain '+f.id+' lies closest to the route at '+metres(at)+' from English Bay. Subtract your '+
        metres(d)+' to get '+get('ahead').textContent+' ahead. Last Refill uses the City’s bikeway geometry ('+bikewayDate+'). Divide the distance in kilometres by your speed and multiply by 60 for minutes.';
      const url = new URL('https://opendata.vancouver.ca/api/explore/v2.1/catalog/datasets/drinking-fountains/records');
      url.search = new URLSearchParams({where:'mapid="'+f.id+'"',limit:'1'});
      get('official').href=url.href;
      get('official').textContent='City fountain row (JSON)';
    } else {
      get('ahead').textContent = '—';
      get('next').textContent = 'No further matching fountain';
      get('offset').textContent = Math.round(remaining) ? 'Try a wider search or include seasonal fountains.' : 'You’ve reached Second Beach.';
      get('description').textContent = 'No further mapped fountain matches the selected season and offset.';
      get('proof').textContent = 'Last Refill compares the City’s mapped fountains with the bikeway segments ('+bikewayDate+
        '). Check the remaining route from '+metres(d)+' using '+metres(Number(radius.value))+
        ' and '+season.selectedOptions[0].textContent.toLowerCase()+'.';
      get('official').href='https://opendata.vancouver.ca/explore/dataset/drinking-fountains/';
      get('official').textContent='City fountain inventory';
    }
  }

  function drag(event) {
    const point = new DOMPoint(event.clientX, event.clientY).matrixTransform(map.getScreenCTM().inverse());
    let best = Infinity, distance = 0;
    for (let i=1; i<line.length; i++) {
      const a=line[i-1], b=line[i], dx=b[0]-a[0], dy=b[1]-a[1], squared=dx*dx+dy*dy;
      if (!squared) continue;
      const t=Math.max(0,Math.min(1,((point.x-a[0])*dx+(point.y-a[1])*dy)/squared));
      const gap=(point.x-a[0]-t*dx)**2+(point.y-a[1]-t*dy)**2;
      if (gap<best) { best=gap; distance=a[2]+t*(b[2]-a[2]); }
    }
    slider.value = Math.round(distance);
    draw();
  }

  rider.addEventListener('pointerdown', event => {
    if (!event.isPrimary || event.button !== 0) return;
    rider.setPointerCapture(event.pointerId);
    drag(event);
  });
  rider.addEventListener('pointermove', event => {
    if (rider.hasPointerCapture(event.pointerId)) drag(event);
  });
  get('track').addEventListener('click', drag);
  [slider,radius,season,speed].forEach(el => { el.disabled = false; });
  slider.addEventListener('input', draw);
  speed.addEventListener('input', draw);
  radius.addEventListener('change', draw);
  season.addEventListener('change', draw);
  draw();
})();
