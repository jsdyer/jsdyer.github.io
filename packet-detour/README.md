# Packet Detour

[Open the route notebook](https://coolcode.ca/packet-detour/) to compare five archived Canadian measurements, paste Linux/macOS traceroute or Windows tracert output, or enter your own annotated hops. The recorded routes target K-root on October 1, 2025 UTC.

<!-- coolcode:guide -->
Open the five-city K-root comparison and select Saskatoon to inspect its sub-millisecond destination replies. Paste terminal traceroute output to read the median timings and missing hops privately, including Windows tracert replies below one millisecond.
<!-- /coolcode:guide -->

The snapshots come from RIPE Atlas built-in traceroute measurement 5001. Each result links to its exact probe and measurement time. The ledger shows the responding addresses and the median RTT among timed replies at each hop. Empty hops have no reported RTT. An IP address alone does not establish a physical location. Country labels are intentionally blank until you provide them. Adjacent-country changes require two neighbouring known labels.

Paste or edit one row per hop as `location | country | RTT`, using a two-letter country code and milliseconds, or `?` for either unknown. Tab-separated input also works. Edits remain in this tab. Each recorded trace remains available offline.

[Measurement 5001](https://atlas.ripe.net/measurements/5001/) · [Vancouver anchor](https://atlas.ripe.net/probes/6493/) · [Montréal anchor](https://atlas.ripe.net/probes/6498/).

## Terminal traces and the five-city comparison

The [Canadian K-root comparison](https://coolcode.ca/packet-detour/canadian-k-root-routes/) links each city to a recorded probe in the notebook. Vancouver, Saskatoon, Winnipeg, Toronto and Montréal are represented by individual anchors in one half-hour window. City selection is shareable. Pasted traces and notes stay in memory and are excluded from the URL.

Paste one numbered terminal trace with timings in milliseconds. Timed replies contribute to the median. For a reply such as `<1 ms`, the reader computes the possible lower and upper medians and shows an upper bound if the median is uncertain. An unanswered final hop has no RTT. User-supplied location labels are the only country evidence.

To add a comparable archived capture, retrieve an existing result from RIPE Atlas measurement 5001, verify the probe city against the [anchor directory](https://atlas.ripe.net/anchors/), and add the probe, UTC timestamp, destination, exact result URL and numbered hops to `measurements.js`. Keep all ordinary timed replies, leaving empty lists where none were reported. Rebuild the comparison rows with `python3 scripts/packet_detour_rows.py` from the repository root and review the article’s dates and interpretation. Verify with `python3 scripts/packet_detour_rows.py --check`, the normal hub build, and the browser checks.
