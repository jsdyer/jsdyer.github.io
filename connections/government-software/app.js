(async () => {
  const root = document.getElementById('explorer');
  const node = (tag,text) => Object.assign(document.createElement(tag), {textContent:text});
  const link = (label,href) => Object.assign(node('a',label),{href});
  root.innerHTML = `<label>Service or request host <input type="search" id="brand" maxlength="100"></label>
    <div class="actions" id="brands"></div>
    <p id="contracts"></p><p id="edition" role="status">Opening the saved homepage visits…</p>
    <div id="visits"></div>`;
  const input=document.getElementById('brand'), results=document.getElementById('visits');
  const contracts=document.getElementById('contracts');
  input.value=(new URLSearchParams(location.search).get('q') || 'Adobe').slice(0,100);
  let data;
  function draw() {
    const term=input.value.trim(), needle=term.toLowerCase();
    results.replaceChildren();
    contracts.replaceChildren();
    showComparison('');
    if (!term) { results.textContent='Enter a brand or host, or choose an example above.'; return; }
    const q=new URLSearchParams({q:term});
    history.replaceState(null,'','?'+q);
    contracts.append(link('Search federal disclosures for “'+term+'” in Contract Patterns','/contractpatterns/#'+q),
      ' · ',link('Check all published years on Open Government','https://search.open.canada.ca/contracts/?'+new URLSearchParams({search_text:term})));
    if (!data) return;
    const ok=data.records.filter(r=>r.status==='ok');
    let matches=0;
    for (const r of ok) {
      const requests=r.requests.filter(x=>[x.host,x.service].some(v=>v?.toLowerCase().includes(needle)));
      if (!requests.length) continue;
      matches++;
      const box=node('details','');
      box.append(node('summary',r.title+' · '+requests.length+' matching request'+(requests.length===1?'':'s')));
      const list=node('ul');
      for (const x of requests) list.append(node('li',[x.host,x.service,x.type,x.failed?'attempt failed':x.status?'HTTP '+x.status:'response unknown'].filter(Boolean).join(' · ')));
      box.append(list,link('Visit the public homepage today',r.url));
      results.append(box);
    }
    showComparison(ok.length ? '“'+term+'” appeared in requests from '+matches+' of '+ok.length+' successfully scanned homepages.' : 'No successful scans in this capture.',
      (data.records.length-ok.length)+' unavailable visits are excluded. This count covers website requests only. Open the disclosure search separately to check purchases.');
    if (!matches) results.textContent='No matching host or service label in these visits. Other pages, sign-in sessions and dates may differ.';
  }
  for (const term of ['Adobe','Google','Cloudflare','Microsoft']) {
    const button=node('button',term);
    button.onclick=()=>{input.value=term;draw();};
    document.getElementById('brands').append(button);
  }
  input.oninput=draw;
  draw();
  const status=document.getElementById('edition');
  try {
    const response=await fetch('/govtrackercensus/data/current.json');
    if (!response.ok) throw Error();
    data=await response.json();
    status.textContent='Homepage visits saved '+data.captured_at.slice(0,10)+' UTC. Expand a page to see the hosts, services and response codes. A failed attempt still counts as an observed request.';
    draw();
  } catch {
    status.textContent='The homepage sample could not load. The contract searches and dated examples remain available.';
  }
})();
