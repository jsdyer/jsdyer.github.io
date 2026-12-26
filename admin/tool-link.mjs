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
    /^[a-z0-9]+(?:-[a-z0-9]+)*$/.test(id) && path === '/' + tool.parent + '/' + id + '/';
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
