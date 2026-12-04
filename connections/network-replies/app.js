(async () => {
  const root = document.querySelector('#explorer');
  const el = (tag,text,id) => {
    const n = document.createElement(tag);
    if (text !== undefined) n.textContent = text;
    if (id) n.id = id;
    return n;
  };
  const link = (text,href) => Object.assign(el('a',text),{href});
  const label = (text,control,id) => Object.assign(el('label',text,id),{htmlFor:control.id});
  const get = async url => {
    const r = await fetch(url);
    if (!r.ok) throw Error(url);
    return r.json();
  };
  const fmt = n => n.toLocaleString('en-CA');
  const failure = () => showComparison('Could not load this comparison.', 'Try another capture or open the individual tools above.');
  document.head.append(Object.assign(el('link'),{rel:'stylesheet',href:'chart.css'}));
  root.textContent = 'Reading saved tests and the Canadian network directory…';
  try {
    const [{compare,historyURL},index,networks,routes,status] = await Promise.all([
      import('./model.mjs'),get('/atlas-canada/data/index.json'),
      ...['networks','routes','status'].map(k => get('/asn-canada/data/'+k+'.json'))
    ]);
    const captures = index.captures.filter(c => /^runs\/[\w-]+\.json$/.test(c.file)).sort((a,b) => b.at.localeCompare(a.at));
    if (!captures.length) throw Error('No captures');
    const date = el('select',undefined,'nr-date'), panel = el('div');
    for (const c of captures) date.add(new Option(c.at.replace('T',' ').replace('Z',' UTC'),c.id));
    root.replaceChildren(label('Saved internet tests',date,'nr-date-label'),date,
      el('p','Canadian registration list '+status.registry+' · IPv4 routes '+status.v4+' · Minimum '+status.min_peers+' reporting peers'),panel);
    let version = 0;
    async function load() {
      const ticket = ++version;
      const q = new URLSearchParams(location.search);
      const capture = captures.find(c => c.id === q.get('capture')) || captures[0];
      date.value = capture.id;
      panel.replaceChildren();
      showComparison('Matching replies…');
      try {
        const run = await get('/atlas-canada/data/'+capture.file);
        if (ticket !== version) return;
        const {groups,total,matched} = compare(run.traces,networks,routes);
        showComparison(matched+' of '+total+' eligible tests had a reply labelled with a Canadian network number.',
          groups.length+' matching networks. Each bar shows how many of the '+total+' tests included that network. The same test can appear in several bars.');
        if (q.has('capture') && q.get('capture') !== capture.id) panel.append(el('p','That capture is unavailable. Showing the latest saved tests.'));
        if (!groups.length) return;
        const grid = el('div',undefined,'nr-grid'), left = el('section'), list = el('div',undefined,'nr-list');
        const detail = el('section',undefined,'nr-detail');
        detail.setAttribute('aria-label','Selected network and reply');
        left.append(el('h2','Tests by network'),el('p','Select a network. A full bar represents all '+total+' eligible tests.'),list);
        grid.append(left,detail); panel.append(grid);
        const title = g => g.asn+' · '+((g.name || '').split(' - ').slice(1).join(' - ') || g.name || 'Unnamed network');
        function select(g,preferred) {
          for (const button of list.children) button.setAttribute('aria-pressed',String(button.value === g.asn));
          const ips = [...g.ips.values()].sort((a,b) => b.tests.size-a.tests.size);
          const ip = el('select',undefined,'nr-ip'), evidence = el('div');
          for (const row of ips) ip.add(new Option(row.ip+' · '+row.tests.size+(row.tests.size===1?' test':' tests'),row.ip));
          if (g.ips.has(preferred)) ip.value = preferred;
          detail.replaceChildren(el('h2',title(g)),
            el('strong',g.tests.length+' of '+total+' tests included this network label'),
            el('p',fmt(ips.length)+' distinct replying IPv4 '+(ips.length===1?'address':'addresses')+' in these tests. The directory counts '+fmt(g.addresses)+' addresses across this network’s visible IPv4 ranges. Those ranges can include unused addresses.'),
            link('Explore '+g.asn+' in ASN Canada','/asn-canada/?network='+g.id),
            label('Choose a reply address',ip),ip,evidence);
          function inspect() {
            const r = g.ips.get(ip.value);
            const params = new URLSearchParams({capture:capture.id,asn:g.asn,ip:r.ip});
            history.replaceState(null,'','?'+params);
            const summary = r.prefix ? 'The most specific range listed for '+g.asn+' that includes this address is '+r.prefix+'.'
              : 'No covering range appears for this network in the separate directory snapshot. You can still investigate the address.';
            const tests = el('ol');
            for (const t of r.tests) {
              const path = '/atlas-canada/#'+new URLSearchParams({capture:capture.id,measurement:t.measurement,probe:t.probe});
              const li = el('li');
              li.append(link('Probe '+t.probe+' → '+(t.target_label || t.target || 'Destination').split(' (')[0],path),' · '+(t.reached?'Reached destination':'Destination reply unconfirmed'));
              tests.append(li);
            }
            const note = el('p');
            note.append(link('See all Canadian matches for '+r.ip,'/asn-canada/#ip='+r.ip));
            evidence.replaceChildren(el('p',summary),note,
              link('Who announced '+(r.prefix || r.ip)+' that week?',historyURL(r.prefix || r.ip,capture.at)),
              el('p','Opens Route Archaeologist and requests routing history from RIPEstat.'),
              el('h3','Follow the individual tests'),tests,link('Link to this reply','?'+params));
          }
          ip.onchange = inspect;
          inspect();
        }
        for (const g of groups) {
          const button = el('button'), track = el('span'), bar = el('i');
          button.value = g.asn;
          button.setAttribute('aria-label',title(g)+', '+g.tests.length+' of '+total+' tests');
          button.setAttribute('aria-controls',detail.id);
          bar.style.width = (100*g.tests.length/total)+'%';
          track.append(bar);
          button.append(el('strong',String(g.tests.length)),title(g),track);
          button.onclick = () => select(g);
          list.append(button);
        }
        const requested = groups.find(g => g.asn === q.get('asn'));
        if (q.has('asn') && (!requested || (q.has('ip') && !requested.ips.has(q.get('ip')))))
          panel.prepend(el('p','That reply selection is unavailable. Showing an available match.'));
        select(requested || groups[0],q.get('ip'));
        list.scrollTop = list.querySelector('[aria-pressed=true]').getBoundingClientRect().top-list.getBoundingClientRect().top;
      } catch { if (ticket === version) { panel.replaceChildren(); failure(); } }
    }
    date.onchange = () => {
      history.pushState(null,'','?'+new URLSearchParams({capture:date.value}));
      load();
    };
    window.addEventListener('popstate',load);
    await load();
  } catch { root.replaceChildren(); failure(); }
})();
