(() => {
  const panel = document.getElementById('dd-crossingclock');
  const get = id => panel.querySelector('#ccr-' + id);
  const {ports, months} = JSON.parse(get('data').textContent);
  const month = get('month'), port = get('port'), strip = get('strip');
  const names = 'January February March April May June July August September October November December'.split(' ');
  const date = stamp => names[Number(stamp.slice(5)) - 1] + ' ' + stamp.slice(0, 4);
  const key = p => p.name.toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '');
  const percent = n => (n / 100).toFixed(2) + '%';
  port.replaceChildren(...ports.map(p => new Option(p.name.trim(), key(p))));
  month.replaceChildren(...months.map(m => new Option(date(m), m)));
  port.value = 'douglas-peace-arch';
  month.value = '2025-08';
  port.disabled = month.disabled = false;

  // Reuse the buttons so keyboard focus stays on the chosen month.
  const bars = names.map(name => {
    const button = document.createElement('button');
    button.type = 'button';
    const fill = document.createElement('i');
    button.append(fill, name.slice(0, 3));
    strip.append(button);
    button.onclick = () => { month.value = button.value; draw(); };
    return {button, fill};
  });
  function draw() {
    const picked = ports[port.selectedIndex];
    const stamp = month.value, index = month.selectedIndex, value = picked.values[index];
    const prior = picked.values[index - 12], delta = value - prior;
    get('dial').setAttribute('stroke-dasharray', value + ' 10000');
    get('percent').textContent = percent(value);
    get('caption').textContent = 'Time within the service standard at ' + picked.name.trim() + ' in ' + date(stamp);
    get('prior').textContent = prior == null ? 'The same month a year earlier falls outside the archive.' :
      date(months[index - 12]) + ' · ' + percent(prior);
    get('change').textContent = prior == null ? '' : delta === 0 ? 'No change' :
      (delta > 0 ? 'Up ' : 'Down ') + (Math.abs(delta) / 100).toFixed(2) + ' percentage point' + (Math.abs(delta) === 100 ? '' : 's');
    get('link').search = new URLSearchParams({view:'standards', port:port.value, month:stamp});
    bars.forEach(({button, fill}, i) => {
      const m = stamp.slice(0, 5) + String(i + 1).padStart(2, '0');
      const share = picked.values[months.indexOf(m)];
      button.disabled = share == null;
      button.value = m;
      button.title = date(m) + ' · ' + (share == null ? 'Outside archive' : percent(share));
      button.setAttribute('aria-label', button.title);
      button.setAttribute('aria-pressed', m === stamp);
      fill.style.setProperty('--share', share == null ? '0%' : percent(share));
      fill.textContent = share == null ? '—' : '';
    });
  }
  month.onchange = port.onchange = draw;
  draw();
})();
