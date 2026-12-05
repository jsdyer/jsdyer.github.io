// Keep each tool's index on its own page. Business Bench and ATIP read
// fragments, so their search terms stay out of the initial HTTP request.
for (const form of document.querySelectorAll('#quick-lookups form[hidden]')) {
  if (!form.elements.q) continue;
  const input = form.elements.q;
  input.addEventListener('input', () => input.setCustomValidity(''));
  form.addEventListener('submit', event => {
    const q = input.value.trim();
    if (q.length < Math.max(1, input.minLength)) {
      event.preventDefault();
      input.setCustomValidity(input.minLength === 2 ? 'Enter at least two characters.' : 'Enter a search term.');
      input.reportValidity();
      return;
    }
    input.value = q;
    if (form.hasAttribute('data-fragment')) {
      event.preventDefault();
      const url = new URL(form.action);
      url.hash = new URLSearchParams(new FormData(form)).toString();
      location.assign(url);
    }
  });
  if (form.elements.jurisdiction) form.elements.jurisdiction.hidden = false;
  form.hidden = false;
}

// Both small indexes come from the tools' own builds. The public heading
// links and starter choices remain usable if either project is unavailable.
async function index(path) {
  const response = await fetch(path);
  if (!response.ok) throw Error('Index unavailable');
  return response.json();
}

const city = document.querySelector('#quick-city');
const remember = document.querySelector('#quick-remember');
const placeKey = 'coolcode.quick.eventCity';
function savePlace() {
  try {
    if (remember.checked && city.value) localStorage.setItem(placeKey, city.value);
    else localStorage.removeItem(placeKey);
  } catch {
    remember.checked = false;
    remember.parentElement.hidden = true;
  }
}
remember.addEventListener('change', savePlace);
city.addEventListener('change', savePlace);
index('/eventradar/regions.json').then(provinces => {
  const groups = Object.entries(provinces).map(([province, entries]) => {
    const group = document.createElement('optgroup');
    group.label = province;
    for (const [slug, label] of entries) group.append(new Option(label, slug));
    return group;
  });
  if (!groups.length) return;
  const chosen = city.value;
  city.replaceChildren(new Option('Choose a place', ''), ...groups);
  city.value = chosen;
  try {
    const saved = localStorage.getItem(placeKey);
    if (!chosen && [...city.options].some(option => option.value === saved)) city.value = saved;
    remember.checked = Boolean(saved && city.value === saved);
    remember.parentElement.hidden = false;
  } catch { /* A city can still be selected without storage. */ }
  nearbyPark();
}).catch(() => {
  city.options[0].text = 'More in Event Radar';
});

// Reuse Park Visits' own distance calculation and its treatment of missing
// values. No coordinates or location permission are needed on the homepage.
const parkLink = document.querySelector('#quick-park a');
const parkDefault = {url:parkLink.href, label:parkLink.textContent};
const townSlug = name => name.split(',')[0].normalize('NFD').replace(/[\u0300-\u036f'.]/g,'')
  .toLowerCase().replace(/ +/g,'-');
let parks;
async function nearbyPark() {
  const selected = city.value;
  parkLink.href = parkDefault.url;
  parkLink.textContent = parkDefault.label;
  if (!selected) return;
  try {
    parks ??= Promise.all([index('/parkvisits/data/nearby.json'), index('/parkvisits/data/edition.json'),
      import('/parkvisits/model.mjs')]);
    const [{towns, points}, edition, model] = await parks;
    if (city.value !== selected) return;
    const slug = selected.replace(/-(civic|library)$/, '');
    const matches = Object.keys(towns).filter(name => townSlug(name) === (slug === 'quebec' ? 'quebec-city' : slug));
    if (matches.length !== 1) return;
    const town = matches[0];
    const [site] = model.nearest(...towns[town], points);
    const count = edition.sites[site.name][edition.end];
    const value = model.display(count) + (typeof count === 'number' ? (site.combined ? ' combined visits' : ' visits') : '');
    const url = new URL(parkDefault.url);
    url.searchParams.set('town', town);
    parkLink.href = url.href;
    parkLink.textContent = 'Near ' + town + ' · ' + site.name + ' · ' + value + ' in ' + edition.end + ' →';
  } catch { parks = undefined; }
}
city.addEventListener('change', nearbyPark);

const product = document.querySelector('#quick-product');
const area = document.querySelector('#quick-area');
const price = document.querySelector('#quick-price');
index('/priceatlas/quick.json').then(({month, groups, products}) => {
  const date = new Intl.DateTimeFormat('en-CA', {
    month:'long', year:'numeric', timeZone:'UTC'
  }).format(new Date(month + '-01T00:00:00Z'));
  const money = new Intl.NumberFormat('en-CA', {style:'currency', currency:'CAD'});
  const amount = n => Number.isFinite(n) ? money.format(n) : 'unavailable';
  const items = new Map(products.map(item => [item.id, item]));
  const places = Object.entries(groups).filter(([code]) => code !== 'CA');
  if (!items.size || !places.length) return;
  function options(select, rows) {
    const selected = select.value;
    select.replaceChildren(...rows.map(([id, label]) => new Option(label, id)));
    if (rows.some(([id]) => id === selected)) select.value = selected;
  }
  options(product, products.map(item => [item.id, item.name]));
  options(area, places.map(([code, name]) => ['CA,' + code, name]));
  function render() {
    const code = area.value.split(',')[1];
    const prices = items.get(product.value).prices;
    const values = document.createElement('strong');
    values.textContent = groups[code] + ' ' + amount(prices[code]) + ' · Canada ' + amount(prices.CA);
    price.replaceChildren(values, document.createElement('br'), date + ' averages · Statistics Canada');
  }
  product.addEventListener('change', render);
  area.addEventListener('change', render);
  window.addEventListener('pageshow', render);
  render();
}).catch(() => {
  price.textContent = 'Open the full comparison for more items, areas and monthly prices.';
});

const known = document.querySelector('#quick-known');
known.addEventListener('submit', event => {
  event.preventDefault();
  const url = new URL(known.action);
  url.hash = new URLSearchParams({speed: known.elements.speed.value, direction:'download'});
  location.assign(url);
});
known.hidden = false;

// Only mount the first-party test after a click. M-Lab consent and measurement
// stay in the speed tool. No network test is triggered by opening this panel.
const fallback = document.querySelector('#quick-test');
const trigger = document.createElement('button');
trigger.type = 'button';
trigger.id = fallback.id;
trigger.className = fallback.className;
trigger.textContent = fallback.textContent;
fallback.replaceWith(trigger);
const panel = document.querySelector('#quick-test-panel');
trigger.setAttribute('aria-controls', panel.id);
trigger.setAttribute('aria-expanded', 'false');
function closeTest() {
  panel.hidden = true;
  panel.replaceChildren();
  trigger.setAttribute('aria-expanded', 'false');
  trigger.textContent = 'Open speed test →';
  trigger.focus();
}
trigger.addEventListener('click', () => {
  if (!panel.hidden) return closeTest();
  const bar = document.createElement('div');
  const full = document.createElement('a');
  full.href = fallback.href;
  full.textContent = 'Open the full speed test and ISP comparison';
  const close = document.createElement('button');
  close.type = 'button';
  close.textContent = 'Close test';
  close.onclick = closeTest;
  bar.append(full, close);
  const frame = document.createElement('iframe');
  frame.title = 'M-Lab internet speed test and consent';
  frame.height = '320';
  frame.src = '/lastmilepercentile/embed/';
  panel.replaceChildren(bar, frame);
  panel.hidden = false;
  trigger.setAttribute('aria-expanded', 'true');
  trigger.textContent = 'Close speed test';
  close.focus({preventScroll:true});
  panel.scrollIntoView({block:'start'});
});
window.addEventListener('message', event => {
  const frame = panel.querySelector('iframe');
  if (!frame || event.origin !== location.origin || event.source !== frame.contentWindow) return;
  const {type, height} = event.data || {};
  if (type === 'coolcode-speed-height' && Number.isInteger(height)) {
    frame.height = String(Math.max(240, Math.min(height, 1600)));
  }
});
