const base = 'https://coolcode-beacons.jeffdyer.workers.dev/lights';
export const validId = id => typeof id === 'string' && /^[a-f0-9]{32}$/.test(id);
export const validKey = key => typeof key === 'string' && /^[a-f0-9]{64}$/.test(key);

async function request(method, id, key, design) {
  if (method !== 'POST' && !validId(id)) throw Error('This light needs its complete address.');
  if (key !== undefined && !validKey(key)) throw Error('Check the private edit code.');
  const headers = {};
  if (key) headers.Authorization = 'Bearer ' + key;
  if (design) headers['Content-Type'] = 'application/json';
  const abort = new AbortController();
  const timer = setTimeout(() => abort.abort(), 45000);
  let response, data;
  try {
    response = await fetch(base + (id ? '/' + id : ''), {
      method, headers, body:design ? JSON.stringify({design}) : undefined,
      credentials:'omit', redirect:'error', cache:'no-store', referrerPolicy:'no-referrer', signal:abort.signal
    });
    data = await response.json();
  } catch {
    throw Error('Could not confirm the request. Check your connection and try again.');
  } finally { clearTimeout(timer); }
  if (!response.ok) throw Error(data.error || 'The lighthouse service could not complete this request.');
  return data;
}
export async function loadLight(id,key) {return (await request('GET',id,key)).design;}
export const createLight = design => request('POST',null,undefined,design);
export const updateLight = (id,key,design) => request('PUT',id,key,design);
export const removeLight = (id,key) => request('DELETE',id,key);
