import { SERVICE } from '../assets/service.mjs';

const site = 'https://coolcode.ca';
const checks = [
  {id: 'homepage', name: 'Homepage', url: site + '/', valid: body => body.includes('id="directory-data"') &&
    body.includes('id="data-desk"') && body.includes('rel="canonical" href="https://coolcode.ca/"')},
  {id: 'catalogue', name: 'Tool catalogue', url: site + '/assets/tool-catalog.json', valid(body) {
    const tools = JSON.parse(body);
    return Array.isArray(tools) && tools.length > 0 && tools.every(t => t && typeof t.id === 'string' && typeof t.title === 'string');
  }},
  {id: 'sitemap', name: 'Search sitemap', url: site + '/sitemap.xml', valid: body =>
    body.includes('<sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"') && body.includes('<loc>https://coolcode.ca/sitemap-pages.xml</loc>')},
  {id: 'health', name: 'Visitor API and D1', url: SERVICE + '/health', valid: body => JSON.parse(body)?.ok === true},
];

// These examples are public constants. The scheduled runner sends no user input.
// Keep failure text fixed too. Never include response content, headers or exceptions.
const present = s => typeof s === 'string' && s.trim().length > 0;
const finite = Number.isFinite;
const has = (rows, valid) => Array.isArray(rows) && rows.some(valid);
const hour = 3600000;
const recent = (date, hours) => {
  const age = Date.now() - Date.parse(date);
  return age >= -hour && age <= hours * hour;
};

// GTFS Realtime FeedMessage begins with its length-delimited FeedHeader on the
// Halifax relay. Read the version and feed time even when there are no buses.
function transitHeader(bytes) {
  let i = 0, end = bytes.length;
  function uint() {
    let n = 0;
    for (let scale = 1; i < end && scale <= 2 ** 49; scale *= 128) {
      const b = bytes[i++];
      n += (b & 127) * scale;
      if (b < 128 && Number.isSafeInteger(n)) return n;
    }
    throw Error('Bad integer');
  }
  if (uint() !== 10) return false;
  const length = uint();
  if (!length || length > end - i) return false;
  end = i + length;
  let version, timestamp;
  while (i < end) {
    const tag = uint();
    if (tag % 8 === 0) {
      const n = uint();
      if (tag === 24) timestamp = n;
    } else if (tag % 8 === 2) {
      const size = uint();
      if (size > end - i) return false;
      if (tag === 10) version = new TextDecoder().decode(bytes.subarray(i, i + size));
      i += size;
    } else return false;
  }
  return /^\d+\.\d+$/.test(version) && finite(timestamp) && Math.abs(Date.now() - timestamp * 1000) <= 30 * 60000;
}

// Check the actual project pages without loading scripts, counting a visit,
// requesting an input file or executing an external lookup. A missing page
// can return an HTTP 200 fallback with a perfectly valid CoolCode title.
function projectPage(tool, slug, name, modulePath, controls, id = slug) {
  const url = site + '/' + tool + '/' + slug + '/';
  return {
    id, tool, name, url, html:true,
    expected:'Expected the canonical page, application controls and module for ' + name,
    valid(body) {
      // Halifax Next uses a 16-digit hexadecimal build version. Ignore only
      // that suffix and keep matching the full, relative application path.
      const scripts = body.matchAll(/<script\s+type="module"\s+src="([^"]+)"/g);
      return body.includes('rel="canonical" href="' + url + '"') &&
        [...scripts].some(([, src]) => src.replace(/\?v=[a-f0-9]{16}$/, '') === modulePath) &&
        controls.every(key => body.includes('id="' + key + '"')) &&
        body.includes('</body>') && body.includes('</html>');
    },
  };
}

const projectChecks = [
  projectPage('tariffbench', 'away-watts', 'Tariff Bench · Away Watts', './away.mjs',
    ['bars', 'first', 'last', 'step']),
  projectPage('halifaxnext', 'one-more-minute', 'Halifax Next · One More Minute', './minute.mjs',
    ['minute', 'walk', 'arrival', 'display']),
  projectPage('photolab', 'stamp-tray', 'Photo Lab · Stamp Tray', './tray.mjs',
    ['sheet', 'ruler', 'crop', 'bundle']),
  projectPage('trailglass', 'route-fold', 'Trailglass · Route Fold', './app.mjs',
    ['gpx', 'title', 'stops', 'pdf']),
  projectPage('slowweb', 'pocket-freenet', 'Slow Web · Pocket FreeNet', './app.mjs',
    ['city', 'track', 'budget', 'preview']),
  projectPage('blinklog', 'hum', 'Blink Log · Hum Hunt', '../hunt/hum.mjs',
    ['rise', 'band', 'bursts', 'levels'], 'hum-hunt'),
  projectPage('weatherarchive', 'yarn-weather', 'Weather Archive · Yarn Weather', './app.mjs',
    ['location', 'year', 'fitted', 'day']),
  projectPage('satpasses', 'same-sky', 'Satellite Pass · Same Sky', './sky.mjs',
    ['object', 'instant', 'invite', 'calendar']),
  projectPage('decadebox', 'date-the-tape', 'Decade Box · Date the Tape', '../studio/tape.mjs',
    ['clues', 'opponent', 'tolerance', 'matrix']),
  projectPage('decadebox', 'dial-a-day', 'Decade Box · Dial a Day', '../studio/dial.mjs',
    ['digits', 'dial', 'call', 'memo']),
];

const lookupChecks = [
  {
    id:'domain-archive', tool:'domain-biography', name:'Domain Biography · CIRA homepage captures',
    url:SERVICE + '/api/domain-biography/archive?domain=cira.ca&mode=homepage', seconds:35,
    expected:'Expected recent Wayback index results with dated, exact CIRA homepage captures and disclosed limits',
    valid({data}) {
      if (data?.scope !== 'homepage' || !recent(data.checked_at,7) || !Array.isArray(data.rows) ||
          data.rows.length < 2 || data.rows.length > 2501 || !Number.isSafeInteger(data.excluded) ||
          data.excluded < 0 || typeof data.capped !== 'boolean' ||
          data.truncated !== (data.capped || data.excluded > 0) ||
          JSON.stringify(data.rows[0]) !== '["timestamp","original","statuscode","mimetype"]') return false;
      return data.rows.slice(1).every(row => {
        if (!Array.isArray(row) || row.length !== 4 || !/^\d{14}$/.test(row[0]) ||
            row[2] !== '200' || row[3] !== 'text/html') return false;
        const u = new URL(row[1]);
        return ['http:', 'https:'].includes(u.protocol) && ['cira.ca','www.cira.ca'].includes(u.hostname) &&
          !u.username && !u.password && !u.port && u.pathname === '/' && !u.search && !u.hash;
      });
    },
  },
  {
    id:'inspection', tool:'inspectiontrail', name:'Inspection Trail · Nova Scotia listings',
    url:SERVICE + '/api/inspectiontrail/search?q=food&mode=search', seconds:40,
    expected:'Expected dated provincial listings matching the published total and display limit',
    valid({data}) {
      return Number.isInteger(data?.total) && data.total > 0 && present(data.source_updated) &&
        Array.isArray(data.establishments) && data.establishments.length === Math.min(200, data.total) &&
        data.truncated === (data.total > 200) &&
        data.establishments.every(row => /^\d+$/.test(row.id) && present(row.name) && typeof row.address === 'string');
    },
  },
  {
    id:'halifax-vehicles', tool:'halifaxnext', name:'Halifax Next · vehicle feed',
    url:SERVICE + '/api/halifaxnext/realtime?feed=vehicles', seconds:35, binary:true,
    expected:'Expected a transit feed header dated within 30 minutes', valid:transitHeader,
  },
  {
    id:'food-label', tool:'labelcompare', name:'Label Compare · Open Food Facts',
    url:'https://world.openfoodfacts.org/api/v3/product/069000019832?fields=code,product_name,product_name_en,nutriments&lc=en&cc=ca',
    expected:'Expected the sample barcode, product name and nutrition data',
    valid:({code, product:p}) => /^0*69000019832$/.test(code) && present(p?.product_name_en || p?.product_name) &&
      Object.values(p.nutriments || {}).some(finite),
  },
  {
    id:'books', tool:'bookgraveyard', name:'Book Graveyard · Open Library',
    url:'https://openlibrary.org/search.json?title=Anne+of+Green+Gables&fields=key%2Ctitle%2Cauthor_name%2Cfirst_publish_year%2Cedition_count%2Cebook_access%2Clanguage&limit=3&page=1',
    expected:'Expected a matching book title and Open Library work ID',
    valid:d => has(d.docs, b => /anne of green gables/i.test(b.title) && /^\/works\/OL\d+W$/.test(b.key)),
  },
  {
    id:'weather', tool:'weatherwindow', name:'Weather Window · Halifax conditions',
    url:'https://api.weather.gc.ca/collections/citypageweather-realtime/items/ns-19?f=json',
    expected:'Expected Halifax temperature and a station observation within six hours',
    valid:({properties:p}) => p?.identifier === 'ns-19' && finite(p.currentConditions?.temperature?.value?.en) &&
      recent(p.currentConditions.timestamp?.en, 6),
  },
  {
    id:'climate', tool:'weatherarchive', name:'Weather Archive and Station Weather · daily records',
    url:'https://api.weather.gc.ca/collections/climate-daily/items?CLIMATE_IDENTIFIER=8202251&datetime=2024-11-01%2F2024-11-30&limit=31&f=json',
    expected:'Expected 30 distinct November 2024 Halifax station dates and at least one rainfall measurement',
    valid:({features:f}) => f?.length === 30 && f.every(({properties:p}) => p.CLIMATE_IDENTIFIER === '8202251' &&
      /^2024-11-(0[1-9]|[12]\d|30)\b/.test(p.LOCAL_DATE)) &&
      new Set(f.map(r => r.properties.LOCAL_DATE.slice(0,10))).size === 30 && f.some(r => finite(r.properties.TOTAL_RAIN)),
  },
  {
    id:'river', tool:'riverpulse', name:'River Pulse · Fraser River at Hope',
    url:'https://api.weather.gc.ca/collections/hydrometric-daily-mean/items?STATION_NUMBER=08MF005&datetime=2020-01-01%2F2020-01-07&limit=10&f=json',
    expected:'Expected a dated water level or discharge at station 08MF005',
    valid:d => has(d.features, ({properties:p}) => p.STATION_NUMBER === '08MF005' &&
      /^2020-01-0[1-7]$/.test(p.DATE) && (finite(p.LEVEL) || finite(p.DISCHARGE))),
  },
  {
    id:'clouds', tool:'nightfinder', name:'Night Finder · Open-Meteo',
    url:'https://api.open-meteo.com/v1/forecast?latitude=44.65&longitude=-63.57&hourly=cloud_cover&forecast_days=7&timezone=GMT&timeformat=unixtime',
    expected:'Expected aligned hourly forecast times and an upcoming cloud percentage',
    valid:({hourly:h}) => h?.time?.length === h?.cloud_cover?.length && has(h?.time, (t,i) =>
      finite(t) && t * 1000 > Date.now() && finite(h.cloud_cover[i]) && h.cloud_cover[i] >= 0 && h.cloud_cover[i] <= 100),
  },
  {
    id:'cad', tool:'fxreceipt', name:'FX Receipt · Bank of Canada',
    url:'https://www.bankofcanada.ca/valet/observations/FXUSDCAD/json?recent=3',
    expected:'Expected a positive USD/CAD observation within ten days',
    valid:d => has(d.observations, r => recent(r.d, 240) && finite(Number(r.FXUSDCAD?.v)) && Number(r.FXUSDCAD.v) > 0),
  },
  {
    id:'represent', tool:'civiclookup', name:'Civic Lookup · Open North',
    url:'https://represent.opennorth.ca/postcodes/K1A0A6/',
    expected:'Expected the Ottawa example postcode and at least one named representative',
    valid:d => d.code === 'K1A0A6' && has([...(d.representatives_centroid || []), ...(d.representatives_concordance || [])], r => present(r.name)),
  },
  {
    id:'research', tool:'researchledger', name:'Research Ledger · Crossref',
    url:'https://api.crossref.org/works?query.title=Canada&rows=2',
    expected:'Expected a published work title and DOI',
    valid:d => d.status === 'ok' && has(d.message?.items, r => /^10\.\d+\//.test(r.DOI) && has(r.title,present)),
  },
  {
    id:'wikipedia', tool:'wikitrails', name:'Wiki Trails · nearby Wikipedia articles',
    url:'https://en.wikipedia.org/w/api.php?action=query&format=json&origin=*&generator=geosearch&ggscoord=44.65%7C-63.57&ggsradius=1000&ggslimit=5&ggsnamespace=0&prop=coordinates%7Cinfo&colimit=max',
    expected:'Expected a geotagged article near Halifax',
    valid:d => has(Object.values(d.query?.pages || {}), p => present(p.title) && has(p.coordinates,
      c => finite(c.lat) && finite(c.lon) && Math.abs(c.lat - 44.65) < .02 && Math.abs(c.lon + 63.57) < .02)),
  },
];

async function boundedBytes(response) {
  const reader = response.body?.getReader();
  if (!reader) return new Uint8Array();
  const chunks = [];
  let length = 0;
  while (true) {
    const {done, value} = await reader.read();
    if (done) break;
    length += value.length;
    if (length > 5_000_000) { await reader.cancel(); return null; }
    chunks.push(value);
  }
  const bytes = new Uint8Array(length);
  let pos = 0;
  for (const chunk of chunks) { bytes.set(chunk, pos); pos += chunk.length; }
  return bytes;
}

function networkReason(error) {
  const cause = error?.cause;
  const codes = [cause?.code, ...(Array.isArray(cause?.errors) ? cause.errors.map(e => e?.code) : [])];
  const reasons = new Map([
    ['ENOTFOUND','DNS lookup failed'], ['EAI_AGAIN','Temporary DNS failure'],
    ['ETIMEDOUT','Connection timed out'], ['UND_ERR_CONNECT_TIMEOUT','Connection timed out'],
    ['ECONNRESET','Connection reset'], ['ECONNREFUSED','Connection refused'],
    ['ENETUNREACH','Network unreachable'], ['EHOSTUNREACH','Host unreachable'],
    ['CERT_HAS_EXPIRED','Expired TLS certificate'], ['ERR_TLS_CERT_ALTNAME_INVALID','TLS hostname mismatch'],
    ['UND_ERR_SOCKET','Connection closed']
  ]);
  return codes.map(code => reasons.get(code)).find(Boolean) || 'Request could not finish';
}

export async function runChecks(signal, request = fetch, {includeExternal = false, retryDelay = 2000, originSpacing = 0} = {}) {
  const selected = includeExternal ? [...checks, ...lookupChecks, ...projectChecks] : checks;
  async function attempt({id, tool = null, name, url, valid, expected, binary, html, seconds = 25}) {
    const start = performance.now();
    const timeout = AbortSignal.timeout((tool ? seconds : 12) * 1000);
    let status = null, detail;
    try {
      // Node's fetch has no browser CORS enforcement. Ask for the public site's
      // origin and check the returned permission explicitly on cross-origin reads.
      const crossOriginLookup = tool && new URL(url).origin !== site;
      const headers = tool ? {'User-Agent':'CoolCode-ServiceChecks/1.0 (+https://coolcode.ca/about/)'} : {};
      if (crossOriginLookup) headers.Origin = site;
      if(includeExternal && url.startsWith(SERVICE+'/api/'))headers['X-CoolCode-Sample']='service-check';
      const response = await request(url, {signal: AbortSignal.any([timeout, signal]), method:'GET', headers,
        credentials:'omit', redirect:'error', cache:'no-store', referrerPolicy:'no-referrer'});
      status = response.status;
      if (!response.ok) detail = 'HTTP ' + status;
      else if (crossOriginLookup && !['*',site].includes(response.headers.get('Access-Control-Allow-Origin'))) {
        detail = 'Browser access missing for coolcode.ca (CORS)';
      }
      if (detail) await response.body?.cancel();
      else if (!tool) {
        const body = await response.text();
        try { if (!valid(body)) detail = 'Unexpected content'; }
        catch { detail = 'Unexpected content'; }
      } else {
        const bytes = await boundedBytes(response);
        if (!bytes) detail = 'Response exceeded 5 MB';
        else {
          let payload = bytes;
          if (html) payload = new TextDecoder().decode(bytes);
          else if (!binary) {
            try { payload = JSON.parse(new TextDecoder().decode(bytes)); }
            catch { detail = 'Expected JSON but could not read it'; }
          }
          if (!detail) {
            try { if (!valid(payload)) detail = expected; }
            catch { detail = expected; }
          }
        }
      }
    } catch (error) {
      if (signal.aborted) throw signal.reason;
      detail = timeout.aborted ? 'Timed out after ' + (tool ? seconds : 12) + ' s' : networkReason(error);
    }
    return {id, tool, name, url, ok:!detail, status, detail:detail || 'Passed', ms:Math.round(performance.now() - start)};
  }
  // Spread the scheduled reads of a shared provider without serializing
  // unrelated hosts or charging the queue time to response latency.
  const slots = new Map();
  return Promise.all(selected.map(async check => {
    if (includeExternal && check.tool && originSpacing > 0) {
      const origin = new URL(check.url).origin;
      if (origin !== new URL(SERVICE).origin) {
        const slot = slots.get(origin) || 0;
        slots.set(origin, slot + 1);
        if (slot) await new Promise(resolve => setTimeout(resolve, slot * originSpacing));
        signal.throwIfAborted();
      }
    }
    const first = await attempt(check);
    // Retry only scheduled transport failures before an HTTP response. Respect
    // refusals, quotas and bad payloads. Preserve the first reason in the report.
    if (!includeExternal || first.status !== null || first.ok) return first;
    await new Promise(resolve => setTimeout(resolve,retryDelay));
    signal.throwIfAborted();
    const second = await attempt(check);
    return {...second, ms:first.ms + retryDelay + second.ms,
      detail:first.detail + ' on first attempt. Retry · ' + second.detail};
  }));
}
