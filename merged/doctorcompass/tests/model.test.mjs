import test from "node:test";
import assert from "node:assert/strict";
import * as M from "../web/model.mjs";
test("new region, unknown code and duplicate comparison", () => {
  let rows = [{ code: "X" }, { code: "Y" }];
  assert.deepEqual(M.selected(rows, "Y", "Y"), [rows[1]]);
  assert.deepEqual(M.selected(rows, "X", "Z"), [rows[0]]);
});
