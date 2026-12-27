// Community Directory is a site section. Only its registered feature has
// a separate counter, and the section stays out of the public tool list.
function directoryFeature(tool) {
  return tool.parent === 'directory' && tool.id === 'doctorcompass';
}

export function measuredFeatures(catalog, entries) {
  const parents = new Map(catalog.map(t => [t.id, t]));
  return entries.filter(t => !parents.has(t.id) && (directoryFeature(t) ||
    parents.get(t.parent)?.access === 'browser')).map(t => ({
    ...t, access: 'browser', url: '/' + t.parent + '/' + (t.path || t.id + '/'),
    genre: directoryFeature(t) ? 'Maps, trails & history' : parents.get(t.parent).genre,
  }));
}

// Scope comparisons to the registered feature pair. Other directory pages
// are site traffic, even when their paths contain familiar tool names.
export function featurePaths(catalog) {
  const ids = new Set(catalog.filter(t => t.access === 'browser').map(t => t.id));
  return new Map(catalog.filter(t => t.access === 'browser' && t.parent && !t.path &&
    (directoryFeature(t) || ids.has(t.parent))).map(t => [t.parent + '/' + t.id, t.id]));
}

// Only the local catalogue supplies destinations. Historical IDs and imported
// CSV values must never become arbitrary URLs in the signed-in dashboard.
export function verificationLink(tool) {
  if (!tool || !/^[a-z0-9]+(?:-[a-z0-9]+)*$/.test(tool.id)) return '';
  const a = document.createElement('a');
  a.href = '?tool=' + tool.id + '#verification';
  a.dataset.verifyTool = tool.id;
  a.textContent = 'Verification map';
  a.title = 'Inspect checks for ' + tool.title;
  return a;
}
export function catalogueLink(tool, fallback) {
  if (!tool) return fallback;
  const id = tool.id;
  const path = tool.url ?? "/" + id + "/";
  const merged = /^[a-z0-9]+(?:-[a-z0-9]+)*$/.test(tool.parent || '') &&
    /^[a-z0-9]+(?:-[a-z0-9]+)*$/.test(id) &&
    (path === '/' + tool.parent + '/' + id + '/' ||
     /^(?:[a-z0-9]+(?:-[a-z0-9]+)*\/)+$/.test(tool.path || '') && path === '/' + tool.parent + '/' + tool.path);
  if (!merged && !/^\/[a-z0-9]+(?:-[a-z0-9]+)*\/$/.test(path)) return tool.title;
  const link = document.createElement("a");
  link.textContent = tool.title;
  link.href = path;
  link.target = "_blank";
  link.rel = "noopener noreferrer";
  link.referrerPolicy = "no-referrer";
  link.title = "Open " + tool.title + " in a new tab";
  return link;
}
