# Checking downloads and historical comparisons

Open [Admin → Update log](https://coolcode.ca/admin/#activity), select **Catalogue refresh journal** and choose **Data changes to review**. Select a tool to see its earlier and later readings. The [catalogue refresh workflow](https://github.com/jsdyer/jsdyer.github.io/actions/workflows/catalogue-freshness.yml) runs four times a day. Its step summary and GitHub annotations highlight new review items. The journal retains 120 runs and rechecks the saved differences when it receives a new run. A flag describes a past observation, even if a later refresh recovered.

A configured count that disappears, becomes negative or changes type makes that check unavailable. The catalogue keeps the prior date and count together. It also checks the published import totals for Spectrum Explorer, Spectrum Atlas, Surplus Crown and Government Dataset Explorer. Where both maps report the same ISED edition, the terrestrial file hash, record count, transmitter count, receive-only rows, exclusions and repair totals must agree. Different editions can coexist during a release. The four checks use files the journal already reads.

An earlier date at the same precision, a positive count falling to zero, or a loss of at least 20% from at least ten records prompts review. Routine swings in buses on the road and current outages are excluded from the percentage rule. An empty bus feed still prompts review. Zero active outages can be normal. These thresholds are for triage. Small losses and same-size substitutions can escape a count check. The journal observes released metadata and cannot stop or undo a separate tool's publication. Check **Tool outcomes** for failed collectors or sources retained at different dates.

## Investigating a flag

1. Open the run and find the source, edition and times of the two observations. Compare the same publication period and geography. Check rolling windows, data retention and scope changes before attributing an error.
2. Repeat the import into a temporary folder using the original bytes where available. Check transfer length, ZIP or gzip integrity, expected headers, column widths, pagination, missing regions and the publisher's own totals or independently listed IDs. A second read of the same output cannot prove the publisher supplied everything.
3. Account for every input row. Separate accepted records, explicit exclusions and failures. Count repairs once inside the accepted total. Keep source rows distinct from grouped entities. For example, a transmitter record is a frequency assignment, and several assignments can share one site.
4. For history, compare stable IDs in their proper scope. Test uniqueness, missing keys and reassigned IDs. A download row number can move to another asset. Track additions, absences and revisions separately. Compare only shared source fields. Explain changes to the schema or derived statistics separately. Preserve original snapshots and checksums when rebuilding a comparison.
5. Simulate a missing complete last row, duplicated page, equal-count substitution, reordered records, changed field and older edition. Valid reordered input should preserve the result. A failed refresh must leave the last good publication and date intact. Keep the tests in the importing tool and run them on future changes.
6. After release, open the actual page and a downloadable result. Verify an example by stable ID and compare the published checks against the staged totals. Follow up on missing source areas even when the workflow succeeded.

## Maintaining the checks

The catalogue uses the existing count and date definitions in data/tools.json. Keep a count's unit, source and meaning stable. Record changes of scope in the tool README and review historical comparisons across that boundary. New checks of public import summaries go in scripts/data_integrity.py with fixtures in tests/test_integrity.py. Keep source-specific release conditions in the individual importers. Avoid uploading raw records or contact details to the central journal.

Run `python3 -m unittest discover -s tests` and `node --test tests/admin-activity.test.mjs`. To exercise the live checks without writing the catalogue, run the following from the repository root.

```sh
work=$(mktemp -d)
cp data/tools.json "$work/tools.json"
GITHUB_STEP_SUMMARY="$work/summary.md" python3 scripts/refresh_dates.py --catalogue "$work/tools.json" --strict
cat "$work/summary.md"
```
