(() => {
  const root = document.getElementById('explorer');
  const $ = id => document.getElementById('isp-' + id);
  const el = (tag, text) => Object.assign(document.createElement(tag), {textContent:text ?? ''});
  const link = (text, href) => Object.assign(el('a', text), {href});
  const num = n => n.toLocaleString('en-CA');
  const sides = ['a','b'];
  const initial = new URLSearchParams(location.search);
  let records = [], index, edition, summarize, plans, serial = 0, download;
  const selected = side => records.find(r => String(r.asn) === $(side).value);
  const name = side => selected(side)?.provider || 'Offer ' + side.toUpperCase();
  const read = async url => {
    const response = await fetch(url);
    if (!response.ok) throw Error('Unavailable');
    return response.json();
  };
  root.innerHTML = `
    <h2>Choose two networks</h2>
    <div class="grid">${sides.map(s => `<label>Offer ${s.toUpperCase()} <select id="isp-${s}" disabled><option>Loading…</option></select></label>`).join('')}</div>
    <p id="isp-status" role="status">Opening ISP Report Card…</p>
    <h2>What customers reported</h2>
    <div class="grid"><label>CCTS report period <select id="isp-year" disabled></select></label>
    <label>Complaint location <select id="isp-place" disabled></select></label></div>
    <p>Each bar shows a topic’s share of that provider’s in-mandate internet issues. The comparison beside it covers all providers in the same location and period.</p>
    <div class="grid" id="isp-issues" aria-live="polite">Opening CCTS Ledger…</div>
    <p id="isp-credit"></p>
    <h2>What the networks support</h2>
    <p>The location filter above applies only to complaints. APNIC tests IPv6 and DNSSEC across the network. DNS results include customers using other resolvers. RIPE routing data shows how many checked prefixes had a valid origin authorization.</p>
    <div class="grid" id="isp-networks"></div>
    <p><a id="isp-share" hidden>Link to these providers and complaint filters (excludes prices)</a></p>
    <h2>What you would pay</h2>
    <p>Enter your own quotes in Canadian dollars before tax. Include recurring equipment costs in both monthly prices. Leave optional fields blank if they do not apply. Prices stay in this tab unless you download them.</p>
    <details><summary>Try a worked example with fictional prices</summary><p>Over 24 months, offer A costs $40 for the first 12 months, then $85, plus $50 setup. Offer B costs $70 throughout. A totals $1,550 and B totals $1,680, so A saves $130 before tax. Enter these amounts below or use your own quotes.</p></details>
    <label>Months to compare <input type="number" id="isp-months" min="1" max="120" value="24" required></label>
    <div class="grid">${sides.map(s => `<section class="panel"><h3 id="isp-name-${s}"></h3>
      <label>Regular monthly price ($) <input id="isp-monthly-${s}" type="number" min="0" max="100000" step=".01" required></label>
      <label>Promotional monthly price ($) <input id="isp-promo-${s}" type="number" min="0" max="100000" step=".01"></label>
      <label>Months at promotional price <input id="isp-promoMonths-${s}" type="number" min="1" max="120"></label>
      <label>One-time setup fee ($) <input id="isp-setup-${s}" type="number" min="0" max="100000" step=".01"></label>
      <p id="isp-cost-${s}"></p></section>`).join('')}</div>
    <p role="status" id="isp-saving"></p>
    <button type="button" id="isp-save" disabled>Download offers for Plan Cost</button>
    <p>Import this JSON file in <a href="/plancost/">Plan Cost</a> to add taxes, credits or buyouts and see each month’s bill.</p>`;
  function bar(parent, label, rate, note) {
    const p = el('p');
    p.append(el('strong',label), el('br'));
    if (!Number.isFinite(rate)) p.append('Unavailable');
    else {
      const meter = el('meter');
      meter.max = 100;
      meter.value = rate;
      meter.style.width = '100%';
      meter.setAttribute('aria-label',label);
      p.append(meter,el('br'),rate > 0 && rate < .1 ? '<0.1%' : rate.toFixed(1)+'%', ' · '+note);
    }
    parent.append(p);
  }
  function card(parent, title) {
    const box = el('section');
    box.className = 'panel';
    box.append(el('h3', title));
    parent.append(box);
    return box;
  }
  function networks() {
    $('networks').replaceChildren();
    for (const s of sides) {
      $('name-'+s).textContent = s.toUpperCase()+' · '+name(s);
      const r = selected(s);
      if (!r) continue;
      const box = card($('networks'),r.provider+' · AS'+r.asn);
      for (const [key,label] of [['ipv6','IPv6 capable'],['dnssec','DNSSEC validating']]) {
        const d = r[key];
        bar(box,label,d?.rate,d && num(d.samples ?? 0)+' experiments, '+d.window_start+' to '+d.date);
      }
      const p = r.rpki;
      bar(box,'RPKI valid',p?.valid_pct,p && p.valid+' of '+p.checked+' prefixes, '+p.route_date?.slice(0,10));
      box.append(link('Inspect AS'+r.asn+' measurements','/ispreportcard/?asn='+r.asn+'#explorer'));
    }
  }
  function issues() {
    if (!edition) return;
    const out = $('issues');
    out.replaceChildren();
    const headlines=[];
    for (const s of sides) {
      const r = selected(s);
      if (!r) {out.textContent='Select a network to see matching issues.'; return;}
      const result = summarize(edition,r.asn,$('place').value);
      const top=result?.rows?.[0];
      headlines.push(r.provider+' · '+(top && result.issues ? top.label+' ('+(100*top.share).toFixed(1)+'%)' : 'no comparable issue breakdown'));
      const box = card(out,r.provider);
      if (!result) { box.append('No unique retail label matched in this edition.'); continue; }
      box.append(el('p',result.ip+' · '+(result.issues ?
        num(result.issues)+' issues across '+num(result.references)+' complaint references.' :
        'No matching issue rows for this location.')));
      for (const row of result.rows) {
        bar(box,row.label,100*row.share,num(row.n)+' issues'+(row.benchmark == null ? '' :
          ' · '+(100*row.benchmark).toFixed(1)+'% across all providers'));
      }
      box.append(link('All topics in CCTS Ledger',result.url));
    }
    showComparison(headlines.join(' / '),'Leading internet issue for each matched label, '+$('year').selectedOptions[0].text+' · '+($('place').value || 'all locations')+'. Percentages are shares of reported issues. They cannot measure your chance of having a problem.');
    const q = new URLSearchParams();
    for (const key of ['a','b','year','place']) if ($(key).value) q.set(key,$(key).value);
    $('share').href = '?'+q;
    $('share').hidden = false;
  }
  async function loadEdition(place) {
    const token = ++serial, year = $('year').value;
    showComparison('');
    edition = null;
    $('place').disabled = $('share').hidden = true;
    $('issues').textContent = 'Opening complaint records…';
    $('credit').replaceChildren();
    try {
      const d = await read('/ccts-ledger/data/summary-'+year+'.json?v='+encodeURIComponent(index.retrieved));
      if (token !== serial) return;
      if (String(d.year)!==year || d.attribution!==index.attribution || d.licenseUrl!==index.licenseUrl ||
          !d.licenseUrl.startsWith('https://www.ccts-cprst.ca/')) throw Error('Mismatched edition');
      const places = d.dimensions[1].filter(v=>v && !['NULL','N/A'].includes(v)).sort();
      $('place').replaceChildren(new Option('All locations',''),...places.map(v=>new Option(v,v)));
      $('place').value = places.includes(place) ? place : '';
      $('place').disabled = false;
      edition = d;
      $('credit').append(link(d.attribution,d.licenseUrl),' · ',link('Annual report',index.editions.find(e=>String(e.year)===year).landing));
      issues();
    } catch {
      if (token===serial) $('issues').textContent='This edition could not be loaded. Try another period or open CCTS Ledger.';
    }
  }
  function calculate() {
    download = null;
    $('save').disabled = true;
    if (!plans) return;
    const results = [], months = Number($('months').value);
    for (const s of sides) {
      const cost = $('cost-'+s);
      const input = key => $(key+'-'+s);
      cost.textContent = '';
      if (!$('months').validity.valid) continue;
      if (['monthly','promo','promoMonths','setup'].some(k=>!input(k).validity.valid)) {
        cost.textContent = 'Enter a regular price, use cents for amounts and whole months for the promotion.';
        continue;
      }
      if (!!input('promo').value !== !!input('promoMonths').value) {
        cost.textContent = 'Enter both the promotional price and its duration.';
        continue;
      }
      const offer = plans.normalize({name:s.toUpperCase()+' · '+name(s),
        ...Object.fromEntries(['monthly','promo','promoMonths','setup'].map(k=>[k,Number(input(k).value)]))});
      const bill = plans.bill(offer,months);
      cost.textContent = plans.money(bill.total)+' total · '+plans.money(bill.average)+' per month on average.';
      results.push({offer,total:bill.total});
    }
    $('saving').textContent = !$('months').validity.valid ? 'Choose 1 to 120 whole months.' : '';
    if (results.length!==2) return;
    const diff = results[0].total-results[1].total;
    $('saving').textContent = diff===0 ? 'Both offers cost the same.' :
      results[diff<0?0:1].offer.name+' costs '+plans.money(Math.abs(diff))+' less over '+months+' months before tax.';
    download = {version:1,months,offers:results.map(r=>r.offer)};
    $('save').disabled = false;
  }
  $('save').onclick = () => {
    if (!download) return;
    const url = URL.createObjectURL(new Blob([JSON.stringify(download,null,2)],{type:'application/json'}));
    const a = link('Download',url);
    a.download='internet-offers.json';
    a.click();
    setTimeout(()=>URL.revokeObjectURL(url),1000);
  };
  root.addEventListener('input',e=>{if (e.target.matches('input')) calculate();});
  for (const s of sides) $(s).onchange = () => {networks(); issues(); calculate();};
  $('year').onchange = () => loadEdition($('place').value);
  $('place').onchange = issues;
  networks();
  import('/plancost/model.mjs').then(m=>{plans=m;calculate();}).catch(()=>{
    $('saving').textContent='The calculator could not load. Open Plan Cost directly.';
  });
  read('/ispreportcard/data/current.json').then(data=>{
    if (!data.records?.length) throw Error('No networks');
    records = data.records;
    for (const s of sides) {
      $(s).replaceChildren(...records.map(r=>new Option(r.provider+' · AS'+r.asn,r.asn)));
      const wanted = initial.get(s);
      if (records.some(r=>String(r.asn)===wanted)) $(s).value=wanted;
      else $(s).selectedIndex=Math.min(sides.indexOf(s),records.length-1);
      $(s).disabled=false;
    }
    $('status').textContent='Network snapshot from '+data.captured_at.slice(0,10)+'. Changing a network keeps the prices in its offer column.';
    networks(); issues(); calculate();
  }).catch(()=>{
    $('status').textContent='Network data could not load. You can still compare prices below.';
    for (const s of sides) $(s).replaceChildren(new Option('Unavailable',''));
  });
  Promise.all([read('/ccts-ledger/data/index.json'),import('/ispreportcard/complaints.mjs')]).then(([data,model])=>{
    index=data;
    summarize=model.summarize;
    const years=[...index.editions].sort((a,b)=>b.year-a.year);
    $('year').replaceChildren(...years.map(e=>new Option(e.start+' to '+e.end,e.year)));
    if (years.some(e=>String(e.year)===initial.get('year'))) $('year').value=initial.get('year');
    $('year').disabled=false;
    return loadEdition(initial.get('place'));
  }).catch(()=>{$('issues').textContent='Complaint data could not load. Open CCTS Ledger for the reports.';});
})();
