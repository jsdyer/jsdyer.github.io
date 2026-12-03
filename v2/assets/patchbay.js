(() => {
  const panel = document.getElementById('dd-patchbay');
  if (!panel) return;
  const el = key => panel.querySelector('#pb-' + key);
  const data = JSON.parse(el('data').textContent);
  const exchange = el('exchange'), slider = el('date'), ports = el('ports');
  const size = 8;
  let page = 0, selected = 0;
  const labels = {both:'Both editions', new:'Later only', gone:'Earlier only', off:'Other edition'};
  const state = (mask, bit) => (mask & 1) ? (mask & bit ? 'both' : 'gone') : (mask & bit ? 'new' : 'off');
  const snapshot = day => 'https://data.caida.org/datasets/peeringdb-v2/'+
    day.slice(0,7).replace('-','/')+'/peeringdb_2_dump_'+day.replaceAll('-','_')+'.json';
  function draw() {
    const dateIndex = Number(slider.value), bit = 1 << dateIndex;
    const board = data.exchanges[exchange.value], end = data.dates[dateIndex];
    const bounds = Math.ceil(board.ports.length / size), totals = {both:0, new:0, gone:0, off:0};
    for (const record of board.ports) totals[state(record[2],bit)]++;
    const start = page * size;
    const buttons = board.ports.slice(start,start+size).map(([asn,name,mask],i) => {
      const button = document.createElement('button'), socket = document.createElement('i'), number = document.createElement('span');
      button.type = 'button';
      button.className = 'pb-port';
      button.dataset.state = state(mask,bit);
      button.dataset.asn = String(asn);
      button.dataset.index = String(start+i);
      button.setAttribute('aria-label', 'AS'+asn+' · '+name+' · '+labels[button.dataset.state]);
      button.setAttribute('aria-pressed', String(start+i===selected));
      socket.setAttribute('aria-hidden','true');
      number.textContent = 'AS'+asn;
      button.append(socket,number);
      return button;
    });
    ports.replaceChildren(...buttons);
    el('rack-page').textContent = 'Panel '+(page+1)+' of '+bounds;
    el('title').textContent = board.names[dateIndex];
    el('stamp').textContent = end;
    slider.setAttribute('aria-valuetext',end);
    el('total').textContent = totals.both + totals.new;
    el('initial').textContent = totals.both + totals.gone;
    el('join').textContent = totals.new;
    el('leave').textContent = totals.gone;
    const record = board.ports[selected];
    el('detail').textContent = record[1]+' · AS'+record[0]+' · '+labels[state(record[2],bit)];
    el('back').disabled = page===0;
    el('next').disabled = page===bounds-1;
    const link = new URL('https://coolcode.ca/ix-ledger/');
    link.search = new URLSearchParams({exchange:exchange.value,from:data.dates[0],to:end});
    el('record').href = link.href;
    el('earlier').href = snapshot(data.dates[0]);
    el('later').href = snapshot(end);
    el('later').hidden = dateIndex === 0;
    const [asn,, mask] = record;
    const presence = state(mask,bit);
    const other = el('other');
    other.hidden = presence !== 'off';
    if (presence === 'off') {
      const recorded = data.dates.findLast((day, i) => mask & (1 << i));
      link.searchParams.set('from', recorded);
      link.searchParams.set('to', recorded);
      other.href = snapshot(recorded);
      el('proof-name').textContent = 'AS'+asn+' is absent from the selected snapshots. Its network row is from '+recorded+'.';
    } else {
      const days = [...new Set([...(mask & 1 ? [data.dates[0]] : []), ...(mask & bit ? [end] : [])])];
      el('proof-name').textContent = 'AS'+asn+' is listed on '+days.join(' and ')+'.';
    }
    link.searchParams.set('query','AS'+asn);
    link.hash = 'records';
    el('asn-record').href = link.href;
  }
  ports.addEventListener('click',event => {
    const button = event.target.closest('button[data-index]');
    if (!button) return;
    selected = Number(button.dataset.index);
    draw();
    ports.querySelector('[aria-pressed="true"]').focus({preventScroll:true});
  });
  exchange.addEventListener('change',() => {page=0; selected=0; draw();});
  slider.addEventListener('input',draw);
  for (const [key,delta] of [['back',-1],['next',1]]) {
    el(key).addEventListener('click',() => {page+=delta; selected=page*size; draw();});
  }
  exchange.disabled = false;
  slider.disabled = false;
  draw();
})();
