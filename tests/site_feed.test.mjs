import test from "node:test";
import assert from "node:assert/strict";
import { mix, prepare, charts, select, labels } from "../assets/feed/mix.mjs";
const kinds = Object.keys(labels).filter((k) => !["all", "saved"].includes(k));
const make = (kind, n) =>
  Array.from({ length: n }, (_, i) => ({
    id: kind + i,
    kind,
    topic: "Topic " + (i % 8),
    title: "Montréal " + i,
    url: "/" + kind + i,
    date: "2025-01-01",
    featured: i < 6,
  }));
const all = kinds.flatMap((k) =>
  make(k, k === "charts" ? 7300 : k === "cabinet" ? 6 : 120),
);
function take(g, n) {
  const a = [];
  while (a.length < n) {
    const x = g.next();
    if (x.done) break;
    a.push(x.value);
  }
  return a;
}
test("a large chart collection cannot crowd out the other sources", () => {
  const first = take(mix(all, 31), 100);
  assert.deepEqual(
    new Set(first.slice(0, kinds.length).map((r) => r.kind)),
    new Set(kinds),
  );
  assert.equal(new Set(first.map((r) => r.id)).size, 100);
  assert.deepEqual(first, take(mix(all, 31), 100));
  assert.notDeepEqual(first, take(mix(all, 32), 100));
  const stream = take(mix(all, 17), 900);
  assert.equal(stream.length, 900);
  for (const kind of kinds)
    assert.ok(
      stream.slice(-180).some((r) => r.kind === kind),
      kind,
    );
});
test("late chart arrival retains the opening and deals other kinds next", () => {
  const start = take(
    mix(
      all.filter((r) => r.kind !== "charts"),
      77,
    ),
    2,
  );
  const more = take(
    mix(
      all,
      77,
      "",
      start.map((r) => r.id),
    ),
    kinds.length - 2,
  );
  assert.equal(
    new Set([...start, ...more].map((r) => r.kind)).size,
    kinds.length,
  );
});
test("a single collection ends after every eligible item, including a pinned one", () => {
  const tools = make("tools", 405);
  const seen = [...mix(tools, 2, "tools404")];
  assert.equal(seen[0].id, "tools404");
  assert.equal(seen.length, 405);
  assert.equal(new Set(seen.map((r) => r.id)).size, 405);
  assert.deepEqual([...mix([], 12)], []);
});
test("small filtered mixtures stop and larger ones can keep going", () => {
  assert.equal(
    [...mix([...make("news", 3), ...make("space", 1)], 1)].length,
    4,
  );
  assert.equal(
    take(mix([...make("news", 60), ...make("tools", 55)], 1), 600).length,
    600,
  );
});
test("only reviewed charts enter and search respects accent, kind and saves", () => {
  const index = {
    groups: {
      a: { publicSource: true, name: "Québec", topic: "Travel" },
      b: { name: "Other" },
      c: { publicSource: "false", name: "Unchecked" },
    },
    cards: [
      { k: "a", id: "n", slug: "n", title: "Tides" },
      { k: "b", slug: "private" },
      { k: "c", slug: "unchecked" },
      { k: "a", slug: "../bad" },
    ],
  };
  const rows = prepare([...charts(index), ...make("tools", 3)]);
  assert.equal(rows.length, 4);
  assert.equal(
    select(rows, "charts", "quebec tides", new Set())[0].series,
    "n",
  );
  assert.equal(
    select(rows, "saved", "Montreal", new Set(["tools2"]))[0].id,
    "tools2",
  );
  assert.equal(select(rows, "tools", "tides", new Set()).length, 0);
  const saved = new Set(["tools2", "chart-n"]);
  assert.deepEqual(
    select(rows, "saved", "Quebec", saved, true).map((r) => r.id),
    ["chart-n"],
  );
  assert.deepEqual(
    select(rows, "all", "", saved, true).map((r) => r.id),
    ["chart-n"],
  );
  assert.equal(select(rows, "saved", "", saved).length, 2);
});
test("a dated filter starts newest and Shuffle can lead with an older card", () => {
  const dates = make("space", 8).map((r, i) => ({
    ...r,
    date: "2026-12-0" + (i + 1),
  }));
  assert.equal(mix(dates, 3).next().value.id, "space7");
  assert.notEqual(mix(dates, 3, "", [], "space7").next().value.id, "space7");
});

test("reviewed independent charts stay in the full mix and reopen there", () => {
  const rows = prepare(
    charts({
      groups: {
        a: {
          independent: true,
          publicSource: false,
          name: "Crawls",
          topic: "Technology",
        },
      },
      cards: [{ k: "a", id: "desktop", slug: "dial-up", title: "Modem" }],
    }),
  );
  assert.equal(rows.length, 1);
  assert.match(rows[0].url, /sources=all/);
  assert.equal(select(rows, "charts", "", new Set(), true).length, 0);
});

import { breakdown, narrow, selections, byKind } from "../assets/feed/breakdown.mjs";

test("news series share the same cards and combine with month filters", () => {
  const rows = make("news", 4);
  rows[0].series = rows[1].series = "Five things to try";
  rows[1].date = "2025-02-01";
  rows[2].series = "Canadian data in action";
  const params = new URLSearchParams("series=Five+things+to+try&month=2025-01");
  const filters = selections("news", params);
  assert.deepEqual(narrow(rows, filters), [rows[0]]);
  assert.deepEqual(narrow(rows, { series: "Other news" }), [rows[3]]);
  assert.deepEqual(selections("charts", params), {});
});

test("breakdowns count actual cards and intersect collection, source and subject", () => {
  const rows = charts({
    groups: {
      first: { name:"Bread", topic:"Prices", publisher:"Office", publicSource:true, url:"https://a.org/1" },
      second: { name:"Rice", topic:"Prices", publisher:"Office", publicSource:true, url:"https://a.org/2" },
      extra: { name:"Crops", topic:"Land", publisher:"Archive", independent:true, url:"https://b.org/" },
    },
    cards: ["first","first","second","extra"].map((k,i)=>({k,slug:"c"+i,world:i===0})),
  });
  assert.deepEqual(Object.keys(byKind).sort(),Object.keys(labels).sort());
  assert.deepEqual(breakdown(rows,{}, "publisher"), [["Office",3],["Archive",1]]);
  const f = selections("charts",new URLSearchParams("website=a.org&collection=Rice&access=Install"));
  assert.deepEqual(f,{website:"a.org",collection:"Rice"});
  assert.deepEqual(breakdown(rows,f,"collection"),[["Bread",2],["Rice",1]]);
  assert.deepEqual(narrow(rows,f),[rows[2]]);
  assert.deepEqual(narrow(rows,{selection:"World Tour"}),[rows[0]]);
  assert.deepEqual(breakdown([],f,"collection"),[]);
});
