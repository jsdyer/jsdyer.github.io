# Check the opening download of a browser tool

Run the catalogue’s [first-load audit](../../scripts/audit_first_load.py) with a byte budget.
For example, this reviews the default desktop and phone screens of two tools on GitHub Pages.

```sh
python3 -m pip install -r tests/browser-requirements.txt
python3 -m playwright install chromium --only-shell
audit_dir=$(mktemp -d)
python3 scripts/audit_first_load.py --download-budget 3200000 \
  --tool contractpatterns --tool spectrumatlas --out "$audit_dir"
```

Use a fresh output directory for each release. Repeat `--tool` for other catalogue IDs or omit it
to check all browser entries. The option is in decimal bytes. Choose the review threshold to suit
the comparison. It raises a flag in the report and leaves publication alone.

## Reading the result

Check `desktop.json` and `phone.json`. Each row’s `downloads` records total response body bytes,
the largest single response, request count and totals by resource type. A missing measurement means
the run failed. Check errors, blocked request types and incomplete captures before comparing results.

* Each visit starts with an empty browser cache. The audit replays the same captured responses at
  both widths and counts them for each visit. It requests HTTP gzip and measures the body before
  decoding. An application file such as a ZIP or a gzip data file is counted at its delivered size.
* Only opening requests allowed by the [static capture rules](first-load-2026-11-26.md) are measured.
  These include shared site scripts and approved third-party assets. Counters, unapproved requests,
  transfers after interaction, redirect bodies and protocol overhead are excluded. Network activity
  is allowed to settle for up to 45 seconds after the initial observation delay.
* This measures the cost of a fresh opening view. To review a specific region, search, export,
  archived date or large original URL, use the tool’s own browser tests and download checks as well.
  An export’s uncompressed size and the number of bytes actually sent can differ substantially.
  Estimating total monthly bandwidth also requires request volumes for each asset.
