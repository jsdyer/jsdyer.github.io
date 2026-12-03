(() => {
  const rows = JSON.parse(document.getElementById('sf-data').textContent);
  const year = document.getElementById('sf-year');
  const address = document.getElementById('sf-address');
  const back = document.getElementById('sf-prev');
  const next = document.getElementById('sf-next');
  const shops = Array.from(document.querySelectorAll('#sf-shops .sf-shop'));
  const details = document.getElementById('sf-detail-record');
  const displays = {'Hats, caps and furs':'hats', 'Boots and shoes':'boots', 'Warehouse':'crates', 'Goods entrance':'crates'};
  let first = 0;

  function draw() {
    const index = address.selectedIndex;
    const edition = year.value;
    first = Math.max(0, Math.min(index - 1, rows.length - shops.length));
    shops.forEach((button, slot) => {
      const row = rows[first + slot];
      const entries = row.editions[edition] || [];
      const vacant = entries.some(entry => entry.trade === 'Explicit vacancy');
      const text = vacant ? 'Shop unoccupied' : entries.length
        ? entries[0].name.split(' · ')[0] + (entries.length > 1 ? ' + more' : '') : 'No listing';
      button.dataset.display = displays[entries[0]?.trade] || '';
      button.dataset.state = vacant ? 'vacant' : entries.length ? 'occupied' : 'unknown';
      button.querySelector('.sf-sign').textContent = text;
      button.querySelector('.sf-number').textContent = row.number;
      button.setAttribute('aria-label', row.number + ' Upper Water, ' + text);
      button.setAttribute('aria-pressed', String(first + slot === index));
      // A street number keeps its architectural palette as it moves through the viewport.
      button.dataset.paint = (first + slot) % 3;
    });
    const row = rows[index];
    document.getElementById('sf-detail-address').textContent = row.number + ' Upper Water · ' + edition;
    details.replaceChildren();
    const entries = row.editions[edition] || [];
    if (!entries.length) {
      details.textContent = 'No listing transcribed for this exact address in this edition.';
    }
    const tool = new URL('https://coolcode.ca/shopfrontdiary/');
    tool.search = new URLSearchParams({city:'Halifax', address:row.number+' Upper Water', edition});
    tool.hash = 'history';
    document.getElementById('sf-record').href = tool;
    const original = document.getElementById('sf-official');
    if (entries.length) {
      original.href = entries[0].source;
      original.textContent = edition+' directory scan · '+entries[0].page;
    } else {
      const example = rows.find(item => item.editions[edition]?.length);
      original.href = example.editions[edition][0].source.split('#')[0];
      original.textContent = 'Browse the '+edition+' directory scan';
    }
    entries.forEach(entry => {
      const line = document.createElement('p');
      const who = document.createElement('strong');
      who.textContent = entry.name;
      const scan = document.createElement('a');
      scan.href = entry.source;
      scan.textContent = entry.page;
      line.append(who, ' · ' + entry.trade + ' · ', scan);
      details.append(line);
    });
    back.disabled = index === 0;
    next.disabled = index === rows.length - 1;
  }
  function select(index) {
    address.selectedIndex = index;
    draw();
  }
  back.addEventListener('click', () => select(address.selectedIndex - 1));
  next.addEventListener('click', () => select(address.selectedIndex + 1));
  shops.forEach((button, slot) => {
    button.disabled = false;
    button.addEventListener('click', () => select(first + slot));
  });
  year.disabled = address.disabled = false;
  year.addEventListener('change', draw);
  address.addEventListener('change', draw);
  draw();
})();
