# Review gallery and topic coverage

Run this offline check from the catalogue repository when reviewing new releases.

```sh
python3 scripts/audit_editorial_coverage.py
python3 scripts/audit_editorial_coverage.py --json
python3 scripts/audit_editorial_coverage.py --all
```

The default compares public browser tool IDs in [the catalogue](../data/tools.json) with the [December 17 visitor review](audits/litmus-2026-12-17.json). A renamed ID appears as an addition. An update under the same ID does not. Use `--baseline FILE` with a later visitor review or a saved copy of `data/tools.json` to change the comparison. Use `--all` to include older tools.

- A [gallery preview](visual-gallery.md) counts when its link opens the tool or a registered example. Presets and anchors are fine. A guide mentioning the tool or sharing its name does not count.
- A [curated topic](../data/topics.json) counts when a task names the tool by ID. Repeated tasks in one topic count once.
- The two lists of missing placements overlap. **Neither placement** lists the tools in both. Use `--json` to see each tool’s actual gallery links and topic slugs.

Missing placements are suggestions for editorial review. The command exits successfully even when tools are missing from both lists. It never edits the collections. Choose a useful example by hand and check its destination on a phone and desktop before publishing.
