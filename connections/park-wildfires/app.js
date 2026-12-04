(async () => {
  const root = document.getElementById('explorer');
  const get = async path => {
    const response = await fetch(path);
    if (!response.ok) throw Error(path);
    return response.json();
  };
  const fmt = n => n.toLocaleString('en-CA');
  const jasper = 'Jasper National Park';
  const display = v => Number.isFinite(v) ? fmt(v) :
    ({UR:'Unable to report', TC:'Temporarily closed', Blank:'Blank in source'})[v] || 'Unavailable';
  const esc = s => String(s).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;');
  root.textContent = 'Loading Jasper fire maps and annual visits…';
  try {
    const [map, visits, status] = await Promise.all(['/firefootprints/data/jasper-ab.json',
      '/parkvisits/data/edition.json','/firefootprints/data/status.json'].map(get));
    const fires = map.records.filter(r => r.cause !== 'Prescribed burn' &&
      visits.years.some(y => parseInt(y) === r.year)).sort((a,b) => b.ha-a.ha);
    const parks = Object.keys(visits.sites).filter(p => p !== jasper && p.includes('National Park')).sort();
    if (!fires.length || !visits.sites[jasper]) throw Error('Missing Jasper data');
    root.innerHTML = '<div class="grid"><label>Mapped fire near Jasper, largest first<select id="fire-choice"></select></label><label>Compare visits with<select id="park-choice"></select></label></div><div id="attendance" aria-live="polite"></div>';
    const [fire, park] = root.querySelectorAll('select');
    const params = new URLSearchParams(location.search);
    for (const r of fires) fire.add(new Option(r.year+' · '+(r.name || r.ref)+' · '+(Number.isFinite(r.ha) ? fmt(Math.round(r.ha*10)/10)+' ha' : 'unknown area'),r.ref));
    for (const p of parks) park.add(new Option(p,p));
    fire.value = [params.get('fire'),'PC-2024-2024JA010',fires[0].ref].find(id => fires.some(r=>r.ref===id));
    park.value = [params.get('park'),'Banff National Park',parks[0]].find(p=>parks.includes(p));
    function render(update) {
      const r = fires.find(f => f.ref === fire.value);
      const years = visits.years.filter(y => Math.abs(parseInt(y)-r.year)<=3);
      const anchor = years.find(y => parseInt(y)===r.year);
      const prior = years.find(y => parseInt(y)===r.year-1);
      const a = visits.sites[jasper], b = visits.sites[park.value];
      const max = Math.max(1,...years.flatMap(y=>[a[y],b[y]]).filter(Number.isFinite));
      function cell(n, colour) {
        const bar = Number.isFinite(n) ? '<div aria-hidden="true" style="height:.55rem;background:'+colour+';width:'+100*n/max+'%"></div>' : '';
        return '<td>'+display(n)+bar+'</td>';
      }
      function change(y) {
        if (!Number.isFinite(a[y]) || !Number.isFinite(a[prior]) || !a[prior]) return 'Unavailable';
        const pct = (a[y]/a[prior]-1)*100;
        return (pct>0?'+':'')+pct.toFixed(1)+'%';
      }
      const after = visits.years.find(y=>parseInt(y)===r.year+1);
      const pct = change(anchor);
      showComparison(pct==='Unavailable' ? 'No comparable pair of Jasper attendance totals for this fire.' :
        'Jasper visits '+(pct.startsWith('-')?'fell '+pct.slice(1):pct.startsWith('+')?'rose '+pct.slice(1):'were unchanged at the displayed precision')+' in '+anchor+' compared with '+prior+'.',
        [prior,anchor,after].filter(Boolean).map(y=>y+' · '+display(a[y])).join('   /   ')+'. These are full fiscal years. The fire is one of several possible influences.');
      const query = new URLSearchParams({first:jasper,second:park.value,year:anchor});
      root.querySelector('#attendance').innerHTML = `
        <p><a href="/firefootprints/places/jasper-ab/#record-${Number(r.index)}">${esc(r.name || r.ref)} on the fire map</a> · ${r.year} · ${esc(r.cause)} · ${r.inside?'Includes the Jasper reference point':fmt(Math.round(r.m))+' m from the Jasper reference point'}.</p>
        <h3>Visits around ${r.year}</h3>
        <p>Each bar uses the same scale. The last column compares Jasper with ${prior || 'the preceding fiscal year'}. Fiscal years run from April through March.</p>
        <div style="overflow:auto" tabindex="0" role="region" aria-label="Annual park visits"><table><thead><tr><th>Fiscal year and source</th><th>Jasper</th><th>${esc(park.value)}</th><th>Jasper vs. ${prior || 'prior year'}</th></tr></thead>
        <tbody>${years.map(y=>'<tr><th scope="row"><a href="'+esc(visits.sources[y])+'">'+esc(y)+'</a>'+(y===anchor?' · Fire year':'')+'</th>'+cell(a[y],'#08786e')+cell(b[y],'#486da5')+'<td>'+change(y)+'</td></tr>').join('')}</tbody></table></div>
        <p><a href="/parkvisits/?${esc(query)}">See the full attendance history for both parks</a></p>
        <small>Fire archive checked ${esc(status.checked)} · Attendance retrieved ${esc(visits.retrieved)}. The table shows up to three fiscal years on either side where the series extends that far.</small>`;
      if (update) history.replaceState(null,'','?'+new URLSearchParams({fire:fire.value,park:park.value}));
    }
    root.addEventListener('change',()=>render(true));
    render(false);
  } catch {
    root.innerHTML = 'The comparison could not load. Open the <a href="/firefootprints/places/jasper-ab/">Jasper fire map</a> and <a href="/parkvisits/places/jasper-national-park/">park attendance history</a> separately.';
  }
})();
