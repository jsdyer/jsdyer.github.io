import { labels, charts, prepare, select, mix } from "./mix.mjs";
import { button, el, get, render } from "./cards.mjs";

import { byKind, fieldName, selections, narrow, breakdown } from "./breakdown.mjs";

const $ = (id) => document.getElementById(id);
const key = "coolcode:feed:saved";
const fresh = () => crypto.getRandomValues(new Uint32Array(1))[0];
const readSaved = () => {
  try {
    return new Set(JSON.parse(localStorage.getItem(key) || "[]"));
  } catch {
    return new Set();
  }
};
let saved = readSaved(),
  items = [],
  byId = new Map(),
  sourcesPending = true,
  chartIssue = false;
let kind = "all",
  filters = {},
  dimension = "",
  publicOnly = false,
  q = "",
  pin = "",
  seed,
  paused = false,
  deck,
  ended = false,
  entries = [],
  active = new Map(),
  timer,
  request,
  epoch = 0;
const grid = $("cards"),
  mobile = matchMedia("(max-width: 760px)"),
  able = "IntersectionObserver" in window;
const pageSize = 6;
if ("scrollRestoration" in history) history.scrollRestoration = "manual";
function panel(open) {
  $("panel").hidden = mobile.matches && !open;
  // Keep the source switch within reach on long scrolls, including in the
  // phone filter menu. On first arrival it sits above the cards on phones.
  ($("panel").hidden ? $("summary") : $("panel")).prepend($("publicOnly"));
  $("filters").setAttribute("aria-expanded", String(!$("panel").hidden));
}
mobile.onchange = () => panel(false);
$("filters").onclick = () => {
  panel($("panel").hidden);
  if (!$("panel").hidden) $("query").focus();
};
function locationState() {
  const p = new URLSearchParams(location.search);
  kind = Object.hasOwn(labels, p.get("kind")) ? p.get("kind") : "all";
  filters = selections(kind, p);
  dimension = byKind[kind].includes(p.get("by")) ? p.get("by") : byKind[kind][0];
  $("groupSearch").value = "";
  publicOnly = p.get("sources") === "public";
  q = (p.get("q") || "").slice(0, 120);
  pin = p.get("item") || "";
  seed = history.state?.seed ?? fresh();
  paused = !!history.state?.paused;
  $("query").value = q;
}
function urlFor(r, state) {
  const u = new URL("/feed/", location.origin);
  if (publicOnly) u.searchParams.set("sources", "public");
  if (r) {
    u.searchParams.set("item", r.id);
    if (state.at) u.searchParams.set("at", state.at);
    if (Number.isInteger(state.i)) u.searchParams.set("step", state.i);
  } else {
    if (kind !== "all") u.searchParams.set("kind", kind);
    if (q) u.searchParams.set("q", q);
    for (const [key, value] of Object.entries(filters)) u.searchParams.set(key, value);
    if (dimension !== byKind[kind][0]) u.searchParams.set("by", dimension);
  }
  return u.href;
}
function current() {
  let lo = 0,
    hi = entries.length;
  while (lo < hi) {
    const m = (lo + hi) >> 1;
    if (
      entries[m].node.getBoundingClientRect().bottom <
      (mobile.matches ? 76 : 12)
    )
      lo = m + 1;
    else hi = m;
  }
  return Math.min(lo, entries.length - 1);
}
function remember() {
  clearTimeout(timer);
  if (!items.length) return;
  const i = current(),
    node = entries[i]?.node;
  const nearby = entries.slice(Math.max(i - 10, 0), i + 12);
  history.replaceState(
    {
      seed,
      paused,
      ids: entries.map((e) => e.r.id),
      i,
      top: node?.getBoundingClientRect().top,
      nearby: nearby.map((e) => [e.index, e.node.offsetHeight, e.state]),
    },
    "",
  );
}
function track() {
  clearTimeout(timer);
  timer = setTimeout(remember, 180);
}
addEventListener("scroll", track, { passive: true });
addEventListener("pagehide", remember);
document.addEventListener(
  "click",
  (e) => {
    if (e.target.closest("a")) remember();
  },
  true,
);
grid.addEventListener("input", track);
function change(push = true, avoid = "") {
  clearTimeout(request);
  remember();
  pin = "";
  seed = fresh();
  history[push ? "pushState" : "replaceState"]({ seed, paused }, "", urlFor());
  window.scrollTo(0, 0);
  reset({ avoid });
}
function choose(k) {
  if (kind !== k) {
    filters = {};
    dimension = byKind[k][0];
    $("groupSearch").value = "";
  }
  kind = k;
  panel(false);
  change();
  $("stream").focus({ preventScroll: true });
}
function clear() {
  filters = {};
  dimension = "type";
  $("groupSearch").value = "";
  publicOnly = false;
  q = "";
  $("query").value = "";
  choose("all");
}
$("query").oninput = () => {
  clearTimeout(request);
  request = setTimeout(() => {
    q = $("query").value.trim();
    change(false);
  }, 160);
};
$("query").onkeydown = (e) => {
  if (e.key === "Enter") {
    q = $("query").value.trim();
    choose(kind);
  }
};
$("reset").onclick = clear;
$("publicOnly").onclick = () => {
  publicOnly = !publicOnly;
  if (
    publicOnly &&
    kind !== "saved" &&
    kind !== "charts" &&
    !select(items, kind, "", saved, true).length
  ) return choose("all");
  change();
};
$("shuffle").onclick = () => {
  panel(false);
  change(true, entries[0]?.r.id);
};
$("jump").onclick = () => advance(current() + 1);
$("end").querySelector("button").onclick = () =>
  entries.length ? change(true, entries[0].r.id) : clear();
$("top").onclick = (e) => {
  e.preventDefault();
  window.scrollTo(0, 0);
  $("shuffle").focus({ preventScroll: true });
};
let candidates = [];
const countText = n => n.toLocaleString("en-CA");
function pick(key, value) {
  if (filters[key] === value) delete filters[key];
  else filters[key] = value;
  $("groupSearch").value = "";
  $("breakdown").open = false;
  panel(false);
  change();
  $("breakdown").querySelector("summary").focus({ preventScroll: true });
}
function drawGroups() {
  if (!$("breakdown").open) return;
  const rows = breakdown(candidates, filters, dimension);
  const find = $("groupSearch");
  $("findGroup").hidden = rows.length <= 10;
  const q = $("findGroup").hidden ? "" : find.value.trim().toLowerCase();
  const total = rows.reduce((sum, [, n]) => sum + n, 0);
  $("groupHint").textContent = countText(total) + " cards across " + countText(rows.length)
    + " groups. Choose one to browse it. Other filters stay in place.";
  const list = $("groups");
  list.replaceChildren();
  for (const [value, n] of rows) {
    if (!value.toLowerCase().includes(q)) continue;
    const b = button("", () => pick(dimension, value));
    b.setAttribute("aria-pressed", String(filters[dimension] === value));
    b.style.setProperty("--share", (100 * n / total) + "%");
    b.append(el("span", value), el("strong", countText(n)));
    list.append(b);
  }
  if (!list.childElementCount) list.append(el("p", "No matching groups."));
}
function showBreakdown() {
  $("browse").hidden = false;
  const keys = byKind[kind];
  $("breakdown").querySelector("summary").textContent =
    "Break down by " + keys.map(k => fieldName(k).toLowerCase()).slice(0, 3).join(", ") +
    (keys.length > 3 ? " and more" : "");
  $("dimension").replaceChildren(...keys.map(k => new Option(fieldName(k), k)));
  $("dimension").value = dimension;
  $("picks").replaceChildren(...Object.entries(filters).map(([key, value]) => {
    const b = button(fieldName(key) + " · " + value + " ×", () => pick(key, value));
    b.setAttribute("aria-label", "Remove " + fieldName(key) + " filter " + value);
    return b;
  }));
  drawGroups();
}
$("breakdown").ontoggle = drawGroups;
$("dimension").onchange = () => {
  dimension = $("dimension").value;
  $("groupSearch").value = "";
  drawGroups();
};
$("groupSearch").oninput = drawGroups;
function tabs() {
  $("publicOnly").setAttribute("aria-pressed", String(publicOnly));
  $("publicNote").hidden = !publicOnly;
  document.querySelector(".starters").hidden = publicOnly;
  const totals = { all: 0, saved: 0 };
  for (const r of select(items, "all", q, saved, publicOnly)) {
    totals.all++;
    totals[r.kind] = (totals[r.kind] || 0) + 1;
    if (saved.has(r.id)) totals.saved++;
  }
  $("types").replaceChildren(
    ...Object.entries(labels).map(([k, label]) => {
      const b = button(
        publicOnly && k === "all" ? "All public cards" : label,
        () => choose(k),
      );
      b.append(
        el(
          "span",
          sourcesPending && k === "charts"
            ? "…"
            : (totals[k] || 0).toLocaleString("en-CA"),
        ),
      );
      b.setAttribute("aria-pressed", String(k === kind));
      if (
        publicOnly &&
        !totals[k] &&
        !["all", "saved", "charts", kind].includes(k)
      )
        b.hidden = true;
      return b;
    }),
  );
  $("label").textContent =
    (publicOnly && kind === "all" ? "Public sources" : labels[kind]) +
    (q ? " · " + q : "");
  candidates = select(items, kind, q, saved, publicOnly);
  showBreakdown();
  $("count").textContent =
    countText(narrow(candidates, filters).length) +
    " matching cards" +
    (sourcesPending ? " · loading charts…" : "");
}
function setSaved(entry) {
  const b = entry.node.querySelector(".save"),
    on = saved.has(entry.r.id);
  if (b) {
    b.textContent = on ? "★ Saved" : "☆ Save";
    b.setAttribute("aria-pressed", String(on));
  }
}
function toggle(entry) {
  const id = entry.r.id;
  saved.has(id) ? saved.delete(id) : saved.add(id);
  try {
    localStorage.setItem(key, JSON.stringify([...saved]));
  } catch {
    entry.node.querySelector(".message").textContent =
      "Saved for this visit only.";
  }
  if (kind === "saved" && !saved.has(id)) {
    change(false);
    return;
  }
  for (const e of active.keys()) if (e.r.id === id) setSaved(e);
  tabs();
  track();
}
addEventListener("storage", (e) => {
  if (e.key !== key) return;
  saved = readSaved();
  if (kind === "saved") reset();
  else {
    for (const row of active.keys()) setSaved(row);
    tabs();
  }
});
function placeholder(e) {
  const b = button(
    "Show " + e.r.title,
    () => {
      hydrate(e);
      e.node.focus();
    },
    "placeholder",
  );
  e.node.replaceChildren(b);
}
function release(e) {
  if (!active.has(e) || e.node.contains(document.activeElement)) return;
  e.node.style.height = e.node.offsetHeight + "px";
  active.get(e).abort();
  active.delete(e);
  placeholder(e);
}
function hydrate(e) {
  if (!e || active.has(e)) return;
  const ctrl = new AbortController();
  active.set(e, ctrl);
  render(
    e.node,
    e.r,
    e.state,
    {
      kind: choose,
      save: () => toggle(e),
      next: () => advance(e.index + 1),
      url: () => urlFor(e.r, e.state),
    },
    ctrl.signal,
  );
  e.node.style.height = "";
  setSaved(e);
}
const near = able
  ? new IntersectionObserver(
      (changes) => {
        for (const c of changes) {
          const e = entries[+c.target.dataset.index];
          if (e?.node !== c.target) continue;
          c.isIntersecting ? hydrate(e) : release(e);
        }
      },
      { rootMargin: "1250px 0px" },
    )
  : null;
grid.addEventListener("focusout", (e) => {
  const card = e.target.closest("article");
  if (card)
    queueMicrotask(() => {
      const entry = entries[+card.dataset.index];
      if (!able || entry?.node !== card) return;
      const b = card.getBoundingClientRect();
      if (b.bottom < -1250 || b.top > innerHeight + 1250) release(entry);
    });
});
const bottom = able
  ? new IntersectionObserver(
      (changes) => {
        if (
          !paused &&
          !ended &&
          !sourcesPending &&
          changes.at(-1)?.isIntersecting
        )
          add();
      },
      { rootMargin: "860px 0px" },
    )
  : null;
function watchEnd() {
  // Fast scrolling can keep More inside the margin across successive batches.
  // Ask for its initial position again even if it never crossed the boundary.
  bottom?.disconnect();
  if (!paused && !ended && !sourcesPending) bottom?.observe($("more"));
}
function controls() {
  $("pause").hidden = !able;
  $("pause").textContent = paused ? "Resume auto-load" : "Pause auto-load";
  $("pause").setAttribute("aria-pressed", String(paused));
  $("more").hidden = ended;
  $("end").hidden = !ended || sourcesPending;
  $("end").querySelector("p").textContent = entries.length
    ? "You’ve seen this selection."
    : kind === "saved"
      ? "No saved cards match yet. Use ☆ Save to keep one in this browser."
      : "No cards match. Try a shorter search or another kind of card.";
  $("end").querySelector("button").textContent = entries.length
    ? "Shuffle again"
    : "See everything";
  $("jump").disabled = !entries.length;
}
function append(r, state = {}, height = 0) {
  const node = el("article"),
    index = entries.length;
  node.dataset.index = index;
  node.dataset.id = r.id;
  node.tabIndex = -1;
  node.setAttribute("aria-label", r.title);
  node.style.height = (height || 610) + "px";
  const e = { r, node, state, index };
  entries.push(e);
  placeholder(e);
  grid.append(node);
  if (near) near.observe(node);
  else hydrate(e);
}
function add(n = pageSize) {
  if (!deck) return;
  for (let i = 0; i < n; i++) {
    const next = deck.next();
    if (next.done) {
      ended = true;
      break;
    }
    const r = next.value,
      state = {};
    if (!entries.length && pin === r.id) {
      const p = new URLSearchParams(location.search);
      if (p.has("at")) state.at = p.get("at");
      if (/^\d{1,4}$/.test(p.get("step"))) state.i = +p.get("step");
    }
    append(r, state);
  }
  controls();
  watchEnd();
  track();
}
function advance(i) {
  if (i >= entries.length && !ended) add();
  const e = entries[i];
  if (!e) {
    $("end").querySelector("button").focus();
    return;
  }
  panel(false);
  hydrate(e);
  e.node.focus({ preventScroll: true });
  e.node.scrollIntoView({ block: "start" });
}
$("more").onclick = () => {
  const i = entries.length;
  add();
  advance(i);
};
$("pause").onclick = () => {
  paused = !paused;
  controls();
  remember();
  watchEnd();
};
function reset({ resume = false, extend = false, avoid = "" } = {}) {
  clearTimeout(timer);
  epoch++;
  const version = epoch;
  bottom?.disconnect();
  if (!extend) {
    near?.disconnect();
    for (const ctrl of active.values()) ctrl.abort();
    active.clear();
    entries = [];
    grid.replaceChildren();
  }
  const hits = narrow(select(items, kind, q, saved, publicOnly), filters);
  const state = resume ? history.state : null;
  if (state?.ids?.length) {
    const allowed = new Set(hits.map((r) => r.id));
    const positions = new Map(
      (state.nearby || []).map(([i, h, s]) => [i, [s, h]]),
    );
    state.ids.forEach((id, i) => {
      if (allowed.has(id)) append(byId.get(id), ...(positions.get(i) || []));
    });
  }
  const missing = pin && !hits.some((r) => r.id === pin);
  const warnings = [];
  if (chartIssue)
    warnings.push(
      "Data Drawer’s index could not load. Other collections are available. Reload to try the charts again.",
    );
  if (missing && !sourcesPending)
    warnings.push("That card is no longer in this selection.");
  $("notice").textContent = warnings.join(" ");
  $("notice").hidden = !warnings.length;
  tabs();
  ended = false;
  deck = mix(
    hits,
    seed,
    pin,
    entries.map((e) => e.r.id),
    avoid,
  );
  if (!entries.length) add(sourcesPending ? 2 : pageSize);
  else if (entries.length < pageSize) add(pageSize - entries.length);
  controls();
  if (state?.ids?.length && entries.length) {
    const e = entries[Math.min(Math.max(0, state.i), entries.length - 1)];
    hydrate(e);
    const align = () => {
      if (epoch === version)
        window.scrollBy(0, e.node.getBoundingClientRect().top - state.top);
    };
    align();
    requestAnimationFrame(align);
  } else if (!extend) hydrate(entries[0]);
  watchEnd();
  track();
}
function start() {
  $("fallback").hidden = true;
  $("summary").hidden = false;
  document.querySelector(".controls").hidden = false;
  panel(false);
  reset({ resume: true });
}
async function load() {
  locationState();
  const chartRequest = get(
    "/datadrawer/feed/index.json",
    AbortSignal.timeout(18000),
  )
    .then(charts)
    .catch(() => {
      chartIssue = true;
      return [];
    });
  const core = await get("./cards.json");
  const waiting =
    pin.startsWith("chart-") ||
    kind === "charts" ||
    history.state?.ids?.some((id) => id.startsWith("chart-"));
  items = prepare(core);
  byId = new Map(items.map((r) => [r.id, r]));
  if (!waiting) start();
  const extra = prepare(await chartRequest);
  sourcesPending = false;
  items.push(...extra);
  for (const r of extra) byId.set(r.id, r);
  if (waiting) start();
  else reset({ extend: true });
}
addEventListener("popstate", () => {
  if (items.length) {
    locationState();
    reset({ resume: true });
  }
});
load().catch((e) => {
  $("fallback").hidden = false;
  $("notice").hidden = false;
  $("notice").textContent =
    "The mix couldn’t load. Try reloading or use the links below.";
  console.warn(e);
});
