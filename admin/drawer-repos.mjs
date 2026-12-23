import {repoFromSource} from './interest.mjs';

const pageSize = 100;
const pageLimit = 20; // Bound a refresh even if GitHub keeps returning full pages.
const invalid = () => Error('GitHub returned incomplete repository data. Try refreshing later.');

function day(value) {
  if (value === null) return null;
  // GitHub timestamps are UTC. Reject dates that Date.parse would silently roll over.
  if (typeof value !== 'string' || !/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$/.test(value) ||
      !Number.isFinite(Date.parse(value)) || new Date(value).toISOString() !== value.slice(0,-1) + '.000Z') {
    throw invalid();
  }
  return value.slice(0, 10);
}

async function readPage(page, signal, fetcher) {
  // Build each URL locally. Never follow a pagination URL with a different host.
  const url = 'https://api.github.com/users/jsdyer/repos?type=owner&sort=full_name&direction=asc' +
    '&per_page=' + pageSize + '&page=' + page;
  let response;
  try {
    response = await fetcher(url, {
      headers: {Accept: 'application/vnd.github+json'},
      credentials: 'omit', referrerPolicy: 'no-referrer', cache: 'no-store', redirect: 'error', signal,
    });
  } catch {
    signal.throwIfAborted();
    throw Error('Could not reach GitHub. Try refreshing later.');
  }
  if (!response.ok) {
    if (response.status === 429 || response.headers.get('x-ratelimit-remaining') === '0') {
      throw Error('GitHub’s public request limit was reached. Try again later.');
    }
    throw Error('GitHub could not load public repositories (HTTP ' + response.status + ').');
  }
  let batch;
  try {
    batch = await response.json();
  } catch {
    signal.throwIfAborted();
    throw invalid();
  }
  signal.throwIfAborted();
  if (!Array.isArray(batch) || batch.length > pageSize) throw invalid();
  return batch;
}

// Called on demand. Do not use ownerFetch or send an admin credential to this public endpoint.
export async function loadPublicRepos(catalog, signal, fetcher = fetch) {
  const wanted = new Set(catalog.map(tool => repoFromSource(tool.source)?.toLowerCase()).filter(Boolean));
  const rows = [];
  signal.throwIfAborted();
  if (!wanted.size) return {rows, expected: 0};
  const seen = new Set();
  const deadline = AbortSignal.timeout(60000);
  const request = AbortSignal.any([signal, deadline]);
  for (let page = 1; page <= pageLimit; page++) {
    let batch;
    try {
      batch = await readPage(page, request, fetcher);
    } catch (error) {
      signal.throwIfAborted();
      if (deadline.aborted) throw Error('GitHub took too long to respond. Try refreshing later.');
      throw error;
    }
    request.throwIfAborted();
    for (const repo of batch) {
      if (typeof repo?.name !== 'string' || typeof repo.full_name !== 'string') throw invalid();
      const key = repo.name.toLowerCase();
      if (!wanted.has(key) || repo.full_name.toLowerCase() !== 'jsdyer/' + key ||
          repo.private !== false || repo.visibility !== 'public') continue;
      if (seen.has(key)) throw Error('The GitHub repository list changed during loading. Please refresh.');
      seen.add(key);
      const {name, stargazers_count: stars, forks_count: forks, language} = repo;
      if (![stars, forks].every(n => Number.isSafeInteger(n) && n >= 0) ||
          !(language === null || (typeof language === 'string' && language.trim()))) throw invalid();
      rows.push({name, stars, forks, language, created: day(repo.created_at), pushed: day(repo.pushed_at)});
    }
    if (batch.length < pageSize) {
      rows.sort((a,b) => a.name.localeCompare(b.name, 'en-CA'));
      return {rows, expected: wanted.size};
    }
  }
  throw Error('The public GitHub list exceeded the page limit. No partial totals are shown.');
}
