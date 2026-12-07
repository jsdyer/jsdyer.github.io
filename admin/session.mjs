// This preference carries no authority. The browser supplies the partitioned
// HttpOnly cookie only on explicit owner requests to the fixed collector.
const preference = 'coolcode:admin:remember';
export function preferenceKey() {
  return preference;
}
export function savedPreference() {
  try {
    return localStorage.getItem(preference);
  } catch {
    return null;
  }
}
export function setPreference(value) {
  if (value) localStorage.setItem(preference, value);
  else localStorage.removeItem(preference);
}
async function savedRequest(path, init, token) {
  const { SERVICE } = await import('../assets/service.mjs');
  const url = new URL(path, SERVICE);
  if (
    url.origin !== 'https://coolcode-visitor-api.jeffdyer.workers.dev' ||
    !url.pathname.startsWith('/admin/')
  )
    throw Error('Unknown dashboard service.');
  const headers = new Headers({ 'X-CoolCode-Session': '1' });
  if (token) headers.set('Authorization', 'Bearer ' + token);
  if (init.body) headers.set('Content-Type', 'application/json');
  return fetch(url, {
    method: init.method,
    body: init.body,
    signal: init.signal,
    headers,
    credentials: 'include',
    cache: 'no-store',
    redirect: 'error',
    referrerPolicy: 'no-referrer',
  });
}
export async function remember(token, signal) {
  const r = await savedRequest(
    '/admin/session',
    { method: 'POST', signal },
    token,
  );
  if (!r.ok)
    throw Object.assign(
      Error(
        [401, 403].includes(r.status)
          ? 'The owner token was not accepted.'
          : 'Could not save this session. Try again or leave the box unchecked.',
      ),
      { status: r.status, signIn: true },
    );
}
export async function forget() {
  const r = await savedRequest('/admin/session', {
    method: 'DELETE',
    signal: AbortSignal.timeout(12000),
  });
  if (!r.ok) throw Error('Sign-out was not confirmed.');
}
export function ownerFetch(session, path, direct, init, fetcher = fetch) {
  if (!session?.saved) return fetcher(direct, init);
  return savedRequest(path, {
    ...init,
    method: init.method === 'PUT' ? 'POST' : init.method,
  });
}
