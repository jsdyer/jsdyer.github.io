import {agentFamilies, assets, browserTools, mergedRoots, companions, missingKind, originals} from './inventory.mjs';

// Only allowlisted names or finite groups may reach the archive. In particular,
// never retain arbitrary path segments, search terms, filenames, or build hashes.
const toolFiles = new Set(['index.html', 'app.js', 'app.mjs', 'model.mjs', 'style.css', 'styles.css',
  'favicon.svg', 'config.json', 'data-status.json', 'data/status.json', 'data/latest.json', 'data/index.json',
  'data/current.json', 'data/edition.json', 'data/catalogue.json', 'data/manifest.json', 'data/ledger.json']);
const extensions = new Set(('js mjs cjs css map wasm html json jsonl geojson csv tsv xml yaml txt md ' +
  'png gif jpg jpeg webp avif svg ico woff woff2 ttf otf mp3 mp4 webm ogg wav pdf xlsx parquet ' +
  'sqlite db zip gz tgz tar bz2 xz zst').split(' '));

// Collapse only exact, reviewed parent/child prefixes to their historical
// identity. This internal path is never emitted as a label without validation.
export function archivePath(path) {
  if (!path.startsWith('/')) return path;
  const child = path.indexOf('/', 1);
  if (child < 0) return path;
  const rest = path.indexOf('/', child + 1);
  const root = rest < 0 ? path : path.slice(0, rest);
  return mergedRoots.has(root) ? path.slice(child) : path;
}

function watchedName(path) {
  if (originals.has(path)) return path;
  let label = path;
  if (path.endsWith('.compact.gz')) {
    label = path.replace(/\.[a-f0-9]{16}\.compact\.gz$/, '.*.compact.gz');
  } else if (path.startsWith('/tradelicence/data/search-')) {
    label = path.replace(/-[a-f0-9]{20}\.json$/, '-*.json');
  } else if (/^\/flightweather\/data\/stations\/[A-Z0-9]{4}\.json$/.test(path)) {
    label = '/flightweather/data/stations/*.json';
  } else if (/^\/museumdrawer\/library\/[0-9a-f]{12}\/[bw]\d{1,4}\.json$/.test(path)) {
    label = '/museumdrawer/library/*/*.json';
  } else if (/^\/transitreceipt\/data\/months\/\d{4}-(0[1-9]|1[0-2])\.json\.gz$/.test(path)) {
    label = '/transitreceipt/data/months/*.json.gz';
  }
  return companions.has(label) ? label : null;
}

function fileGroup(path, tool) {
  if (assets.has(path)) return path;
  const prefix = tool ? '/' + tool + '/' : '/';
  if (tool && toolFiles.has(path.slice(prefix.length))) return path;
  const dot = path.lastIndexOf('.');
  if (dot < 0 || dot < path.length - 8) return null;
  const ext = path.slice(dot + 1).toLowerCase();
  return extensions.has(ext) ? prefix + '*.' + ext : null;
}

function declaredFamily(userAgent) {
  if (!userAgent || typeof userAgent !== 'string') return null;
  // Ignore contact URLs. A software declaration alone cannot verify an operator.
  const agent = userAgent.slice(0,1024).replace(/https?:\/\/[^\s;)]+/gi, '');
  // Separate our declared probes from generic headless browsers. This
  // label is for reporting only, never for access or trust decisions.
  if (/^CoolCodeCheck\/\d/i.test(agent) ||
      /^CoolCode (?:catalogue dates|catalogue link audit|delivery check|provider health|edition comparison|public data highlights|deployment verification|release verification)(?:[/\s]|$)/i.test(agent) ||
      /^CoolCode-(?:Publication-Check|RobotWatch)\/\d/i.test(agent)) return 'CoolCode checks';
  // Frequently seen in HTTP requests without a corresponding page event.
  if (/\bShapBot\b/i.test(agent)) return 'ShapBot';
  if (/\bMirendilBot\b/i.test(agent)) return 'MirendilBot';
  if (/\bRiverBot\b/i.test(agent)) return 'RiverBot';
  for (const [name, pattern] of agentFamilies) if (pattern.test(agent)) return name;
  return null;
}

export function classify(path, userAgent, status = 404) {
  const family = declaredFamily(userAgent);
  const raw = typeof path === 'string' ? path.split(/[?#]/, 1)[0] : '';
  // A collector may provide the response status to skip 404 categorization on successes.
  const kind = status === 404 ? missingKind(path) : null;
  if (!raw.startsWith('/') || raw.length > 8192 || kind === 'malformed' ||
      /%(?:2f|5c|3f|23|25)/i.test(raw)) {
    return {tool:null, file:null, watched:false, family, kind};
  }
  let clean = raw;
  if (raw.includes('%')) {
    try { clean = decodeURIComponent(raw); }
    catch { return {tool:null, file:null, watched:false, family, kind}; }
  }
  if (/[\x00-\x1f\x7f-\x9f\\]|(?:^|\/)\.{1,2}(?:\/|$)/.test(clean)) {
    return {tool:null, file:null, watched:false, family, kind};
  }
  clean = archivePath(clean);
  const segment = clean.split('/', 2)[1];
  const tool = browserTools.has(segment) ? segment : null;
  const watched = tool && !clean.includes('*') ? watchedName(clean) : null;
  return {tool, file:watched || fileGroup(clean, tool), watched:!!watched, family, kind};
}
