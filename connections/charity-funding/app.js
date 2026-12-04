(() => {
  const root = document.getElementById('explorer');
  const $ = id => document.getElementById(id);
  const fmt = new Intl.NumberFormat('en-CA',{style:'currency',currency:'CAD'});
  const fold = s => String(s ?? '').normalize('NFD').replace(/\p{M}/gu,'').toLowerCase().replace(/[^\p{L}\p{N}]+/gu,' ').trim();
  const el = (tag,text) => Object.assign(document.createElement(tag),{textContent:text});
  const link = (text,href) => Object.assign(el('a',text),{href});
  const find = (text,rows) => {
    const terms = fold(text).split(' ');
    return rows.filter(r => terms.every(t => r.key.includes(t)));
  };
  async function json(path) {
    const response = await fetch(path);
    if (!response.ok) throw Error(path);
    return response.json();
  }
  async function directory() {
    if (typeof DecompressionStream === 'function') {
      try {
        const r = await fetch('/charityflows/index.json.gz');
        return await new Response(r.body.pipeThrough(new DecompressionStream('gzip'))).json();
      } catch { /* Plain fallback for previously decompressed responses. */ }
    }
    return json('/charityflows/index.json');
  }
  function agreements(records) {
    const groups = new Map();
    for (const r of records) {
      const id = String(r.number || '').trim().toUpperCase().replace(/^0+(?=\d+$)/,'');
      const valid = r.owner && id && !/^(0|N\/?A|UNKNOWN|NONE|-)$/.test(id);
      const key = valid ? JSON.stringify([r.owner,id]) : Symbol();
      if (!groups.has(key)) groups.set(key,{valid,rows:[]});
      groups.get(key).rows.push(r);
    }
    return [...groups.values()].map(({valid,rows}) => {
      rows.sort((a,b) => Number(b.version)-Number(a.version));
      const r = rows[0];
      const certain = valid && rows.every(x => /^\d+$/.test(x.version)) &&
        (!rows[1] || Number(rows[1].version) !== Number(r.version));
      const cents = certain && r.value != null && String(r.value).trim() && Number.isFinite(Number(r.value))
        ? Math.round(Number(r.value)*100) : null;
      return {rows,cents};
    }).sort((a,b) => (b.rows[0].start || '').localeCompare(a.rows[0].start || ''));
  }
  root.innerHTML = '<p role="status">Opening the charity directory and federal disclosures…</p>';
  Promise.all([directory(),json('/charityflows/manifest.json'),json('/granttrail/data/records.json')]).then(([data,manifest,records]) => {
    const charities = data.map(([id,name,province,city,,revenue,date]) => ({
      id,name,province,city,revenue,date,key:fold([id,name,province,city].join(' '))
    }));
    const groups = new Map();
    for (const row of records) {
      const id = JSON.stringify([row.recipient,row.province,row.country]);
      if (!groups.has(id)) groups.set(id,{id,name:row.recipient,province:row.province,rows:[],key:''});
      groups.get(id).rows.push(row);
    }
    const recipients = [...groups.values()];
    for (const r of recipients) r.key = fold([r.name,r.province,...r.rows.flatMap(x=>[x.city,x.alias])].join(' '));
    root.innerHTML = `<h2>1. Find a charity</h2><div id="cf-examples" class="actions"></div>
      <label>Charity name, registration number or place <input id="cf-search" type="search"></label>
      <p id="cf-count" role="status"></p><label>CRA account <select id="cf-list"></select></label>
      <div class="panel" id="cf-profile"></div>
      <h2>2. Check the recipient</h2>
      <label>Recipient name or place <input id="cf-recipient" type="search"></label>
      <p id="cf-status" role="status"></p><label>Possible recipient <select id="cf-options"></select></label>
      <p id="cf-links"></p><div id="cf-results" aria-live="polite"></div>`;
    const p = new URLSearchParams(location.hash.slice(1));
    let charity, matches = [];
    const input = $('cf-search'), query = $('cf-recipient'), list = $('cf-list'), options = $('cf-options');
    function draw() {
      const out = $('cf-results'), r = matches[options.selectedIndex];
      out.replaceChildren();
      if (!charity) return;
      history.replaceState(null,'','#'+new URLSearchParams({charity:charity.id,q:query.value,recipient:r?.id || ''}));
      const term = encodeURIComponent(query.value || charity.name);
      $('cf-links').replaceChildren(link('Search Grant Trail','/granttrail/#q='+term),' · ',
        link('Search the wider federal register','https://search.open.canada.ca/grants/?search_text='+term));
      if (!r) {
        showComparison('No matching recipient in the selected federal programs.',
          'This does not establish zero funding. Try a shorter recipient name or check the wider register.');
        return;
      }
      const groups = agreements(r.rows), included = groups.filter(g=>g.cents!==null);
      const total = fmt.format(included.reduce((sum,g)=>sum+g.cents,0)/100);
      showComparison(included.length ? r.name+' · '+total+' CAD in possible agreements' : 'No reliable agreement value for '+r.name,
        'Checking '+charity.name+' against '+r.name+'. '+r.rows.length+' disclosures, '+included.length+' of '+groups.length+' agreement groups counted across all years. Verify the recipient. The total describes agreements and cannot confirm payments.');
      const cities = [...new Set(r.rows.map(x=>x.city).filter(Boolean))];
      out.append(el('h3',r.name),el('p',cities.join(' · ') || 'City unavailable'),
        el('p',fold(r.name)===fold(charity.name) ? 'Names match after punctuation, accents and case are ignored. Verify the identity.' : 'Different names. Check whether this is the same organization.'),
        el('h3',included.length ? total+' CAD in listed agreement values' : 'No reliable subtotal available'),
        el('p',included.length+' of '+groups.length+' groups included across all years. This is a possible recipient subtotal. Payments and the share of annual revenue cannot be inferred.'));
      for (const {rows,cents} of groups) {
        const first = rows[0], box = el('details','');
        box.className = 'panel';
        box.append(el('summary',[first.start || 'Start unknown',first.number || first.ref,cents===null?'Excluded from subtotal':fmt.format(cents/100),rows.length+' disclosure'+(rows.length===1?'':'s')].join(' · ')),
          el('p',[first.title,first.program,first.end && 'Ends '+first.end].filter(Boolean).join(' · ')));
        for (const x of rows) {
          const line = el('p','');
          line.append(link(x.owner+' · '+x.ref,'https://search.open.canada.ca/grants/record/'+encodeURIComponent([x.owner,x.ref,'current'].join(','))),
            ' · Version '+(x.version ?? 'unknown')+' · '+(x.amended || x.start || 'Undated')+' · '+(x.value==null?'Value unavailable':fmt.format(x.value)));
          box.append(line);
        }
        out.append(box);
      }
    }
    function lookup(saved) {
      matches = find(query.value,recipients).sort((a,b) => {
        const score = r => Number(fold(r.name)===fold(charity.name))*2+Number(r.province===charity.province);
        return score(b)-score(a) || a.name.localeCompare(b.name);
      });
      options.replaceChildren(...matches.map(r => new Option([r.name,r.province,r.rows.length+' records'].filter(Boolean).join(' · '),r.id)));
      if (matches.some(r=>r.id===saved)) options.value=saved;
      options.disabled=!matches.length;
      $('cf-status').textContent = matches.length ? matches.length+' recipient group'+(matches.length===1?'':'s')+' in selected programs. Check the suggested match or choose another.' : 'No match in these collections. Try a shorter name or search the wider register.';
      draw();
    }
    function select(saved) {
      charity = charities.find(r=>r.id===list.value);
      const profile = $('cf-profile');
      profile.replaceChildren();
      query.disabled=!charity;
      if (!charity) {
        showComparison('No charity matches this search.', 'Try a shorter name, city or registration number.');
        options.replaceChildren(); options.disabled=true;
        for (const id of ['cf-status','cf-links','cf-results']) $(id).replaceChildren();
        query.value=''; history.replaceState(null,'',location.pathname+location.search); return;
      }
      profile.append(el('h3',charity.name),el('p',[charity.id,charity.city,charity.province,'Directory built '+manifest.built].filter(Boolean).join(' · ')),
        el('p','Latest filing ending '+(charity.date || 'on an unavailable date')+' · Total revenue '+(charity.revenue==null?'unavailable':fmt.format(charity.revenue/100))),
        link('Inspect CRA filings in Charity Flows','/charityflows/#charity='+encodeURIComponent(charity.id)));
      query.value = saved?.get('q') ?? charity.name;
      lookup(saved?.get('recipient'));
    }
    function search(saved) {
      const hits = find(input.value,charities);
      list.replaceChildren(...hits.slice(0,100).map(r=>new Option([r.name,r.city,r.province,r.id].filter(Boolean).join(' · '),r.id)));
      list.disabled=!hits.length;
      $('cf-count').textContent=hits.length.toLocaleString('en-CA')+' charity account'+(hits.length===1?'':'s')+(hits.length>100?' · First 100 shown. Refine your search.':'.');
      select(saved);
    }
    input.value=p.get('charity') || 'Simon Fraser University';
    input.oninput=()=>search(); list.onchange=()=>select(); query.oninput=()=>lookup(); options.onchange=draw;
    for (const term of ['Simon Fraser University','Dalhousie University','University of British Columbia']) {
      if (!find(term,charities).length || !find(term,recipients).length) continue;
      const button=el('button',term);
      button.onclick=()=>{input.value=term;search();};
      $('cf-examples').append(button);
    }
    search(p);
  }).catch(()=>{root.textContent='The charity directory or grant records could not load. Reload to retry or use the source tools above.';});
})();
