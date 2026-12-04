(() => {
  const root = document.getElementById('explorer');
  root.innerHTML = `
    <div class="grid" style="display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,21rem),1fr));align-items:start;gap:1rem">
      <section class="panel" style="min-width:0">
        <h2>Find a shop</h2>
        <label for="shop-search">Address, name or trade</label>
        <input id="shop-search" type="search" placeholder="Try Rialto or Barrington" style="width:100%">
        <p id="shop-count" role="status">Loading the Halifax listings…</p>
        <label for="shop-address">Historic address</label>
        <select id="shop-address" style="width:100%"></select>
        <div id="shop-history" aria-live="polite"></div>
      </section>
      <section class="panel" style="min-width:0">
        <h2>Watch the blocks change</h2>
        <p>Follow the small waterfront blocks in 1947. By 1977, look for the broad road curves and the roof of Scotia Square. This view stays centred on the district as you change shops.</p>
        <div id="district" style="position:relative;max-width:540px;margin:auto">
          <img style="display:block;width:100%;height:auto" width="540" height="360" src="/halifaxtimelens/data/viewpoints/cogswell-scotia-square-1977.webp" alt="Cogswell road curves and Scotia Square in 1977">
          <img id="older" style="position:absolute;inset:0;width:100%;height:auto;clip-path:inset(0 50% 0 0)" width="540" height="360" src="/halifaxtimelens/data/viewpoints/cogswell-scotia-square-1947.webp" alt="Smaller waterfront blocks in the same district in 1947">
          <span id="divider" style="position:absolute;top:0;bottom:0;left:50%;border-left:2px solid white;box-shadow:0 0 2px black"></span>
        </div>
        <label for="years">Slide to reveal 1947 on the left or 1977 on the right</label>
        <input id="years" style="width:100%;padding:0" type="range" min="0" max="100" value="50">
        <p><small><a href="https://open.canada.ca/data/en/dataset/4e8e3c6a-c961-4def-bdc7-f24823462818">Natural Resources Canada aerial mosaics</a> under the <a href="https://open.canada.ca/en/open-government-licence-canada">Open Government Licence – Canada</a>. North is up. Alignment can vary.</small></p>
        <p><a href="/halifaxtimelens/#lat=44.6511&amp;lng=-63.5774&amp;z=16&amp;left=1947&amp;right=1977">Pan and zoom in Halifax Time Lens</a></p>
        <h3>Between the surveys</h3>
        <p>Two Halifax Municipal Archives photographs show the waterfront before and during clearance.</p>
        <ul>
          <li><a href="https://archives.novascotia.ca/communityalbums/halifaxarchives/archives/?ID=437">Waterfront before clearance, 4 June 1961</a> · 102-39-1-418</li>
          <li><a href="https://archives.novascotia.ca/communityalbums/halifaxarchives/archives/?ID=439">Demolition, circa 1962–65</a> · 102-16N-0068.2</li>
        </ul>
      </section>
    </div>`;
  const byId = id => root.querySelector('#' + id);
  const slider = byId('years');
  function reveal() {
    byId('older').style.clipPath = 'inset(0 ' + (100 - slider.value) + '% 0 0)';
    byId('divider').style.left = slider.value + '%';
    slider.setAttribute('aria-valuetext', slider.value + '% of the 1947 view visible');
  }
  slider.oninput = reveal;
  reveal();
  root.addEventListener('error', event => {
    if (event.target.tagName !== 'IMG' || slider.disabled) return;
    slider.disabled = true;
    byId('district').textContent = 'The aerial comparison could not load. Try the full map below.';
  }, true);

  const search = byId('shop-search'), select = byId('shop-address');
  const count = byId('shop-count'), historyBox = byId('shop-history');
  const normal = text => text.toLowerCase().normalize('NFD').replace(/\p{M}/gu, '').replace(/[–—-]/g, ' ');
  function add(tag, text, href) {
    const node = document.createElement(tag);
    node.textContent = text;
    if (href) node.href = href;
    historyBox.append(node);
  }

  async function load() {
    const response = await fetch('/shopfrontdiary/data/edition.json');
    if (!response.ok) throw Error('Directory unavailable');
    const data = await response.json();
    const rows = data.rows.filter(r => r.city === 'Halifax');
    if (!rows.length) throw Error('Missing Halifax listings');
    const editions = [...new Set(rows.map(r => r.edition))].sort();
    const initial = new URL(location.href).searchParams.get('address') || '80 Upper Water';
    function show(update) {
      historyBox.replaceChildren();
      const address = select.value;
      if (update) {
        const url = new URL(location.href);
        if (address) url.searchParams.set('address', address);
        else url.searchParams.delete('address');
        history.replaceState(history.state, '', url);
      }
      if (!address) { showComparison('No matching listing in these sampled pages.','Try a street name or clear the search.'); return; }
      const entries = rows.filter(r=>r.address===address);
      const years = editions.filter(y=>entries.some(r=>r.edition===y));
      showComparison(address+' · '+years.length+' of '+editions.length+' directory editions have a listing here',
        years.map(y=>y+' — '+entries.filter(r=>r.edition===y).map(r=>r.name).join(', ')).join(' · ')+'. The aerial slider stays on the wider district.');
      for (const year of editions) {
        add('h3', year);
        const matches = rows.filter(r => r.address === address && r.edition === year);
        if (!matches.length) add('p', 'No transcription for this exact address in this sample.');
        for (const r of matches) {
          add('p', r.name + ' · ' + r.trade);
          if (/^https:\/\//i.test(r.source)) add('a', 'Read ' + r.page + ' in the ' + year + ' directory', r.source);
        }
      }
      add('hr', '');
      add('a', 'See ' + address + ' in Shopfront Diary', '/shopfrontdiary/?' + new URLSearchParams({city:'Halifax', address}) + '#history');
    }
    function filter(preferred, update) {
      const words = normal(search.value).trim().split(/\s+/);
      const matches = rows.filter(r => {
        const text = normal([r.address, r.name, r.trade, ...(r.aliases || [])].join(' '));
        return words.every(word => text.includes(word));
      });
      const addresses = [...new Set(matches.map(r => r.address))].sort((a,b) => a.localeCompare(b,'en',{numeric:true}));
      select.replaceChildren(...addresses.map(a => new Option(a,a)));
      if (addresses.includes(preferred)) select.value = preferred;
      select.disabled = !addresses.length;
      count.textContent = addresses.length
        ? addresses.length + ' matching ' + (addresses.length === 1 ? 'address' : 'addresses') + '. Showing all entries at the selected address. Directory sample retrieved ' + data.retrieved + '.'
        : 'No matching address in the sample. Clear your search to see all streets.';
      show(update);
    }
    search.oninput = () => filter(select.value, true);
    select.onchange = () => show(true);
    filter(initial, false);
  }
  load().catch(() => {
    search.disabled = select.disabled = true;
    count.textContent = 'The listings could not load. Try Shopfront Diary directly or reload this page.';
  });
})();
