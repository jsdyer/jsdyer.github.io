(() => {
  const byId = (id) => document.getElementById('br-' + id);
  const stories = JSON.parse(byId('data').textContent);
  const make = (tag, text) => {
    const el = document.createElement(tag);
    if (text != null) el.textContent = text;
    return el;
  };
  function buttons(id, labels, choose) {
    byId(id).replaceChildren(
      ...labels.map((label, i) => {
        const button = make('button', label);
        button.type = 'button';
        button.onclick = () => choose(i);
        return button;
      }),
    );
  }
  function press(id, selected) {
    [...byId(id).children].forEach((b, i) =>
      b.setAttribute('aria-pressed', i === selected),
    );
  }
  function openFile(index) {
    const [slug, , edition, question, comparisons] = stories[index];
    press('files', index);
    if (byId('files').scrollWidth > byId('files').clientWidth) {
      const rail = byId('files');
      const chip = rail.children[index];
      const offset = chip.getBoundingClientRect().left - rail.getBoundingClientRect().left;
      if (offset < 0 || offset + chip.offsetWidth > rail.clientWidth) rail.scrollLeft += offset - 12;
    }
    byId('choice').selectedIndex = index;
    byId('edition').textContent = edition;
    byId('question').textContent = question;
    document.querySelectorAll('#dd-buried .br-art').forEach((el, i) => {
      el.hidden = i !== index;
    });
    function draw(view) {
      press('toggle', view);
      const [metric, names, values, note, title, hash, source, url, unit] =
        comparisons[view];
      const namesOnly = slug === 'screencredits';
      if (!unit && slug === 'householdrewind') document.querySelector('#dd-buried .br-year').textContent = metric;
      const counts = ['crossingcam', 'arrivalclock', 'fireorigin', 'fraudpulse', 'foodlabledger', 'obsiledger'].includes(slug);
      const dots = slug === 'testedshelf';
      const chart = byId('chart');
      chart.replaceChildren();
      function formatValue(value) {
        if (unit) {
          const currency = unit === 'money' || unit === 'cad';
          const suffix = { pct: '%', hours: ' h', bq: ' Bq/kg' }[unit] || '';
          return (currency ? '$' : '') + value.toLocaleString('en-CA', {
            minimumFractionDigits: unit === 'cad' ? 2 : 0,
            maximumFractionDigits: unit === 'cad' ? 2 : 4,
          }) + suffix;
        }
        if (slug === 'daybudget') return value + ' min';
        if (slug === 'junkdrawer') return value + '%';
        if (slug === 'householdrewind' || slug === 'dialback') return value.toFixed(1) + '%';
        if (slug === 'plateflip') return value.toFixed(2) + ' kg';
        const plain = counts || dots || namesOnly || slug === 'evreceipts' || metric === 'Payment rows';
        return (plain ? '' : '$') + value.toLocaleString('en-CA');
      }
      names.forEach((name, i) => {
        const row = make('div');
        const label = make('div', name);
        label.append(make('strong', formatValue(values[i])));
        row.append(label);
        if (!dots && !namesOnly) {
          const track = make('div');
          track.className = 'br-track';
          const fill = make('i');
          fill.style.width = (values[i] / Math.max(...values)) * 100 + '%';
          track.append(fill);
          row.append(track);
        }
        chart.append(row);
      });
      if (dots) {
        const grid = make('div');
        grid.className = 'br-grid';
        grid.setAttribute('aria-hidden', 'true');
        values.forEach((n, i) => {
          for (let k = 0; k < n; k++) {
            const cell = make('i', i ? '−' : '+');
            if (!i) cell.className = 'br-first';
            grid.append(cell);
          }
        });
        chart.append(grid);
      }
      byId('note').textContent = note;
      byId('source').textContent = source + ' ↗';
      byId('source').href = url;
      byId('open').textContent = 'Explore ' + title + ' →';
      byId('open').href = 'https://coolcode.ca/' + ({lastpayphone:'telecompulse/',tapechange:'formatshift/',yesterdaysgroceries:'priceatlas/',junkdrawer:'householdrewind/',dialback:'atlanticdial/',parkencounters:'parkvisits/'}[slug] || '') + slug + '/' + hash;
    }
    buttons(
      'toggle',
      comparisons.map((c) => c[0]),
      draw,
    );
    draw(0);
  }
  buttons(
    'files',
    stories.map((s) => s[1]),
    openFile,
  );
  stories.forEach(([, label], index) => byId('choice').add(new Option(label, String(index))));
  byId('choice').onchange = event => {
    const index = event.target.selectedIndex;
    openFile(index);
    byId('files').children[index].scrollIntoView({block:'nearest', inline:'nearest'});
  };
  openFile(0);
})();
