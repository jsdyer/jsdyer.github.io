// Remembered owner sessions split the credential across the browser and D1.
// The random cookie is the AES key. Only its digest indexes the encrypted row.
const ownerCookie = '__Host-cc_owner';
const ownerAge = 30 * 86400;
const ownerSchema =
  'CREATE TABLE IF NOT EXISTS owner_sessions (id TEXT PRIMARY KEY, expires INTEGER NOT NULL, iv TEXT NOT NULL, sealed TEXT NOT NULL) WITHOUT ROWID';
const ownerHex = (bytes) =>
  Array.from(new Uint8Array(bytes), (b) =>
    b.toString(16).padStart(2, '0'),
  ).join('');
const ownerBytes = (s) =>
  Uint8Array.from(s.match(/../g), (b) => parseInt(b, 16));
function cookieHeader(value) {
  return {
    'Set-Cookie':
      ownerCookie +
      '=' +
      value +
      '; Max-Age=' +
      (value ? ownerAge : 0) +
      '; Path=/; Secure; HttpOnly; SameSite=None; Partitioned',
  };
}
async function ownerKey(raw) {
  const id = ownerHex(await crypto.subtle.digest('SHA-256', raw));
  const key = await crypto.subtle.importKey('raw', raw, 'AES-GCM', false, [
    'encrypt',
    'decrypt',
  ]);
  return { id, key };
}
async function browserKey(request) {
  const matches = (request.headers.get('Cookie') || '')
    .split(';')
    .map((s) => s.trim())
    .filter((s) => s.startsWith(ownerCookie + '='));
  const value = matches[0]?.slice(ownerCookie.length + 1);
  return matches.length === 1 && /^[a-f0-9]{64}$/.test(value)
    ? ownerKey(ownerBytes(value))
    : null;
}
const ownerCipher = (iv, expires) => ({
  name: 'AES-GCM',
  iv,
  additionalData: encoder.encode('coolcode-owner-v1/' + expires),
});
async function changeSession(request, db) {
  const prior = await browserKey(request);
  if (request.method === 'DELETE') {
    if (prior) {
      await db.prepare(ownerSchema).run();
      await db
        .prepare('DELETE FROM owner_sessions WHERE id=?')
        .bind(prior.id)
        .run();
    }
    return { status: 204, headers: cookieHeader('') };
  }
  if (request.method !== 'POST')
    return errorResponse(405, 'Unsupported session method.');
  const denied = await owner(request);
  if (denied) return denied;
  const now = Date.now(),
    expires = now + ownerAge * 1000;
  const raw = crypto.getRandomValues(new Uint8Array(32)),
    iv = crypto.getRandomValues(new Uint8Array(12));
  const { id, key } = await ownerKey(raw);
  const sealed = await crypto.subtle.encrypt(
    ownerCipher(iv, expires),
    key,
    encoder.encode(request.headers.get('Authorization')),
  );
  await db.prepare(ownerSchema).run();
  await db.batch([
    db
      .prepare('DELETE FROM owner_sessions WHERE expires<=? OR id=?')
      .bind(now, prior?.id || ''),
    db
      .prepare(
        'INSERT INTO owner_sessions (id,expires,iv,sealed) VALUES (?,?,?,?)',
      )
      .bind(id, expires, ownerHex(iv), ownerHex(sealed)),
  ]);
  return { body: { expires }, headers: cookieHeader(ownerHex(raw)) };
}
async function restoredOwner(request, db) {
  const saved = await browserKey(request);
  if (!saved) return null;
  const row = await db
    .prepare('SELECT expires,iv,sealed FROM owner_sessions WHERE id=?')
    .bind(saved.id)
    .first()
    .catch((error) => {
      // Until the first successful sign-in there is no session table.
      if (/no such table: (?:main\.)?owner_sessions/i.test(String(error)))
        return null;
      throw error;
    });
  if (!row) return null;
  if (!Number.isSafeInteger(row.expires) || row.expires <= Date.now()) {
    await db
      .prepare('DELETE FROM owner_sessions WHERE id=?')
      .bind(saved.id)
      .run();
    return null;
  }
  try {
    const bytes = await crypto.subtle.decrypt(
      ownerCipher(ownerBytes(row.iv), row.expires),
      saved.key,
      ownerBytes(row.sealed),
    );
    return {
      auth: new TextDecoder().decode(bytes),
      id: saved.id,
      expires: row.expires,
    };
  } catch {
    return null;
  }
}

const trafficRepositories = new Set(/* TRAFFIC_REPOSITORIES */);

// Only these specific dashboard operations may use the restored credential.
// No client-supplied upstream URL, branch, filename, workflow, headers or redirects.
async function ownerService(request, path, auth, metrics) {
  const github = 'https://api.github.com/repos/jsdyer/',
    hub = github + 'jsdyer.github.io/';
  const headers = {
    Authorization: auth,
    Accept: 'application/vnd.github+json',
    'User-Agent': 'CoolCode-owner-dashboard',
    'X-GitHub-Api-Version': '2022-11-28',
  };
  let target = '',
    method = 'GET',
    payload;
  const traffic = path.match(
    /^\/admin\/saved\/traffic\/([a-zA-Z0-9][a-zA-Z0-9.-]{0,99})\/(views|clones|referrers)$/,
  );
  if (request.method === 'GET' && traffic && trafficRepositories.has(traffic[1]))
    target = github + traffic[1] + '/traffic/' +
      (traffic[2] === 'referrers' ? 'popular/referrers' : traffic[2]);
  else if (request.method === 'GET' && path === '/admin/saved/outcomes') {
    target =
      hub +
      'contents/collector-outcomes.json?ref=collector-outcomes-log&check=' +
      Date.now();
    headers.Accept = 'application/vnd.github.raw+json';
  } else if (
    request.method === 'GET' &&
    path === '/admin/saved/credential-inventory'
  ) {
    target = github + 'coolcode-admin/contents/reports/inventory.json?ref=main';
    headers.Accept = 'application/vnd.github.raw+json';
  } else if (request.method === 'GET' && path === '/admin/saved/drawer-history') {
    target = github + 'coolcode-admin/contents/reports/drawer-history.json?ref=main';
    headers.Accept = 'application/vnd.github.raw+json';
  } else if (request.method === 'GET' && path === '/admin/saved/search-console') {
    target = github + 'coolcode-admin/contents/reports/search-console.json?ref=main';
    headers.Accept = 'application/vnd.github.raw+json';
  } else if (request.method === 'GET' && path === '/admin/saved/url-inspection') {
    target = github + 'coolcode-admin/contents/reports/url-inspection.json.gz?ref=main';
    headers.Accept = 'application/vnd.github.raw+json';
  } else if (request.method === 'GET' && path === '/admin/saved/metrics') {
    target =
      'https://coolcode-admin-metrics.jeffdyer.workers.dev/admin/cloudflare';
    headers.Origin = ORIGIN;
  } else if (request.method === 'GET' && path === '/admin/saved/featured') {
    target = hub + 'contents/data/featured.json?ref=main';
  } else if (request.method === 'POST' && path === '/admin/saved/check') {
    target = hub + 'actions/workflows/service-monitor.yml/dispatches';
    headers['X-GitHub-Api-Version'] = '2026-03-10';
    method = 'POST';
    payload = JSON.stringify({ ref: 'main' });
  } else if (request.method === 'POST' && path === '/admin/saved/featured') {
    const data = await body(request, 8192);
    let config;
    try {
      config = JSON.parse(atob(data.content));
    } catch {
      return errorResponse(400, 'Invalid lineup.');
    }
    const valid = (ids) =>
      Array.isArray(ids) &&
      ids.length === 4 &&
      new Set(ids).size === 4 &&
      ids.every((id) => toolList.includes(id));
    if (
      !/^[a-f0-9]{40}$/.test(data.sha) ||
      !config ||
      !['ab', 'fixed'].includes(config.mode) ||
      typeof config.experiment !== 'string' ||
      config.experiment.length > 48 ||
      !experimentName.test(config.experiment) ||
      !valid(config.a) ||
      !valid(config.b)
    )
      return errorResponse(400, 'Invalid lineup.');
    if (config.mode === 'ab' && config.a.join() === config.b.join())
      return errorResponse(400, 'Identical lineups.');
    const { mode, experiment, a, b } = config;
    target = hub + 'contents/data/featured.json';
    method = 'PUT';
    payload = JSON.stringify({
      branch: 'main',
      sha: data.sha,
      message: 'Update homepage featured tools',
      content: btoa(JSON.stringify({ mode, experiment, a, b }, null, 2) + '\n'),
    });
  } else return errorResponse(404, 'Unknown dashboard operation.');
  if (payload) headers['Content-Type'] = 'application/json';
  const init = {
    method,
    headers,
    body: payload,
    redirect: /** @type {const} */ ('manual'),
    cache: /** @type {const} */ ('no-store'),
    signal: AbortSignal.timeout(17000),
  };
  const response =
    path === '/admin/saved/metrics'
      ? await metrics.fetch(new Request(target, init))
      : await fetch(target, init);
  // GitHub also uses 403 for request budgets. Preserve genuine permission
  // refusals and never copy an upstream error body to the administrator.
  if (path === '/admin/saved/credential-inventory' && response.status === 403 &&
      (response.headers.get('X-RateLimit-Remaining') === '0' || response.headers.has('Retry-After')))
    return errorResponse(429, 'Private report request limit reached.');
  if (!response.ok)
    return errorResponse(
      response.status >= 400 ? response.status : 502,
      'Dashboard source unavailable.',
    );
  if (response.status === 204) return { status: 204 };
  if (method === 'PUT') return { body: { saved: true } };
  if (path === '/admin/saved/url-inspection') {
    // Relay only the report bytes. No upstream headers, cookies or redirects.
    return {
      rawResponse: new Response(response.body, { headers: { 'Content-Type': 'application/gzip' } }),
    };
  }
  const data = await response.json();
  const result = traffic?.[2] === 'referrers' ? repoReferrers(data) : data;
  if (traffic && result === null) return errorResponse(502, 'Dashboard source unavailable.');
  return {
    body: result,
    headers: response.headers.has('Date')
      ? { Date: response.headers.get('Date') }
      : {},
  };
}
