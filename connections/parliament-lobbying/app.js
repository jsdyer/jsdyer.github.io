(() => {
  const root = document.getElementById('explorer');
  const $ = id => document.getElementById(id);
  const el = (tag,text='') => Object.assign(document.createElement(tag),{textContent:text});
  const link = (text,href) => Object.assign(el('a',text),{href});
  const fold = s => s.normalize('NFD').replace(/\p{M}/gu,'').toLowerCase();
  async function json(path) {
    const response = await fetch(path);
    if (!response.ok) throw Error(path);
    return response.json();
  }
  const shift = (date,n) => new Date(Date.parse(date)+n*86400000).toISOString().slice(0,10);
  const monday = date => shift(date,-((new Date(date).getUTCDay()+6)%7));
  const official = 'https://lobbycanada.gc.ca/app/secure/ocl/lrs/do/cmmLgPblcVw?comlogId=';
  root.innerHTML='<p role="status">Opening recent House debates and the federal registry…</p>';
  Promise.all([json('/hansardlines/data/corpus.json'),import('/hansardlines/model.mjs'),json('/lobbytrail/index.json')]).then(([raw,model,index])=>{
    const dates = raw.map(d=>d.date).sort();
    const start = [dates[0],index.from].sort().at(-1), end = [dates.at(-1),index.to].sort()[0];
    if (!dates.length || start>end) {root.textContent='These editions have no overlapping dates. Open the source tools to inspect each series.';return;}
    const corpus = model.prepare(raw.filter(d=>d.date>=start && d.date<=end));
    root.innerHTML=`<form id="pl-form">
      <label>Phrase in debates <input id="pl-phrase" required maxlength="180"></label>
      <label>Find an organization by name or ID <input type="search" id="pl-filter"></label>
      <label>Federal registry entry <select id="pl-org" required></select></label>
      <label>Debate measure <select id="pl-unit"><option value="count">Phrase mentions</option><option value="rate">Mentions per 10,000 words</option></select></label>
      <button>Compare by week</button></form>
      <p id="pl-status" role="status"></p><div id="pl-chart"></div>`;
    const p = new URLSearchParams(location.hash.slice(1));
    const phrase = $('pl-phrase'), org = $('pl-org'), filter = $('pl-filter'), unit = $('pl-unit');
    const status = $('pl-status'), chart = $('pl-chart');
    const entries = index.entries.map(([id,name,,aliases])=>({id:String(id),name,key:fold([id,name,...aliases].join(' '))}));
    phrase.value=p.get('q') || 'tariffs';
    if (p.get('unit')==='rate') unit.value='rate';
    function choices() {
      const terms=fold(filter.value).trim().split(/\s+/);
      org.replaceChildren(...entries.filter(r=>terms.every(t=>r.key.includes(t))).map(r=>new Option(r.name+' · '+r.id,r.id)));
    }
    choices();
    const requested = p.get('org') || '381469';
    if (entries.some(r=>r.id===requested)) org.value=requested;
    filter.oninput=choices;
    let serial=0;
    async function compare() {
      const token=++serial, id=org.value, q=phrase.value.trim(), normalized=unit.value==='rate';
      chart.replaceChildren();
      showComparison('');
      if (!id || !model.words(q).length) {status.textContent='Enter a phrase and choose a matching registry entry.';return;}
      const name=entries.find(r=>r.id===id).name;
      history.replaceState(null,'','#'+new URLSearchParams({q,org:id,unit:unit.value}));
      status.textContent='Counting mentions and loading communications…';
      try {
        const reports=(await json('/lobbytrail/data/'+(Number(id)%index.buckets)+'.json'))[id];
        if (token!==serial) return;
        if (!Array.isArray(reports)) throw Error('Missing organization');
        const result=model.search(corpus,q), weeks=new Map();
        for (let d=monday(start);d<=end;d=shift(d,7)) weeks.set(d,{from:d<start?start:d,to:shift(d,6)>end?end:shift(d,6),days:[],matches:[],reports:[]});
        for (const d of result.days) weeks.get(monday(d.date)).days.push(d);
        for (const m of result.matches) weeks.get(monday(m.date)).matches.push(m);
        for (const r of reports) if (r[0]>=start && r[0]<=end) weeks.get(monday(r[0])).reports.push(r);
        const rows=[...weeks.values()];
        for (const w of rows) {
          w.hits=w.days.reduce((s,d)=>s+d.hits,0);
          w.words=w.days.reduce((s,d)=>s+d.words,0);
          w.value=w.words ? normalized ? 10000*w.hits/w.words : w.hits : null;
        }
        const maxHits=Math.max(...rows.map(w=>w.value || 0)), maxReports=Math.max(...rows.map(w=>w.reports.length));
        const total=rows.reduce((s,w)=>s+w.reports.length,0);
        status.textContent=start+' to '+end+' · '+result.count+' mentions of “'+q+'” in '+result.days.length+' sittings · '+total+' published reports for '+name+'.';
        const comparable=rows.slice(1).map((w,i)=>[rows[i],w]).filter(([a,b])=>a.value!==null && b.value!==null);
        const rises=comparable.filter(([a,b])=>b.value>a.value && b.reports.length>a.reports.length);
        showComparison(comparable.length ? 'Both measures rose together in '+rises.length+' of '+comparable.length+' comparable week-to-week changes.' : 'No consecutive weeks with debate text to compare.',
          'Comparing '+(normalized?'mentions per 10,000 words':'mentions')+' of “'+q+'” with all reported communications for '+name+'. Weeks without sitting text are skipped. Partial weeks and late filings can affect the counts. The reports may concern other topics.');
        const links=el('p');
        links.append(link('Read debates in Hansard Lines','/hansardlines/#q='+encodeURIComponent(q)),' · ',link('Inspect the registry entry in Lobby Trail','/lobbytrail/#org='+id));
        chart.append(links,el('p','House snapshot '+dates[0]+' to '+dates.at(-1)+'. Registry edition '+index.sourceDate+' through '+index.to+'. Recent reports may be incomplete. Each colour scales to its own busiest week. Compare changes within a colour.'));
        const bar=(label,value,max,colour)=>{
          const line=el('div',label), fill=el('div');
          fill.style.cssText='height:0.65rem;border-radius:3px;margin:.25rem 0 .7rem;background:'+colour+';width:'+(max?100*value/max:0)+'%';
          line.append(fill); return line;
        };
        for (const w of rows) {
          const box=el('section');box.className='panel';
          box.append(el('h3',w.from+' – '+w.to),
            bar(w.value===null?'No sitting text available':(normalized?w.value.toFixed(2)+' mentions per 10,000 words':w.hits+' mentions')+' · '+w.days.length+' sitting'+(w.days.length===1?'':'s')+' · '+w.words.toLocaleString('en-CA')+' words',w.value,maxHits,'#147b86'),
            bar(w.reports.length+' published communication reports',w.reports.length,maxReports,'#ba622e'));
          const details=el('details');
          details.append(el('summary','Check this week’s evidence'),el('h4','House debates'));
          if (!w.matches.length) details.append(el('p',w.days.length?'No matching passages in these sittings.':'No sitting in this edition for these dates.'));
          for (const m of w.matches) {
            const line=el('p');
            line.append(link(m.date+' · '+m.speaker+' · '+m.hits+' mention'+(m.hits===1?'':'s'),m.url),' — '+model.excerpt(m.sample,q));
            details.append(line);
          }
          details.append(el('h4','Federal communications'));
          if (!w.reports.length) details.append(el('p','No published reports for this entry in this interval.'));
          for (const [date,num,institutions,subjects] of w.reports) {
            const line=el('p');
            line.append(link(date+' · Report '+num,official+num),' · '+(institutions.map(i=>index.institutions[i]).join(', ') || 'Institution unavailable')+' · '+(subjects.map(i=>index.subjects[i]).join(', ') || 'No subject listed here'));
            details.append(line);
          }
          box.append(details);chart.append(box);
        }
      } catch {if (token===serial) {chart.replaceChildren();status.textContent='These reports could not be compared. Try again or inspect the source tools.';}}
    }
    $('pl-form').oninput=()=>{
      ++serial;
      chart.replaceChildren();
      showComparison('');
      status.textContent=org.value ? 'Choose Compare by week to update the results.' : 'No registry entries match. Try fewer words.';
    };
    $('pl-form').onsubmit=e=>{e.preventDefault();compare();};
    compare();
  }).catch(()=>{root.textContent='The debate or registry snapshot could not load. Reload to retry or open the source tools above.';});
})();
