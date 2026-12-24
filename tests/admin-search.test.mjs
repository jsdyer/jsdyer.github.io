import assert from "node:assert/strict";
import { test } from "node:test";
import { readChartReport, explainChart, readQueryReport, readSearchReport } from "../admin/search-report.mjs";

const catalog = [{ id: "nightfinder", title: "Nightfinder", access: "browser" },
                 { id: "install", title: "Install guide", access: "install" }];
test("imports local Pages export and weights canonical tool groups", () => {
  const csv = '\uFEFFTop pages,Clicks,Impressions,CTR,Position,Note\r\n'
    + '"https://coolcode.ca/nightfinder/?q=a,b",9,"1,000",0.9%,4,"escape ""and""\nwrap"\r\n'
    + 'https://coolcode.ca/nightfinder/path,3,500,.6%,7,\r\n'
    + 'https://coolcode.ca/,5,50,10%,10,\r\nhttps://example.org/nightfinder/,1,1,100%,1,\r\n'
    + 'https://coolcode.ca/field-notes/reading/,2,2,100%,1,\r\n'
    + 'https://coolcode.ca/install/,2,2,100%,1,\r\n'
    + 'https://coolcode.ca/nightfinder/,~,12,0%,0,\r\n';
  assert.deepEqual(readSearchReport(csv, catalog), {
    tools: [{ id: "nightfinder", title: "Nightfinder", clicks: 12, impressions: 1500,
              ctr: 12 / 1500, position: 5 }], unmatched: 4, invalid: 1,
  });
});
test("reads semicolon export and distinguishes absent or zero denominator metrics", () => {
  const result = readSearchReport('Pages;Clics;Impressions;Position moyenne\r\nhttps://coolcode.ca/nightfinder/;0;25;5,4', catalog);
  assert.equal(result.tools[0].position, 5.4);
  const empty = readSearchReport('Top pages,Clicks,Impressions\nhttps://coolcode.ca/nightfinder/,0,0', catalog);
  assert.equal(empty.tools[0].ctr, null);
  assert.equal(empty.tools[0].position, null);
});
test("rejects wrong dimension or malformed CSV", () => {
  for (const csv of ['Queries,Clicks,Impressions\nhello,2,3', 'Top pages,Clicks,Impressions\n"oops,2,3',
                       'Top pages,Clicks,Impressions\n"url"x,2,3'])
    assert.throws(() => readSearchReport(csv, catalog));
});

test("organizes actual query rows without assigning them to arbitrary pages", () => {
  const csv = 'Requêtes les plus fréquentes;Clics;Impressions;Position moyenne\n"Halifax; port";2;10;3,5\nlangley;0;0;\n;1;2;1\nbad;?;4;1';
  assert.deepEqual(readQueryReport(csv), { queries: [
    {phrase: "Halifax; port", clicks: 2, impressions: 10, ctr: 0.2, position: 3.5},
    {phrase: "langley", clicks: 0, impressions: 0, ctr: null, position: null},
  ], invalid: 2 });
  assert.throws(() => readQueryReport("Top pages,Clicks,Impressions"));
});

const now = new Date("2026-12-16T07:30Z"); // Still Dec 15 in Pacific time.
const day = n => "2026-12-" + String(n).padStart(2, "0");
const header = "Date,Clicks,Impressions,CTR,Position";
const chart = rows => [header, ...rows].join("\r\n");
const days = Array.from({length: 14}, (_, i) => day(i + 1) + "," +
  (i === 0 ? '60,"1,200",99%,12' : i < 7 ? "5,100,99%,6" : "4,50,99%,5"));

test("daily chart compares consecutive weeks in Pacific time using clicks and weighted position", () => {
  const report = readChartReport(chart([...days, day(15) + ",999,1000,99%,1"].reverse()), now);
  assert.deepEqual(report, {
    before: {from: day(1), through: day(7), clicks: 90, impressions: 1800, ctr: .05, position: 10},
    after: {from: day(8), through: day(14), clicks: 28, impressions: 350, ctr: .08, position: 5},
    excludedToday: true,
  });
  assert.match(explainChart(report), /position improved.*62 fewer clicks.*Fewer impressions outweighed/);
  const shifted = readChartReport(chart([...days, day(15) + ",3,100,3%,5"]), new Date("2026-12-16T08:00Z"));
  assert.equal(shifted.before.from, day(2));
  assert.equal(shifted.after.through, day(15));
  assert.equal(shifted.excludedToday, false);
});

test("daily chart reads French exports across DST and leaves zero-denominator rates empty", () => {
  const start = Date.UTC(2026, 2, 1);
  const source = ["\uFEFFDate;Clics;Impressions;Position moyenne"];
  for (let i = 0; i < 14; i++) {
    source.push(new Date(start + i * 86400000).toISOString().slice(0, 10) + (i < 7 ? ";0;0;" : ";1;10;3,5"));
  }
  const report = readChartReport(source.join("\n"), new Date("2026-03-15T07:10Z"));
  assert.equal(report.before.ctr, null);
  assert.equal(report.before.position, null);
  assert.equal(report.after.position, 3.5);
  assert.equal(report.after.ctr, .1);
  assert.match(explainChart(report), /zero impressions/);
});

test("daily chart rejects wrong dimensions, missing days, ambiguous dates and invalid readings", () => {
  const source = chart(days);
  for (const bad of [
    source.replace("Date", "Top pages"), source.replace("CTR", "Clicks"), chart(days.slice(1)),
    chart([...days.slice(0, 6), ...days.slice(7), day(15) + ",2,20,10%,2"]),
    chart([...days, days[0]]), source.replace(day(1), "2026-02-30"),
    source.replace(day(1), "2026-11-29"), source.replace(day(1), day(16)),
    source.replace("4,50,99%,5", "4,0,99%,5"), source.replace("4,50,99%,5", "-4,50,99%,5"),
    source.replace("4,50,99%,5", "4,50,99%,"), source.replace("4,50,99%,5", "4,50,99%,0x50"),
    source.replace("4,50,99%,5", "4,50,99%,5,6"),
  ]) assert.throws(() => readChartReport(bad, now));
});

test("weekly explanations distinguish lower visibility, falling CTR and both together", () => {
  const compare = (c, n) => explainChart({
    before: {clicks: 20, impressions: 100, ctr: .2, position: 10},
    after: {clicks: c, impressions: n, ctr: c/n, position: 8},
  });
  assert.match(compare(10, 50), /Impressions fell while click-through rate held steady/);
  assert.match(compare(4, 50), /Both impressions and click-through rate fell/);
  assert.match(compare(12, 100), /rate fell on the same number/);
  assert.match(compare(12, 200), /lower click-through rate outweighed/);
  assert.match(compare(20, 200), /same number of clicks/);
  assert.match(compare(21, 200), /1 more click\./);
});
