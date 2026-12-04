(() => {
  const rows = JSON.parse(document.getElementById('sf-data').textContent);
  const year = document.getElementById('sf-year');
  const address = document.getElementById('sf-address');
  const back = document.getElementById('sf-prev');
  const next = document.getElementById('sf-next');
  const shops = Array.from(document.querySelectorAll('#sf-shops .sf-shop'));
  const details = document.getElementById('sf-detail-record');
  const displays = {'Hats, caps and furs':'hats', 'Hats and caps':'hats', 'Boots and shoes':'boots', 'Warehouse':'crates', 'Goods entrance':'crates',
    'Stationers':'books', 'Lunch rooms':'dining', 'Restaurant':'dining', 'Refreshment and oyster saloon':'dining'};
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
        ? entries[0].name.split(' · ')[0] + (entries.length > 1 ? ' + more' : '') : 'No exact entry';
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
    for (const option of year.options) {
      const date = option.value;
      const column = document.createElement('div');
      column.className = 'sf-edition';
      column.dataset.current = String(date === edition);
      const jump = document.createElement('button');
      jump.type = 'button';
      jump.textContent = date;
      jump.disabled = date === edition;
      jump.setAttribute('aria-label', (jump.disabled ? 'Street shown in ' : 'Show the street in ') + date);
      jump.addEventListener('click', () => {
        year.value = date;
        draw();
        year.focus({preventScroll:true});
      });
      column.append(jump);
      const listings = row.editions[date] || [];
      if (!listings.length) {
        const note = document.createElement('p');
        note.textContent = 'No exact entry in this transcription. Occupancy is unknown.';
        column.append(note);
        // A directory can group several numbers under one listing. Offer the
        // overlapping range without assuming the premises were identical.
        const [lo, hi = lo] = row.number.split('–').map(Number);
        rows.forEach((other, i) => {
          const [a, b = a] = other.number.split('–').map(Number);
          if (a <= hi && b >= lo && other.editions[date]?.length) {
            const related = document.createElement('button');
            related.type = 'button';
            related.className = 'sf-related';
            related.textContent = 'See listing for ' + other.number;
            related.addEventListener('click', () => {
              year.value = date;
              select(i);
              address.focus({preventScroll:true});
            });
            column.append(related);
          }
        });
      }
      listings.forEach(entry => {
        const line = document.createElement('p');
        const who = document.createElement('strong');
        who.textContent = entry.name;
        const scan = document.createElement('a');
        scan.href = entry.source;
        scan.textContent = entry.page;
        scan.setAttribute('aria-label', date + ' directory, ' + entry.page);
        line.append(who, entry.trade === 'Explicit vacancy' ? 'The directory marks this shop as vacant.' : entry.trade,
          document.createElement('br'), scan);
        column.append(line);
      });
      details.append(column);
    }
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
    button.addEventListener('click', () => {
      select(first + slot);
      // The selected doorway may have moved to the centre of the street.
      shops[address.selectedIndex - first].focus({preventScroll:true});
    });
  });
  // Include the evidence on paper and restore the reader’s choice afterwards.
  const story = document.getElementById('sf-story');
  let openedForPrint = false;
  window.addEventListener('beforeprint', () => {
    if (!story.open && !document.getElementById('dd-shopfronts').hidden) {
      openedForPrint = true;
      story.open = true;
    }
  });
  window.addEventListener('afterprint', () => {
    if (openedForPrint) story.open = false;
    openedForPrint = false;
  });
  const stops = document.getElementById('sf-stops');
  stops.append('Visit');
  for (const [number, label] of [['80','Hat shop'],['44–46','Oyster saloon'],['26–28','Hotel'],['64','Stationers']]) {
    const index = rows.findIndex(row => row.number === number);
    if (index < 0) continue;
    const link = document.createElement('button');
    link.type = 'button';
    link.textContent = label;
    link.addEventListener('click', () => {
      year.selectedIndex = 0;
      select(index);
      shops.find(button => button.getAttribute('aria-pressed') === 'true').focus();
    });
    stops.append(link);
  }
  stops.hidden = false;
  year.disabled = address.disabled = false;
  year.addEventListener('change', draw);
  address.addEventListener('change', draw);
  draw();
})();
