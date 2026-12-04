import test from "node:test";
import assert from "node:assert/strict";
import trace from "../packet-detour/trace-text.js";

test("terminal traces retain silent hops, alternate responders, and latency medians", () => {
  const hops = trace.parseTerminalTrace(`traceroute to example.test (192.0.2.2)
 1  gateway (192.0.2.1)  1.500 ms  1.200 ms *
 2  * * *
 3  2001:db8::10  9 ms  2001:db8::20  14 ms  12 ms`);
  assert.deepEqual(hops.map(h => h.rtt), [1.35, null, 12]);
  assert.equal(hops[0].timeouts, 1);
  assert.equal(hops[1].timeouts, 3);
  assert.equal(hops[2].location, "2001:db8::10 2001:db8::20");
});

test("Windows sub-millisecond replies give a bound unless the median is determined", () => {
  const hops = trace.parseTerminalTrace(`Tracing route to example.test
 1    <1 ms   <1 ms   3 ms  router [192.0.2.1]
 2    <1 ms    2 ms   2 ms  192.0.2.2
 3     *        *      *    Request timed out.
Trace complete.`);
  assert.deepEqual(hops.map(h => h.time), ["≤1", "2", "?"]);
  assert.deepEqual(hops[0].samples, ["<1 ms", "<1 ms", "3 ms"]);
  assert.deepEqual(hops.map(h => h.country), ["?", "?", "?"]);
  assert.equal(hops[0].rtt, null);
  assert.equal(trace.parseTerminalTrace("1  <0.001 ms   <0.002 ms  *")[0].time, "≤0.002");
});

test("invalid or ambiguous input cannot silently mix two routes", () => {
  for (const input of ["1  *\n1  *", "256  *", "1  unrecognized", "unrelated", "1  *\n  router.example  2 ms"]) {
    assert.throws(() => trace.parseTerminalTrace(input));
  }
});

test("a pasted command points the reader to the numbered output", () => {
  for (const input of ["tracert -d 193.0.14.129", "$ traceroute -n 193.0.14.129"]) {
    assert.throws(() => trace.parseTerminalTrace(input), /run it in your terminal/i);
  }
});

test("decimal commas in terminal timings keep their scale", () => {
  const [hop] = trace.parseTerminalTrace("1 193.0.14.129 0,571 ms 0,570 ms 0,572 ms");
  assert.equal(hop.rtt, 0.571);
  assert.equal(hop.location, "193.0.14.129");
});
