(() => {
  const get = id => document.getElementById('cp-'+id);
  const {months, examples} = JSON.parse(get('data').textContent);
  const titles = ['Port Hope tree plan', 'Visa officer training'];
  const names = 'January February March April May June July August September October November December'.split(' ');
  const available = new Set(months);
  const years = Array.from(new Set(months.map(m => m.slice(0,4)))).sort();
  const date = (y,i) => y+'-'+String(i+1).padStart(2,'0');
  const label = m => names[Number(m.slice(5))-1]+' '+m.slice(0,4);
  const number = n => n.toLocaleString('en-CA');
  function element(tag, text, cls) {
    const el = document.createElement(tag);
    if (text) el.textContent = text;
    if (cls) el.className = cls;
    return el;
  }
  const controls = [...get('compare').querySelectorAll('[data-measure]')];
  const rows = examples.map((record,i) => {
    const counts = Object.entries(record.counts).filter(([,n]) => n>0);
    const [peakDate,peak] = counts.reduce((a,b) => a[1]>=b[1]?a:b);
    const line = element('div',null,'cp-row cp-'+i);
    const link = element('a',record.label);
    link.href = record.source;
    link.title = record.institution+' · '+record.reference;
    const value = element('strong'), track = element('div',null,'cp-track'), fill = element('span');
    track.setAttribute('aria-hidden','true');
    track.append(fill);
    line.append(link,value,track);
    get('bars').append(line);
    return {value,fill,peak,peakDate,months:counts.length,total:counts.reduce((n,[,v]) => n+v,0)};
  });
  function compare(metric) {
    for (const b of controls) b.setAttribute('aria-pressed',String(b.dataset.measure===metric));
    const max = Math.max(...rows.map(r => r[metric]));
    for (const r of rows) {
      r.fill.style.width = (100*r[metric]/max)+'%';
      r.value.textContent = number(r[metric])+(metric==='months'?' months':' requests');
    }
    get('result').textContent = {
      total:'The tree plan leads by total requests. Almost all of them arrived in '+label(rows[0].peakDate)+'.',
      months:'The ranking reverses. The visa records had requests in '+rows[1].months+' different months, compared with '+rows[0].months+' for the tree plan.',
      peak:'The tree plan peaked in '+label(rows[0].peakDate)+'. The busiest month for the visa records was '+label(rows[1].peakDate)+'.'
    }[metric];
  }
  for (const b of controls) b.onclick = () => compare(b.dataset.measure);
  function select(year) {
    for (const b of get('years').children) b.setAttribute('aria-pressed',String(b.value===year));
    const detail = get('detail');
    detail.replaceChildren(element('h3',year+' · Recorded copy requests'));
    examples.forEach((r,i) => {
      const line = element('p',null,'cp-'+i);
      const counts = Object.entries(r.counts).filter(([m,n]) => m.startsWith(year+'-') && n>0);
      line.append(element('strong',titles[i]),' · ');
      if (!counts.length) line.append('No count listed');
      counts.forEach(([m,n],index) => {
        const link = element('a',names[Number(m.slice(5))-1]+' · '+number(n)+(n===1?' request':' requests'));
        link.href = '/atip/atippopularity/#'+new URLSearchParams({from:m,to:m});
        link.setAttribute('aria-label',link.textContent+' for '+titles[i]+'. Rank all records in '+label(m));
        if (index) line.append(', ');
        line.append(link);
      });
      detail.append(line);
    });
    if (detail.querySelector('a')) detail.append(element('p','Select a month to rank all releases in the current index for that month. Later editions may revise counts.','cp-note'));
    const missing = names.filter((_,i) => !available.has(date(year,i)));
    if (missing.length) detail.append(element('p','Months missing from this file · '+missing.join(', '),'cp-note'));
  }
  for (const y of years) {
    const b = element('button',y);
    b.type = 'button';
    b.value = y;
    b.setAttribute('aria-controls','cp-detail');
    const columns = element('span',null,'cp-columns');
    columns.setAttribute('aria-hidden','true');
    const totals = [];
    examples.forEach((r,i) => {
      const col = element('span',null,'cp-'+i);
      let total = 0;
      names.forEach((name,j) => {
        const m = date(y,j), n = r.counts[m];
        const cell = element('i',null,!available.has(m)?'cp-missing':n?'cp-present':'');
        total += n || 0;
        cell.title = titles[i]+' · '+label(m)+' · '+(n?number(n)+' recorded':available.has(m)?'No count listed':'Unavailable');
        col.append(cell);
      });
      totals.push(titles[i]+' '+(total?number(total)+' recorded':'no count listed'));
      columns.append(col);
    });
    b.setAttribute('aria-label',y+' · '+totals.join(' · '));
    b.append(columns);
    b.onclick = () => select(y);
    get('years').append(b);
  }
  compare('total');
  select(rows[0].peakDate.slice(0,4));
  get('fallback').hidden = true;
  get('compare').hidden = false;
})();
