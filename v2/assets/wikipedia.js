(() => {
  const panel = document.getElementById('dd-wikipedia');
  if (!panel) return;
  const file = new URL('records/wikipedia.json', document.currentScript.src);
  const field = id => panel.querySelector('#wk-' + id);
  const week = field('week'), lang = field('lang'), day = field('day'), pin = field('pin');
  const board = field('board'), trail = field('trail');
  const reduced = matchMedia('(prefers-reduced-motion: reduce)');
  const format = new Intl.DateTimeFormat('en-CA',{month:'short',day:'numeric',year:'numeric',timeZone:'UTC'});
  let archive, windowData, data;
  function rowAt(rows,id) { return rows?.find(row => row[0] === id); }
  function make(tag, text) {
    const node = document.createElement(tag);
    node.textContent = text;
    return node;
  }
  function draw(animate = false) {
    const index = Number(day.value), id = pin.value === '' ? -1 : Number(pin.value);
    const date = windowData.dates[index], position = rowAt(data.rows[index], id);
    const label = format.format(new Date(date + 'T00:00:00Z'));
    day.setAttribute('aria-valuetext',label);
    field('date').textContent = label;
    field('date').dateTime = date;
    const previousPositions = new Map();
    if (animate && !reduced.matches) {
      for (const item of board.querySelectorAll('button[data-id]')) {
        previousPositions.set(item.dataset.id,item.getBoundingClientRect().top);
      }
    }
    const items = (data.rows[index] || []).slice(0,5).map(([identifier,rank]) => {
      const title = data.titles[identifier], old = rowAt(data.rows[index-1],identifier);
      const delta = old ? old[1]-rank : null;
      const change = delta === null ? '—' : delta === 0 ? '·' : (delta > 0 ? '↑ ' : '↓ ') + Math.abs(delta);
      const li = document.createElement('li'), button = document.createElement('button');
      button.type = 'button';
      button.dataset.id = String(identifier);
      button.setAttribute('aria-pressed',String(identifier === id));
      button.setAttribute('aria-label','Pin ' + title + ', source rank ' + rank);
      button.append(make('b','#'+rank),make('span',title),make('small',change));
      li.append(button);
      return li;
    });
    if (!items.length) {
      const empty = make('li',data.rows[index] === null ? 'No saved country report for this date.' :
        'No ' + (lang.value === 'fr' ? 'French' : 'English') + ' articles in this day’s saved list.');
      empty.className = 'wk-empty';
      items.push(empty);
    }
    const wasFocused = board.contains(document.activeElement);
    board.replaceChildren(...items);
    const active = board.querySelector('[aria-pressed=true]');
    if (wasFocused && active) active.focus({preventScroll:true});
    if (animate && !reduced.matches) {
      for (const button of board.querySelectorAll('button')) {
        const oldTop = previousPositions.get(button.dataset.id);
        const offset = oldTop === undefined ? 0 : oldTop-button.getBoundingClientRect().top;
        button.animate([{opacity:oldTop === undefined ? .2 : .8, transform:'translateY('+offset+'px)'},{opacity:1,transform:'translateY(0)'}],
          {duration:220,easing:'ease-out'});
      }
    }
    const buttons = windowData.dates.map((d,i) => {
      const p = rowAt(data.rows[i],id), b = document.createElement('button');
      b.type = 'button';
      b.dataset.day = String(i);
      b.setAttribute('aria-pressed',String(i === index));
      const result = p ? 'rank '+p[1] : data.rows[i] === null ? 'no report' : 'outside saved list';
      b.setAttribute('aria-label',d+', '+result);
      b.append(make('small',String(Number(d.slice(-2)))),make('b',p ? '#'+p[1] : '—'));
      return b;
    });
    const trailFocused = trail.contains(document.activeElement);
    trail.replaceChildren(...buttons);
    if (trailFocused) buttons[index].focus({preventScroll:true});
    field('detail').textContent = position ?
      'Source rank #'+position[1]+' · Pageviews upper bound '+position[2].toLocaleString('en-CA')+'.' :
      (data.rows[index] === null ? 'No saved country report for this day.' : 'The pinned article is outside this day’s saved list.');
    const title = data.titles[id], project = lang.value + '.wikipedia';
    const previous = rowAt(data.rows[index-1],id);
    const movement = previous && position ? ' Previous daily rank #' + previous[1] +
      ', current rank #' + position[1] + '.' : '';
    field('key').textContent = title ? date + ' UTC · ' + project + ' · ' + title + '.' +
      (position ? movement :
        ' No matching entry in the saved list for this selection.') :
      date + ' UTC · ' + project + ' · No article is available for this selection.';
    field('source').href = 'https://wikimedia.org/api/rest_v1/metrics/pageviews/top-per-country/CA/all-access/' + date.replaceAll('-','/');
    const query = new URLSearchParams({date,view:'country'});
    if (title) {
      query.set('language',lang.value);
      query.set('q',title);
    }
    field('link').href = 'https://coolcode.ca/canadapulse/?' + query;
    field('link').textContent = title ? 'Check this article in Canada Pulse' : 'Check this day in Canada Pulse';
  }
  function language() {
    data = windowData.languages[lang.value];
    pin.replaceChildren(...data.titles.map((t,i) => new Option(t,i)));
    const first = data.rows[Number(day.value)]?.[0]?.[0];
    if (first !== undefined) pin.value = String(first);
    pin.disabled = !data.titles.length;
    draw();
  }
  function selectWeek() {
    windowData = archive.windows[Number(week.value)];
    day.max = String(windowData.dates.length - 1);
    day.value = String(windowData.pivot);
    language();
  }
  async function activate() {
    if (panel.hidden) return;
    observer.disconnect();
    try {
      const response = await fetch(file);
      if (!response.ok) throw Error();
      archive = await response.json();
      week.replaceChildren(...archive.windows.map((w,i) => new Option(w.name + ' · ' + w.dates[w.pivot].slice(0,4),i)));
      week.disabled = lang.disabled = day.disabled = false;
      week.addEventListener('change',selectWeek);
      lang.addEventListener('change',language);
      day.addEventListener('input',() => draw(true));
      pin.addEventListener('change',() => draw());
      board.addEventListener('click',e => {
        const target = e.target.closest('[data-id]');
        if (target) {pin.value = target.dataset.id; draw();}
      });
      trail.addEventListener('click',e => {
        const target = e.target.closest('[data-day]');
        if (target) {day.value = target.dataset.day; draw(true);}
      });
      selectWeek();
    } catch {
      field('legend').textContent = 'Additional saved dates could not load. The dated source below remains available.';
    }
  }
  const observer = new MutationObserver(activate);
  observer.observe(panel,{attributes:true,attributeFilter:['hidden']});
  activate();
})();
