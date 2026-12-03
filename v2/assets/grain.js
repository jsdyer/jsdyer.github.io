(() => {
  const panel = document.getElementById('dd-grain');
  if (!panel) return;
  const file = new URL('records/grain.json', document.currentScript.src);
  const el = id => panel.querySelector('#gr-' + id);
  const province = el('province'), crop = el('crop'), year = el('year'), station = el('station');
  const svgNS = 'http://www.w3.org/2000/svg';
  const tones = ['#b8bc84','#d5ad72','#9bb59a','#d8bb89','#89aca1','#b99573','#a6b996','#c7ad80'];
  const tonnes = kg => kg > 0 && kg < 100 ? '<0.1' : (kg / 1000).toLocaleString('en-CA',{maximumFractionDigits:1});
  const label = y => y.slice(0,4) + '–' + y.slice(-2);
  let data, rows = [], total = 0;

  function split(items, x, y, w, h, cells) {
    if (!items.length) return;
    if (items.length === 1) {
      cells.push([items[0], x, y, w, h]);
      return;
    }
    const sum = items.reduce((n,item) => n + item.kg, 0);
    let left = items[0].kg, cut = 1;
    while (cut < items.length - 1 && Math.abs(left + items[cut].kg - sum / 2) < Math.abs(left - sum / 2)) {
      left += items[cut++].kg;
    }
    const f = left / sum;
    if (w >= h) {
      split(items.slice(0,cut), x, y, w*f, h, cells);
      split(items.slice(cut), x+w*f, y, w*(1-f), h, cells);
    } else {
      split(items.slice(0,cut), x, y, w, h*f, cells);
      split(items.slice(cut), x, y+h*f, w, h*(1-f), cells);
    }
  }
  const exact = value => value.toLocaleString('en-CA',{maximumFractionDigits:6});

  function showRows() {
    const slice = [province.value, crop.value, label(data.years[Number(year.value)])].join(' · ');
    el('caption').textContent = slice;
    el('rows-box').hidden = !rows.length;
    el('rows-label').textContent = 'Check the ' + rows.length + ' shipping-point source rows';
    el('rows').replaceChildren(...rows.map(row => {
      const tr = document.createElement('tr'), name = document.createElement('th');
      name.scope = 'row';
      name.textContent = row.name;
      const kt = document.createElement('td'), t = document.createElement('td');
      kt.textContent = exact(row.kg / 1e6);
      t.textContent = exact(row.kg / 1000);
      tr.append(name,kt,t);
      return tr;
    }));
  }

  function inspect() {
    const selected = rows.find(r => r.name === station.value);
    el('cells').querySelectorAll('rect').forEach(rect =>
      rect.classList.toggle('gr-selected', rect.dataset.name === station.value));
    el('tonnes').textContent = selected ? tonnes(selected.kg) + ' t' : '—';
    el('share').textContent = selected && total > 0 ?
      (100 * selected.kg / total).toFixed(2) + '% of the reported total' : 'Share unavailable';
    const key = name => province.value + '/' + name;
    const link = new URL('https://coolcode.ca/prairiegrain/');
    const lead = selected || data.stations.find(s => s.province === province.value);
    link.searchParams.set('a', key(lead.name));
    link.searchParams.set('b', key((rows.find(r => r !== lead) || lead).name));
    link.searchParams.set('crop', crop.value);
    link.searchParams.set('year', data.years[Number(year.value)]);
    link.hash = 'province-ledger';
    el('equation').textContent = !selected ? 'No source rows match this province, crop and year.' :
      !total ? 'Total deliveries were zero. No provincial share can be calculated.' :
      selected.name + ' reported ' + exact(selected.kg / 1e6) + ' kT (' + exact(selected.kg / 1000) +
      ' t). ' + exact(selected.kg / 1000) + ' t ÷ ' + exact(total / 1000) + ' t across ' +
      rows.length + ' shipping points × 100 = ' + (100 * selected.kg / total).toFixed(2) + '%.';
    el('link').href = link;
  }
  function draw() {
    const previous = station.value;
    const yi = Number(year.value), ci = data.crops.indexOf(crop.value);
    rows = [];
    for (const s of data.stations.filter(s => s.province === province.value)) {
      const values = s.years[yi] || [];
      for (let j = 0; j < values.length; j += 2) {
        if (values[j] === ci) rows.push({name:s.name, kg:values[j+1]});
      }
    }
    rows.sort((a,b) => b.kg - a.kg || a.name.localeCompare(b.name, 'en'));
    total = rows.reduce((n,r) => n+r.kg, 0);
    station.replaceChildren(...rows.map(row => new Option(row.name,row.name)));
    if (rows.some(r => r.name === previous)) station.value = previous;
    station.disabled = !rows.length;
    const cells = [];
    split(rows.filter(r => r.kg > 0), 81, 66, 376, 82, cells);
    el('cells').replaceChildren(...cells.map(([row,x,y,w,h]) => {
      const rect = document.createElementNS(svgNS,'rect');
      for (const [attr,v] of Object.entries({x,y,width:w,height:h})) rect.setAttribute(attr,v.toFixed(4));
      rect.dataset.name = row.name;
      const shade = Array.from(row.name).reduce((n,c) => n + c.charCodeAt(0), 0) % tones.length;
      rect.setAttribute('fill', tones[shade]);
      const title = document.createElementNS(svgNS,'title');
      title.textContent = row.name + ' · ' + tonnes(row.kg) + ' t';
      rect.append(title);
      return rect;
    }));
    const season = label(data.years[yi]);
    el('season').textContent = season;
    year.setAttribute('aria-valuetext',season);
    el('total').textContent = rows.length ?
      rows.length + ' shipping point' + (rows.length === 1 ? '' : 's') + ' · ' + tonnes(total) + ' t reported.' :
      'No published rows for this province, crop and year.';
    showRows();
    inspect();
  }
  async function activate() {
    if (panel.hidden) return;
    observer.disconnect();
    try {
      const response = await fetch(file);
      if (!response.ok) throw Error();
      data = await response.json();
      const regions = [...new Set(data.stations.map(s => s.province))].sort();
      province.replaceChildren(...regions.map(p => new Option(p,p)));
      province.value = 'Saskatchewan';
      crop.replaceChildren(...data.crops.map(c => new Option(c,c)));
      crop.value = 'Canola';
      year.max = data.years.length - 1;
      year.value = year.max;
      province.disabled = crop.disabled = year.disabled = false;
      [province,crop].forEach(s => s.addEventListener('change',draw));
      year.addEventListener('input',draw);
      station.addEventListener('change',inspect);
      el('cells').addEventListener('click', e => {
        const target = e.target.closest('rect[data-name]');
        if (target) { station.value = target.dataset.name; inspect(); }
      });
      draw();
    } catch {
      el('total').append(' Additional selections could not load.');
    }
  }
  const observer = new MutationObserver(activate);
  observer.observe(panel,{attributes:true,attributeFilter:['hidden']});
  activate();
})();
