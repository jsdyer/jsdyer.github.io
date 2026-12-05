(() => {
  const node = id => document.getElementById('oil-' + id);
  const stage = node('stage');
  if (!stage) return;
  const buttons = [...node('modes').querySelectorAll('button')];
  const modes = buttons.map(button => button.dataset.oil);
  const labels = buttons.map(button => button.querySelector('span').textContent);
  const rows = [...node('sources').querySelectorAll('tbody tr')].map(row => ({
    year: row.cells[0].textContent,
    url: row.querySelector('a').href,
    shares: [...row.cells].slice(1).map(cell => Number.parseInt(cell.textContent, 10))
  }));
  let chosen = rows.at(-1), focus = -1;
  const svg = 'http://www.w3.org/2000/svg';
  const marks = Array.from({length: 100}, (_, i) => {
    const mark = document.createElementNS(svg, 'use');
    mark.setAttribute('x', i % 10 * 25);
    mark.setAttribute('y', Math.floor(i / 10) * 27);
    node('marks').append(mark);
    return mark;
  });

  const yearButtons = rows.map(row => {
    const button = document.createElement('button');
    button.type = 'button';
    button.textContent = row.year;
    button.addEventListener('click', () => {
      chosen = row;
      draw();
    });
    node('years').append(button);
    return button;
  });
  const history = rows.map(row => {
    const link = document.createElement('a');
    link.href = row.url;
    link.setAttribute('aria-label', row.year + ' Canada Energy Regulator report. ' +
      labels.map((label, i) => label + ' ' + row.shares[i] + '%').join(', '));
    const track = document.createElement('span');
    track.className = 'oil-track';
    track.setAttribute('aria-hidden', 'true');
    const segments = modes.map((mode, i) => {
      const part = document.createElement('i');
      part.dataset.oil = mode;
      part.style.width = row.shares[i] + '%';
      track.append(part);
      return part;
    });
    const amount = document.createElement('b');
    link.title = 'Open the original report for ' + row.year;
    link.append(row.year, track, amount);
    node('history').append(link);
    return {segments, amount, link};
  });

  function draw() {
    let index = 0;
    yearButtons.forEach((button, i) => button.setAttribute('aria-pressed', String(rows[i] === chosen)));
    buttons.forEach((button, i) => {
      button.setAttribute('aria-pressed', String(i === focus));
      button.querySelector('strong').textContent = chosen.shares[i];
      for (let n = 0; n < chosen.shares[i]; n++) {
        const mark = marks[index++];
        mark.setAttribute('href', '#oil-' + modes[i]);
        mark.dataset.oil = modes[i];
        mark.classList.toggle('oil-muted', focus >= 0 && i !== focus);
      }
    });
    node('caption').textContent = chosen.year + ' · Each barrel represents about 1% of Canadian crude exports.';
    const report = node('report');
    report.href = chosen.url;
    report.textContent = 'Regulator figures for ' + chosen.year + ' ↗';
    report.hidden = false;
    node('reset').setAttribute('aria-pressed', String(focus < 0));
    node('series').textContent = focus < 0 ? 'Exports by year' : labels[focus] + ' share by year';
    history.forEach(({segments, amount, link}, i) => {
      link.classList.toggle('oil-current', rows[i] === chosen);
      segments.forEach((part, j) => { part.hidden = focus >= 0 && j !== focus; });
      amount.textContent = focus < 0 ? '' : rows[i].shares[focus] + '%';
    });
    if (focus < 0) {
      const [pipe, ship, rail] = chosen.shares;
      node('reading').textContent = 'In ' + chosen.year + ', about ' + pipe + ' in 100 barrels left by pipeline, ' +
        ship + ' by ship and ' + rail + ' by rail. Pick a route to highlight its share.';
    } else {
      const other = chosen === rows[0] ? rows.at(-1) : rows[0];
      const [a, b] = chosen.year < other.year ? [chosen, other] : [other, chosen];
      const from = a.shares[focus], to = b.shares[focus];
      const change = from === to ? 'held at ' + from + '% in both ' + a.year + ' and ' + b.year :
        (to > from ? 'rose' : 'fell') + ' from ' + from + '% in ' + a.year + ' to ' + to + '% in ' + b.year;
      node('reading').textContent = labels[focus] + ' share ' + change + '. Each bar below spans a full 100%.';
    }
  }

  buttons.forEach((button, i) => button.addEventListener('click', () => {
    focus = focus === i ? -1 : i;
    draw();
  }));
  node('reset').addEventListener('click', () => { focus = -1; draw(); });
  node('marks').addEventListener('click', event => {
    const i = modes.indexOf(event.target.dataset.oil);
    if (i !== -1) buttons[i].click();
  });
  draw();
  node('sources').open = false;
  stage.hidden = false;
})();
