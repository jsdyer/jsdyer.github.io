(async () => {
  const root = document.getElementById('explorer');
  const get = async path => {
    const res = await fetch(path);
    if (!res.ok) throw Error(path);
    return res.json();
  };
  const esc = s => String(s).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;');
  const key = (province,name) => province+'|'+name.trim().normalize('NFC').toLowerCase();
  const date = s => /^\d{4}-\d\d-\d\d$/.test(s);
  const params = new URLSearchParams(location.search);
  root.textContent = 'Matching provincial notice names to census subdivisions…';
  try {
    const [index,census] = await Promise.all([get('/waternotice/data/index.json'),get('/census-lens/data/edition.json')]);
    const id = index.captures.some(c=>c.id===params.get('capture')) ? params.get('capture') : index.latest;
    const capture = await get('/waternotice/data/captures/'+encodeURIComponent(id)+'.json');
    const candidates = new Map(), matches = new Map();
    for (const [code,[name,level,province]] of Object.entries(census.places)) {
      if (level !== 'Census subdivision') continue;
      const k = key(province,name.split(',')[0]);
      candidates.set(k,candidates.has(k) ? null : code);
    }
    let matched = 0;
    for (const notice of capture.records) {
      const name = notice.province==='NS' ? notice.name.split(' · ')[0] : notice.name;
      const code = candidates.get(key(notice.province,name));
      if (!code) continue;
      if (!matches.has(code)) matches.set(code,{code,province:notice.province,name,profile:census.places[code],rows:[],dates:new Set()});
      const m = matches.get(code);
      m.rows.push(notice);
      if (date(notice.issued)) m.dates.add(notice.issued);
      matched++;
    }
    const all = Array.from(matches.values()).sort((a,b)=>b.dates.size-a.dates.size || a.name.localeCompare(b.name));
    if (!all.length) throw Error('No matched communities');
    const count = all.filter(m=>m.dates.size>1).length;
    root.innerHTML = `
      <p>Provincial lists saved ${esc(capture.retrieved_at.slice(0,10))} · ${matched} of ${capture.records.length} records matched by name. <strong>${count} of ${all.length} matching places</strong> have two or more distinct issue dates in this edition. Coverage differs too much to rank communities by risk.</p>
      ${id!==index.latest?'<p><a href="./">Switch to the latest edition</a></p>':''}
      <div class="grid"><label>First place<select id="notice-left"></select></label><label>Second place<select id="notice-right"></select></label></div>
      <div id="profiles" aria-live="polite"></div>`;
    const [left,right] = root.querySelectorAll('select');
    for (const m of all) {
      for (const field of [left,right]) field.add(new Option(m.province+' · '+m.profile[0]+' · '+m.dates.size+' issue date'+(m.dates.size===1?'':'s'),m.code));
    }
    left.value = [params.get('left'),'2021A00051009013',all[0].code].find(k=>matches.has(k));
    right.value = [params.get('right'),...all.filter(m=>m.code!==left.value).map(m=>m.code),left.value].find(k=>matches.has(k));
    function details(m) {
      const query = new URLSearchParams({province:m.province,q:m.name,capture:id});
      return `<section class="panel"><h3>${esc(m.name)} · ${esc(m.province)}</h3>
        <p><a href="/waternotice/?${esc(query)}">Search this edition in Water Notice</a> · <a href="https://www12.statcan.gc.ca/census-recensement/2021/dp-pd/prof/details/page.cfm?Lang=E&amp;DGUIDlist=${encodeURIComponent(m.code)}">Statistics Canada profile</a></p>
        <details open><summary>Matched records (${m.rows.length})</summary>
        ${m.rows.slice().sort((a,b)=>String(b.issued).localeCompare(String(a.issued))).map(r=>`
          <p><strong>${esc(r.issued || 'Date unavailable')}</strong> · ${r.lifted?'Lifted '+esc(r.lifted):'No lifting date shown'}<br>
          ${esc(r.name)} · ${esc(r.title)} · ${esc(r.scope || '')}
          ${/^https:\/\//.test(r.url)?'<br><a href="'+esc(r.url)+'">Provincial source</a>':''}</p>`).join('')}</details></section>`;
    }
    function render(update) {
      const pair = [matches.get(left.value),matches.get(right.value)];
      showComparison(pair.map(m=>m.name+' · '+m.dates.size+' distinct issue date'+(m.dates.size===1?'':'s')).join(' versus '),
        'These are dates in the selected lists. Multiple systems can share a date, and undated records are excluded. A count of zero means no usable dates. The census covers the wider community.');
      const row = (label,fn) => '<tr><th scope="row">'+esc(label)+'</th>'+pair.map(m=>'<td>'+esc(fn(m))+'</td>').join('')+'</tr>';
      const query = new URLSearchParams({left:left.value,right:right.value});
      root.querySelector('#profiles').innerHTML = `
        <div style="overflow:auto" tabindex="0" role="region" aria-label="Water notices and community characteristics"><table>
        <thead><tr><th>Measure</th>${pair.map(m=>'<th>'+esc(m.profile[0])+' · '+esc(m.province)+'</th>').join('')}</tr></thead>
        <tbody>${row('Matched notice records',m=>m.rows.length)}${row('Distinct issue dates',m=>m.dates.size)}
        ${row('Records with a lifting date',m=>m.rows.filter(r=>r.lifted).length)}
        ${census.metrics.map(([code,label,unit],i)=>['1','6','40','57','243'].includes(code) ? row(label+' ('+unit+')',m=>{
          const n=m.profile[6][i], flag=census.flags[m.code]?.[code];
          return (Number.isFinite(n)?n.toLocaleString('en-CA'):'Unavailable')+(flag?' ('+flag+')':'');
        }) : '').join('')}</tbody></table></div>
        <p>Distinct dates count each full issue date once per place. Missing dates are skipped. A missing lifting date does not establish current status.</p>
        <p><a href="/census-lens/?${esc(query)}">Compare all census indicators and quality flags</a></p>
        <div class="grid">${pair.map(details).join('')}</div>`;
      if (update) history.replaceState(null,'','?'+query+'&capture='+encodeURIComponent(id));
    }
    root.addEventListener('change',()=>render(true));
    render(false);
  } catch {
    root.innerHTML = 'The comparison could not load matching records. Browse <a href="/waternotice/">Water Notice</a> and <a href="/census-lens/">Census Lens</a> separately.';
  }
})();
