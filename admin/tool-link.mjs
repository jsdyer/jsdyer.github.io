// Only the local catalogue supplies destinations. Historical IDs and imported
// CSV values must never become arbitrary URLs in the signed-in dashboard.
export function catalogueLink(tool, fallback) {
  if (!tool) return fallback;
  const id = tool.id;
  const path = tool.url ?? "/" + id + "/";
  if (!/^\/[a-z0-9]+(?:-[a-z0-9]+)*\/$/.test(path)) return tool.title;
  const link = document.createElement("a");
  link.textContent = tool.title;
  link.href = path;
  link.target = "_blank";
  link.rel = "noopener noreferrer";
  link.referrerPolicy = "no-referrer";
  link.title = "Open " + tool.title + " in a new tab";
  return link;
}
