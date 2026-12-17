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
  const recipientKey = row => JSON.stringify([row.recipient,row.province,row.country]);
  const version = row => /^\d+$/.test(row.version) && Number.isSafeInteger(Number(row.version)) ? Number(row.version) : null;
  const money = row => row.value!=null && String(row.value).trim() && Number.isFinite(Number(row.value))
    ? fmt.format(Number(row.value)) : 'Value unavailable';
  // Follow Grant Trail's department and reference key across the entire release.
  // A recipient can change between versions. Agreement numbers can be reused.
  function indexHistories(records) {
    const index = new Map(), byRow = new Map();
    for (const row of records) {
      const known = typeof row.owner==='string' && row.owner.trim() && typeof row.ref==='string' && row.ref.trim();
      const key = known ? JSON.stringify([row.owner,row.ref]) : Symbol();
      if (!index.has(key)) index.set(key,{known,rows:[]});
      const group=index.get(key);
      group.rows.push(row);
      byRow.set(row,group);
    }
    for (const group of index.values()) {
      const {rows,known}=group;
      rows.sort((a,b)=>(version(b)??-1)-(version(a)??-1));
      const versions=rows.map(version);
      group.changed=new Set(rows.map(recipientKey)).size>1;
      group.clear=known && !group.changed && !versions.includes(null) && new Set(versions).size===rows.length;
    }
    return byRow;
  }
  root.innerHTML = '<p role="status">Opening the charity directory and federal disclosures…</p>';
  Promise.all([directory(),json('/charityflows/manifest.json'),json('/granttrail/data/records.json')]).then(([data,manifest,records]) => {
    const charities = data.map(([id,name,province,city,,revenue,date]) => ({
      id,name,province,city,revenue,date,key:fold([id,name,province,city].join(' '))
    }));
    const histories=indexHistories(records);
    const groups = new Map();
    for (const row of records) {
      const id = recipientKey(row);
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
      if (r || !matches.length) history.replaceState(null,'','#'+new URLSearchParams({charity:charity.id,q:query.value,recipient:r?.id || ''}));
      const term = encodeURIComponent(r?.name || query.value || charity.name);
      const region = r?.rows[0].country==='CA' && /^[A-Z]{2}$/.test(r.province) ? '&province='+r.province : '';
      $('cf-links').replaceChildren(link('Search Grant Trail','/granttrail/#q='+term+region),' · ',
        link('Search the wider federal register','https://search.open.canada.ca/grants/?search_text='+term));
      if (!r) {
        showComparison(matches.length ? 'The saved recipient changed. Choose a recipient to check.' : 'No matching recipient in the selected federal programs.',
          'This does not establish zero funding. Try a shorter recipient name or check the wider register.');
        return;
      }
      const groups = [...new Set(r.rows.map(row=>histories.get(row)))].sort((a,b) =>
        (b.rows[0].start || '').localeCompare(a.rows[0].start || ''));
      const first=groups[0];
      const single=groups.length===1 && first.clear;
      showComparison(r.name+' · '+(single ? money(first.rows[0]) : groups.length+' disclosure '+(groups.length===1?'history':'histories')),
        'Check this recipient against '+charity.name+'. Values describe agreements. References can overlap, so adding them could count the same funding twice.');
      const cities = [...new Set(r.rows.map(x=>x.city).filter(Boolean))];
      out.append(el('h3',r.name),el('p',cities.join(' · ') || 'City unavailable'),
        el('p',fold(r.name)===fold(charity.name) ? 'Names match after punctuation, accents and case are ignored. Verify the identity.' : 'Different names. Check whether this is the same organization.'),
        el('p','Open a reference for its versions. The same agreement number may appear under several references.'));
      for (const {rows,clear,known,changed} of groups) {
        const latest = rows[0], box = el('details','');
        box.className = 'panel';
        box.append(el('summary',[latest.start || 'Start unknown',known ? latest.owner+' · '+latest.ref : 'Reference missing',
          clear ? money(latest) : 'Check versions',rows.length+' disclosure'+(rows.length===1?'':'s')].join(' · ')),
          el('p',[latest.title,latest.program,latest.end && 'Ends '+latest.end].filter(Boolean).join(' · ')));
        if (changed) box.append(el('p','Recipient or location changes within this reference. Verify each version before attributing any value.'));
        if (known) box.append(link('Search this reference in Grant Trail','/granttrail/#'+new URLSearchParams({q:latest.ref})));
        for (const x of rows) {
          const line=el('p','');
          if (known) line.append(link(x.owner+' · '+x.ref,'https://search.open.canada.ca/grants/record/'+encodeURIComponent([x.owner,x.ref,'current'].join(','))));
          line.append(' · '+[changed && [x.recipient,x.province,x.country].filter(Boolean).join(', '),
            x.number && 'Agreement '+x.number,'Version '+(version(x)??'unknown'),x.amended || x.start || 'Undated',money(x)].filter(Boolean).join(' · '));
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
      if (saved) options.value=saved; // An outdated link must not select somebody else.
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
        query.value='';
        if (!saved?.get('charity')) history.replaceState(null,'',location.pathname+location.search);
        return;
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
      if (saved?.get('charity')) list.value=saved.get('charity');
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
