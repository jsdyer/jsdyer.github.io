"use strict";

function median(values) {
  if (!values.length) return null;
  const ordered = [...values].sort((a, b) => a - b);
  const middle = Math.floor(ordered.length / 2);
  if (ordered.length % 2) return ordered[middle];
  return ordered[middle - 1] + (ordered[middle] - ordered[middle - 1]) / 2;
}

function parseTerminalTrace(input) {
  if (input.length > 64000) throw new Error("Paste up to 64,000 characters from one trace.");
  const hops = [];
  for (const [index, line] of input.split(/\r?\n/).entries()) {
    const match = line.match(/^\s*(\d{1,3})\s+(.+)$/);
    if (!match) {
      if (/\d(?:\.\d+)?\s*ms\b|^\s*\*\s*$/i.test(line)) {
        throw new Error("Line " + (index + 1) + " has replies without a hop number. Join wrapped replies onto the preceding hop line.");
      }
      continue;
    }
    const number = Number(match[1]);
    if (number < 1 || number > 255 || number <= (hops.at(-1)?.number ?? 0)) {
      throw new Error("Line " + (index + 1) + " needs a hop number from 1 to 255, higher than the previous hop. Paste one trace at a time.");
    }
    // Some terminal locales use a decimal comma. Normalize only timing fields.
    const body = match[2].replace(/(\d),(\d+)(?=\s*ms\b)/gi, "$1.$2");
    const timings = Array.from(body.matchAll(/(<\s*)?(\d+(?:\.\d+)?)\s*ms\b/gi));
    if (!timings.length && !body.includes("*")) {
      throw new Error("Line " + (index + 1) + " needs a time in ms or a timeout (*).");
    }
    const samples = timings.map(m => ({ value: Number(m[2]), below: Boolean(m[1]) }));
    if (samples.some(s => !Number.isFinite(s.value))) throw new Error("Line " + (index + 1) + " contains an invalid time.");
    // Bound the possible median when tracert prints a resolution limit such as <1 ms.
    const minimum = median(samples.map(s => s.below ? 0 : s.value));
    const maximum = median(samples.map(s => s.value));
    const rtt = minimum === maximum ? maximum : null;
    const limit = rtt === null && maximum !== null;
    let time = "?";
    if (rtt !== null) time = String(Number(rtt.toFixed(3)));
    if (limit) time = "≤" + (Math.ceil(maximum * 1000) / 1000);
    const labels = body.replace(/(?:<\s*)?\d+(?:\.\d+)?\s*ms\b/gi, " ")
      .replace(/\*|Request timed out\.?/gi, " ").trim().replace(/\s+/g, " ");
    hops.push({
      number, location: labels || (samples.length ? "Address unavailable" : "No timed reply"),
      country: "?", rtt, time, samples: timings.map(m => (m[1] ? "<" : "") + m[2] + " ms"),
      timeouts: (body.match(/\*/g) || []).length
    });
  }
  if (!hops.length && /\b(?:tracert|traceroute)\s+[-\w.]+/i.test(input)) {
    throw new Error("That looks like the command. Run it in your terminal, wait for it to finish, then paste the numbered lines it prints.");
  }
  if (!hops.length) throw new Error("No numbered hops found. Paste Linux or macOS traceroute output or Windows tracert output.");
  return hops;
}

if (typeof module !== "undefined" && module.exports) module.exports = { median, parseTerminalTrace };
