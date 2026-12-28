# Packet Detour

[Open the route notebook](https://coolcode.ca/packet-detour/) to compare five Canadian city anchors, explore archived Canadian Starlink routes, paste Linux/macOS traceroute or Windows tracert output, or enter your own annotated hops. The five-city measurements target K-root on October 1, 2025 UTC. The Starlink page compares two four-hour windows in November 2026.

Paste a trace to see the hop count, missing replies and final timing. Pasting a readable result opens the summary automatically. If you type or edit, choose **Read traceroute**. **Try example** leaves the text box alone. **Run my own trace** opens the original instructions. A shared probe opens its own result first on a phone. The two route studies put city timings and dated results first, with the full comparisons and their source links available below.

<!-- coolcode:guide -->
Keep the Vancouver reading and choose Saskatoon to compare two traces. Both measured the same K-root address, but their median round trips were about 71 ms and 0.6 ms. Try the distance check to see whether a Japan label fits a real Canadian reply time. Choose “Run my own trace” for the Windows, macOS or Linux command. Paste the numbered output to compare your time, or open the separate Canadian Starlink study to explore which networks replied.
<!-- /coolcode:guide -->

The snapshots come from RIPE Atlas built-in traceroute measurement 5001. Each result links to its exact probe and measurement time. The ledger shows the responding addresses and the median RTT among timed replies at each hop. Empty hops have no reported RTT. An IP address alone does not establish a physical location. Country labels are intentionally blank until you provide them. Adjacent-country changes require two neighbouring known labels.

Paste or edit one row per hop as `location | country | RTT`, using a two-letter country code and milliseconds, or `?` for either unknown. Tab-separated input also works. Edits remain in this tab. Each recorded trace remains available offline.

[Measurement 5001](https://atlas.ripe.net/measurements/5001/) · [Vancouver anchor](https://atlas.ripe.net/probes/6493/) · [Montréal anchor](https://atlas.ripe.net/probes/6498/).

## Comparing traces and testing a location

[Keep one reading](https://coolcode.ca/packet-detour/#compare) and select another route, read new terminal output or submit annotated notes. The first reading stays in tab memory until cleared, replaced or reloaded. The comparison matches numbered positions, leaves missing labels unresolved and compares exact final medians only for matching last labels. A label difference can reflect an additional hop or a name change. Unequal starting networks and different anycast sites limit direct comparisons. The largest rise between neighbouring exact medians is a prompt to investigate, never a per-link delay estimate.

The [distance check](https://coolcode.ca/packet-detour/#distance) starts with the median reply at hop 8 of [the Mississauga example](https://coolcode.ca/atlas-canada/routes/#mississauga). It assumes symmetric straight fibre at about 200 km/ms. Change the one-way distance or time to try another hypothesis. The last-hop button copies only an exact time. Adjust the default inputs in index.html, calculations in trace-text.js and tests in tests/packet-detour.test.mjs together. Run the Node tests and browser suite before publishing through the hub.

## Terminal traces and the five-city comparison

The [Canadian K-root comparison](https://coolcode.ca/packet-detour/canadian-k-root-routes/) links each city to a recorded probe in the notebook. Vancouver, Saskatoon, Winnipeg, Toronto and Montréal are represented by individual anchors in one half-hour window. City selection is shareable. Pasted traces and notes stay in memory and are excluded from the URL.

In Windows PowerShell or Command Prompt run `tracert -d 193.0.14.129`. In macOS or Linux Terminal run `traceroute -n 193.0.14.129`. The command sends test packets from that computer. Copy the numbered output including stars into [the reader](https://coolcode.ca/packet-detour/#terminal). The Windows walkthrough is illustrative and excluded from the personal comparison. A pasted final row with the numeric K-root address alone and an exact median adds the personal comparison chart. Other targets, bounds and timeouts retain the ordinary hop table. Cross-city differences can reflect the date, protocol, network and anycast site. Keep the walkthrough and command target aligned with the recorded destination when adding captures.

Paste one numbered terminal trace with timings in milliseconds. Timed replies contribute to the median. For a reply such as `<1 ms`, the reader computes the possible lower and upper medians and shows an upper bound if the median is uncertain. An unanswered final hop has no RTT. User-supplied location labels are the only country evidence.

To add a comparable archived capture, retrieve an existing result from RIPE Atlas measurement 5001, verify the probe city against the [anchor directory](https://atlas.ripe.net/anchors/), and add the probe, UTC timestamp, destination, exact result URL and numbered hops to `measurements.js`. Keep all ordinary timed replies, leaving empty lists where none were reported. Rebuild the comparison rows with `python3 scripts/packet_detour_rows.py` from the repository root and review the article’s dates and interpretation. Verify with `python3 scripts/packet_detour_rows.py --check`, the normal hub build, and the browser checks.

## Canadian Starlink route sample

The [Canadian Starlink comparison](https://coolcode.ca/packet-detour/canadian-starlink-routes/) compares November 23 and November 30, 2026, 08:00–12:00 UTC. Each archived window contains 96 traces. AS25152 appeared first outside AS14593 in 82 traces in the first window and 87 in the second. Filter the group table by date, network and the evidence immediately before that reply. The controls update the URL so a filtered view can be shared. The article and both result tables also work without JavaScript.

For each day, read the [daily RIPE Atlas probe archive](https://ftp.ripe.net/ripe/atlas/probes/archive/) and select public, connected IPv4 AS14593 probes listed in Canada. Retrieve existing IPv4 [measurement 5001 results](https://atlas.ripe.net/measurements/5001/) for that set and time window. Count unique `(probe, timestamp)` observations to K-root’s `193.0.14.129`. Resolve public, non-source IPv4 reply addresses with [RIPEstat Routing Status](https://stat.ripe.net/docs/data-api/api-endpoints/routing-status.html) at the 08:00 UTC historical snapshot and the API’s default ten-peer threshold. A hop qualifies when its ordinary response addresses all map to the same origin. Timeouts can coexist with a qualifying reply. Private, ambiguous, source and unmapped replies leave the hop unresolved. Replies marked late are excluded. Probe identifiers, coordinates and hop addresses are never written to the aggregate file.

With Python 3.10 or newer, run from the repository root:

```sh
python3 packet-detour/canadian-starlink-routes/import_snapshot.py
python3 packet-detour/canadian-starlink-routes/render_sample.py
python3 packet-detour/canadian-starlink-routes/render_sample.py --check
python3 -m unittest discover -s tests -p test_packet_detour_starlink.py -v
```

The importer uses read-only HTTPS requests to the Atlas and RIPEstat archives. It collects both dates before replacing `sample.json`. To try another set of UTC dates without replacing the published sample, pass `--days 2026-11-23 2026-11-30 2026-11-16 --output /tmp/starlink-routes.json`. To publish an expanded edition, supply all desired dates, omit `--output`, render the page, review the window counts and interpretation, and update the sample dates and example here. Publish through the existing hub Pages build. The archive study has no scheduled refresh, and the page requires no live data API.
