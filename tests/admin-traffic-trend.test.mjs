import test from "node:test";
import assert from "node:assert/strict";
import {trendSummary} from "../admin/traffic-trend.mjs";

const rows = (...counts) => counts.map((views, i) => ({views, label:"slot " + i}));

test("traffic peak selects the latest tie and quiet time ends at the report boundary", () => {
  assert.deepEqual(trendSummary(rows(null, 4, 2, 4, 0, 0), 15), {peak:3, quietMinutes:30});
  assert.deepEqual(trendSummary(rows(0, 0, 1), 5), {peak:2, quietMinutes:0});
});

test("coverage gaps and partial intervals do not count as quiet minutes", () => {
  const slots = rows(null, 0, 0);
  slots[1].label += " (partial)";
  assert.deepEqual(trendSummary(slots, 60), {peak:-1, quietMinutes:60});
  assert.deepEqual(trendSummary(rows(0, null), 60), {peak:-1, quietMinutes:0});
});

test("daily counts have no complete-minute silence estimate or fabricated peak", () => {
  assert.deepEqual(trendSummary(rows(null, 0, 0), 0), {peak:-1, quietMinutes:0});
  assert.deepEqual(trendSummary(rows(12, 0), 0), {peak:0, quietMinutes:0});
});
