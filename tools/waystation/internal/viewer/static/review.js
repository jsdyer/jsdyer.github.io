"use strict";

// Only walk archived metadata. Page references count once per URL, even
// when a shared stylesheet links to the same file through several imports.
function captureReview(snapshot, workLimit = 500000) {
  const resources = snapshot.resources || [];
  const index = new Map(resources.map(r => [r.url, r]));
  for (const r of resources) {
    // Mirror replay. A separately recorded destination wins over an alias.
    if (r.final_url && !index.has(r.final_url)) index.set(r.final_url, r);
  }
  const origin = value => {
    try {
      const url = new URL(value);
      if (url.protocol === "http:" || url.protocol === "https:") return url.origin;
    } catch { /* Invalid or old metadata cannot establish capture scope. */ }
    return null;
  };
  const origins = new Set((snapshot.seeds || []).map(origin).filter(Boolean));
  const gaps = new Map(), outside = new Set();
  let truncated = false;
  pages: for (const page of resources) {
    if (!isCaptured(page) || !isPage(page)) continue;
    const visited = new Set(), counted = new Set(), pending = [page];
    while (pending.length) {
      const item = pending.pop();
      if (visited.has(item.url)) continue;
      visited.add(item.url);
      for (const address of item.links || []) {
        if (--workLimit < 0) { truncated = true; break pages; }
        const target = index.get(address);
        if (target && isCaptured(target)) {
          if (target.media_type?.split(";")[0].trim().toLowerCase() === "text/css" && !visited.has(target.url)) pending.push(target);
          continue;
        }
        if (!target && !origins.has(origin(address))) {
          outside.add(address);
          continue;
        }
        const key = target?.url || address;
        if (counted.has(key)) continue;
        counted.add(key);
        if (!gaps.has(key)) gaps.set(key, {
          url:key, error:target?.error || (target ? "No body stored" : "Absent from this capture"),
          example:page, count:0
        });
        gaps.get(key).count++;
      }
    }
  }
  return {
    rows:[...gaps.values()].sort((a,b) => b.count - a.count || a.url.localeCompare(b.url)),
    excluded:outside.size, truncated
  };
}
