// A category gets turns independently of its size. Within it, give each
// subject one turn before coming back to another item on the same subject.
export const labels = {
  all: "Everything",
  tools: "Tools",
  charts: "Data Drawer",
  visuals: "Visuals & maps",
  science: "Science Arcade",
  cabinet: "Curiosity Cabinet",
  facts: "Facts & quizzes",
  space: "NASA · APOD",
  latest: "Data observations",
  news: "News & updates",
  saved: "Saved",
};
export function random(seed) {
  let n = Number(seed) >>> 0;
  return () => {
    n = (Math.imul(n, 1664525) + 1013904223) >>> 0;
    return n / 4294967296;
  };
}
export function shuffle(input, rnd) {
  const a = [...input];
  for (let i = a.length - 1; i > 0; i--) {
    const j = Math.floor(rnd() * (i + 1));
    [a[i], a[j]] = [a[j], a[i]];
  }
  return a;
}
export function charts(index) {
  return index.cards
    .filter(
      (c) =>
        (index.groups[c.k]?.publicSource === true ||
          index.groups[c.k]?.independent === true) &&
        /^[a-z0-9-]+$/.test(c.slug),
    )
    .map((c) => {
      const g = index.groups[c.k];
      return {
        id: "chart-" + c.slug,
        kind: "charts",
        topic: g.topic,
        owner: c.k,
        series: c.id,
        slug: c.slug,
        featured: c.featured,
        world: c.world === true,
        game: c.game,
        group: g,
        title: c.title,
        source: g.url,
        publicSource: g.publicSource === true,
        publisher: g.publisher,
        tags: [c.words, g.name, g.keywords].join(" "),
        url:
          "/datadrawer/?stream=1&card=" +
          c.slug +
          (g.publicSource ? "" : "&sources=all"),
        action: "Explore in Data Drawer",
      };
    });
}
const clean = (s) =>
  s
    .normalize("NFD")
    .replace(/\p{M}/gu, "")
    .toLowerCase()
    .replace(/[^\p{L}\p{N}]+/gu, " ")
    .trim();
export function prepare(rows) {
  return rows.map((r) => ({
    ...r,
    search: clean(
      [
        labels[r.kind],
        r.title,
        r.topic,
        r.label,
        r.text,
        r.tags,
        r.owner,
        r.publisher,
        ...(r.references || []).map((x) => x[0]),
        r.credit,
        r.action,
        r.date,
        ...(r.links || []).map((x) => x[0]),
      ]
        .filter(Boolean)
        .join(" "),
    ),
  }));
}
export function select(rows, kind, q, saved, publicOnly = false) {
  const words = clean(q || "")
    .split(" ")
    .filter(Boolean);
  return rows.filter(
    (r) =>
      (!publicOnly || r.publicSource === true) &&
      (kind === "all" ||
        r.kind === kind ||
        (kind === "saved" && saved.has(r.id))) &&
      words.every((w) => r.search.includes(w)),
  );
}
function deal(items, rnd) {
  const buckets = new Map();
  for (const r of shuffle(items, rnd)) {
    const key = r.owner || r.topic;
    if (!buckets.has(key)) buckets.set(key, []);
    buckets.get(key).push(r);
  }
  const out = [];
  while (buckets.size)
    for (const key of shuffle(buckets.keys(), rnd)) {
      const pile = buckets.get(key);
      out.push(pile.pop());
      if (!pile.length) buckets.delete(key);
    }
  return out;
}
function pack(items, rnd) {
  const kind = items[0].kind;
  if (kind === "charts") {
    const a = deal(
        items.filter((r) => r.featured),
        rnd,
      ),
      b = deal(
        items.filter((r) => !r.featured),
        rnd,
      );
    const out = [];
    for (let i = 0; i < Math.max(a.length, b.length); i++) {
      if (a[i]) out.push(a[i]);
      if (b[i]) out.push(b[i]);
    }
    return out;
  }
  if (["latest", "news", "space"].includes(kind)) {
    // The first few observations should be timely. Rotate publishers among them.
    const recent = [...items].sort((a, b) => b.date.localeCompare(a.date));
    if (kind === "space") return recent;
    return [
      recent[0],
      ...deal(recent.slice(1, 16), rnd),
      ...deal(recent.slice(16), rnd),
    ];
  }
  return deal(items, rnd);
}
const turns = [
  "visuals",
  "facts",
  "charts",
  "tools",
  "space",
  "cabinet",
  "latest",
  "science",
  "news",
  "tools",
  "charts",
  "visuals",
  "facts",
  "tools",
  "latest",
  "charts",
];
export function* mix(items, seed, pinned = "", prefix = [], avoid = "") {
  const rnd = random(seed),
    pools = new Map(),
    groups = new Map(),
    byId = new Map(items.map((r) => [r.id, r]));
  const used = new Set(prefix);
  if (byId.has(pinned) && !used.has(pinned)) {
    used.add(pinned);
    yield byId.get(pinned);
  }
  for (const r of items) {
    if (!groups.has(r.kind)) groups.set(r.kind, []);
    groups.get(r.kind).push(r);
  }
  const last = new Map();
  const mixed = groups.size > 1;
  const seenKinds = new Set([...used].map((id) => byId.get(id)?.kind));
  for (const [k, group] of groups) {
    const dated = ["space", "latest", "news"].includes(k);
    const sorted =
      !mixed && dated
        ? avoid
          ? shuffle(group, rnd)
          : [...group].sort((a, b) => b.date.localeCompare(a.date))
        : pack(group, rnd);
    const pile = sorted.filter((r) => !used.has(r.id));
    // Prefer an actual picture in the mixed feed. The dedicated APOD list
    // keeps the newest date first, including video days.
    if (mixed && k === "space") {
      const pictures = pile.slice(0, 7).filter((r) => r.image);
      if (pictures.length) {
        const pick = pictures[Math.floor(rnd() * pictures.length)];
        pile.splice(pile.indexOf(pick), 1);
        pile.unshift(pick);
      }
    }
    if (mixed && k === "charts" && rnd() < 0.36) {
      const picks = pile.filter((r) =>
        [
          "radar",
          "langley-glow",
          "bread-price",
          "luna",
          "halifax-glow",
        ].includes(r.slug),
      );
      if (picks.length) {
        const pick = picks[Math.floor(rnd() * picks.length)];
        pile.splice(pile.indexOf(pick), 1);
        pile.unshift(pick);
      }
    }
    pools.set(k, pile.reverse());
    last.set(k, used.size);
  }
  let n = used.size,
    previous = byId.get(prefix.at(-1) || pinned),
    round = 0;
  // Rotate all available kinds before the weighted rounds. A slow chart
  // index can join after the opening cards without displacing them.
  const first = shuffle(
    ["visuals", "science", "charts", "space", "cabinet"],
    rnd,
  ).find((k) => groups.has(k) && !seenKinds.has(k));
  const opening = [
    ...new Set([
      first,
      "facts",
      "charts",
      "tools",
      "space",
      "visuals",
      "cabinet",
      "latest",
      "science",
      "news",
    ]),
  ].filter((k) => groups.has(k) && !seenKinds.has(k));
  const continuous = mixed && items.length > 100;
  while (true) {
    let added = 0;
    const order = round++ || !opening.length ? shuffle(turns, rnd) : opening;
    for (const k of order) {
      if (!pools.has(k)) continue;
      const pile = pools.get(k);
      if (
        !pile.length &&
        continuous &&
        n - last.get(k) >= Math.min(100, items.length - 1)
      ) {
        pile.push(...pack(groups.get(k), rnd).reverse());
      }
      if (!pile.length) continue;
      const clash = (r) =>
        previous &&
        (r.url === previous.url || (r.owner && r.owner === previous.owner));
      if (!n && pile.length > 1 && pile.at(-1).id === avoid)
        pile.unshift(pile.pop());
      if (mixed && clash(pile.at(-1)) && pile.length > 1) {
        const alt = pile.findLastIndex((r) => !clash(r));
        if (alt >= 0)
          [pile[alt], pile[pile.length - 1]] = [pile.at(-1), pile[alt]];
      }
      previous = pile.pop();
      last.set(k, n++);
      added++;
      yield previous;
    }
    if (!added) {
      if (!continuous) return;
      // A filtered mix can exhaust every small collection together.
      const oldest = [...groups.keys()].sort(
        (a, b) => last.get(a) - last.get(b),
      )[0];
      pools.set(oldest, pack(groups.get(oldest), rnd).reverse());
    }
  }
}
