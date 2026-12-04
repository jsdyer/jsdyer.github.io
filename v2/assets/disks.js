(() => {
  const panel = document.getElementById('dd-disks');
  if (!panel) return;
  const get = id => panel.querySelector('#fd-' + id);
  const disk = (2880 - 33) * 512;
  const number = n => n.toLocaleString('en-CA', {maximumFractionDigits:6});
  const bytes = n => number(n) + (n === 1 ? ' byte' : ' bytes');
  const example = get('example'), size = get('size'), rate = get('rate'), after = get('after');
  const pile = get('pile'), front = get('front'), extra = get('extra');
  const colours = ['#54928b','#e8ae4e','#dd7657','#8a80aa','#4794b8'];
  let pickedBytes = null;

  function duration(seconds) {
    if (seconds < .001) return '<1 ms';
    if (seconds < 1) return number(Math.round(seconds * 1000)) + ' ms';
    if (seconds < 10) return number(Math.round(seconds * 100) / 100) + ' s';
    const total = Math.round(seconds);
    const days = Math.floor(total / 86400), hours = Math.floor(total / 3600) % 24;
    const minutes = Math.floor(total / 60) % 60, rest = total % 60;
    if (days >= 365) return '≈' + number(Math.round(total / 31536000 * 10) / 10) + ' yr';
    return [[days, 'd'], [hours, 'h'], [minutes, 'min'], [rest, 's']]
      .filter(([n]) => n).slice(0,2).map(([n, unit]) => n + ' ' + unit).join(' ');
  }

  function draw(count, last) {
    const shown = Math.min(count, 6);
    // Space the shoulders evenly, keeping the final disk readable whatever the stack size.
    const dx = shown > 1 ? Math.min(36,87 / (shown - 1)) : 0;
    const dy = shown > 1 ? Math.min(13,33 / (shown - 1)) : 0;
    const move = i => 'translate(' + (58 + dx * i) + ' ' + (27 - dy * i) + ')';
    pile.replaceChildren();
    for (let i = shown - 1; i > 0; i--) {
      const back = document.createElementNS('http://www.w3.org/2000/svg','use');
      back.setAttribute('href','#fd-shell-art');
      back.setAttribute('color',colours[i - 1]);
      back.setAttribute('transform',move(i - (shown - 1) / 2));
      pile.append(back);
    }
    front.setAttribute('transform',move(-(shown - 1) / 2));
    pile.append(front);
    get('stamp').textContent = example.selectedOptions[0].dataset.stamp;
    get('number').textContent = count > 99999 ? 'Last disk' : 'Disk ' + count + ' of ' + count;
    get('used').setAttribute('width',String(122 * last / disk));
    get('caption').textContent = (count > shown ? 'Only the last six disks are shown. ' : '') +
      'The stripe shows how much of the last disk you’d use.';
  }

  function race(total) {
    const custom = rate.valueAsNumber;
    const valid = rate.validity.valid;
    rate.setAttribute('aria-invalid',String(!valid));
    get('rate-warning').hidden = valid;
    extra.hidden = !valid || !Number.isFinite(custom);
    if (!extra.hidden) {
      extra.dataset.bps = String(custom * 1e6);
      extra.firstElementChild.textContent = 'Yours · ' + rate.value + ' Mbps';
    }
    for (const line of get('lines').children) {
      if (line.hidden) continue;
      const seconds = total * 8 / Number(line.dataset.bps);
      const fraction = Math.min(1, Number(after.value) / seconds);
      const pct = Math.round(fraction * 100);
      line.querySelector('i').style.width = fraction * 100 + '%';
      line.children[2].textContent = fraction === 1 ? 'Done' : pct === 0 ? '<1%' : pct === 100 ? '>99%' : pct + '%';
      line.lastElementChild.textContent = duration(seconds);
    }
  }

  function render() {
    const total = pickedBytes ?? Math.round(size.valueAsNumber * 1e6);
    const valid = size.validity.valid && Number.isSafeInteger(total) && total > 0;
    size.setAttribute('aria-invalid',String(!valid));
    get('warning').hidden = valid;
    get('result').hidden = !valid;
    if (!valid) {
      get('warning').textContent = total === 0 ? 'An empty file has no data to transfer. Try a larger file.' :
        'Enter a size between 0.000001 and 9,007,199,254 MB. Sizes are rounded to the nearest byte.';
      return;
    }
    const count = Math.ceil(total / disk), last = total - (count - 1) * disk;
    get('bytes').textContent = bytes(total);
    get('count').textContent = number(count) + (count === 1 ? ' floppy disk' : ' floppy disks');
    if (count === 1) {
      const free = disk - Math.ceil(total / 512) * 512;
      get('note').textContent = free ? 'It fits. After rounding up to whole sectors, you’d have ' + bytes(free) + ' left.' :
        total === disk ? 'A perfect fit. Every available byte is spoken for.' : 'It fits and uses the last free sector.';
    } else {
      get('note').textContent = last === disk ? 'Every disk would be full. Split the file and keep the pieces in order.' :
        number(count - 1) + (count === 2 ? ' full disk' : ' full disks') + ' and ' + bytes(last) +
        ' on the last one. Split the file and keep the pieces in order.';
    }
    draw(count,last);
    race(total);
  }

  example.addEventListener('change', () => {
    pickedBytes = null;
    if (example.value) size.value = example.value;
    else { size.focus(); size.select(); }
    render();
  });
  size.addEventListener('input', () => { pickedBytes = null; example.value = ''; render(); });
  after.addEventListener('change',render);
  rate.addEventListener('input',render);
  get('pick').addEventListener('click', () => get('local').click());
  get('local').addEventListener('change', event => {
    const file = event.target.files[0];
    if (!file) return;
    pickedBytes = file.size;
    event.target.value = '';
    example.value = '';
    size.value = String(pickedBytes / 1e6);
    render();
  });
  for (const input of panel.querySelectorAll('[disabled]')) input.disabled = false;
  render();
})();
