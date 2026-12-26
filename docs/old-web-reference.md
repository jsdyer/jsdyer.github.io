# Old web reference tables

The explorer uses three small, dated snapshots under `assets/old-web/data/`. Each file carries a source link, the review date and a list of rows. These tables have no per-record event year. Leave the year filter open when exploring them.

## Read the counts

- [Modland](https://modland.com/) lists paths with file sizes. Group each entry by its first directory and discard the rest of the path. A folder can include supporting files and multiple versions. The December 25, 2026 index contains 517,925 file entries in 339 folders. The sum of the listed sizes is 99,419,111,926 bytes. Median size uses the midpoint of the two central values for even counts.
- The floppy comparison checks each file separately against 1,457,664 bytes. A standard [1.44 MB FAT12 layout](https://users.cs.jmu.edu/abzugcx/Public/Operating-Systems/Flexible-Disk-Organization.pdf#page=4) provides 2,847 data sectors of 512 bytes each. In this capture 505,918 files fit individually. In Protracker, 60 of 80,878 exceed the limit.
- [OoCities](https://www.oocities.org/) supplies neighbourhood names, selected subject labels and an index of subfolders. The snapshot lists 40 neighbourhoods and 702 neighbourhood/subfolder pairs. Repeated paths collapse within a single parent, including the two spellings of Paris/LeftBank and the repeated Pipeline/Ramp. The same folder label can occur in many neighbourhoods.
- The top category list links to [TimesSquare](https://www.oocities.org/timessquare/) for games. The lower table has a separate TelevisionCity/Timessquare link and omits a TimesSquare root. We keep that lower link and supplement the games root with 36 reviewed, title-case directory names from its own index. Exclude numeric addresses, unknown folders and individual homepages. Treat these labels as a selection. They cannot measure the number of sites preserved.
- [Unicode 17 EmojiSources](https://www.unicode.org/Public/17.0.0/ucd/EmojiSources.txt) supplies 722 historical characters or sequences. Of these, 179 map to all three carriers, 266 to two carriers and 277 to just one. A blank means the table has no round-trip Shift-JIS equivalent for that carrier. Display each sequence exactly, retaining older keycap forms. Names come from [UnicodeData](https://www.unicode.org/Public/17.0.0/ucd/UnicodeData.txt). Keep the [Unicode licence](../assets/old-web/Unicode-LICENSE.txt) with this table.

## Refresh a snapshot

From the repository root use a temporary directory outside the project. The six downloads are public indexes, data files and a licence. The converter works offline with the Python standard library. It never fetches music, individual pages or artwork.

```sh
set -eu
work=$(mktemp -d)
curl -fsSL https://modland.com/allmods.zip -o "$work/modfiles.zip"
curl -fsSL https://www.oocities.org/ -o "$work/neigh"
curl -fsSL https://www.oocities.org/timessquare/ -o "$work/geo"
curl -fsSL https://www.unicode.org/Public/17.0.0/ucd/EmojiSources.txt -o "$work/emoji"
curl -fsSL https://www.unicode.org/Public/17.0.0/ucd/UnicodeData.txt -o "$work/ucd"
curl -fsSL https://www.unicode.org/license.txt -o "$work/cp"
python3 scripts/old_web/prepare_reference.py "$work" "$work/preview" --as-of "$(date -u +%F)"
python3 -m unittest discover -s tests -p test_old_web_reference.py
```

Review changes against the checked-in snapshots before publication. Confirm any new format names and check the format folder links. Check each added neighbourhood and group against the directory structure. Keep the reviewed names in `THEMES` and `GAMES` in the converter, using an empty theme when no category text is available. Review both Unicode inputs and the permission notice together before changing versions.

After review, rerun the converter with the same inputs, `assets/old-web` in place of `"$work/preview"` and the actual snapshot date. Update examples and counts affected by the new data. Run the catalogue checks, tests and build described in [the project instructions](../AGENTS.md), then commit only the reviewed tables, notice and supporting changes. The public catalogue deploys through its Pages workflow.

## December 25, 2026 source fingerprints

Live indexes change. For exact reproduction use the original inputs with `--as-of 2026-12-25`. SHA-256 digests identify this capture.

| Input | SHA-256 |
| --- | --- |
| `modfiles.zip` | `c84c0ef43272ef01e992975a506c69e57387dd13d08532f4137c35a2c8c10bee` |
| `neigh` | `879053c17c58e605fede1d98e3020d28992b69717d9e86afda1846e98b81621e` |
| `geo` | `a383b66b3e9c9720a5f01917aa388ad5a85bb77c13291aa725a036670b290665` |
| `emoji` | `db1b517734304781702789d586801275e82bd91ff45be7d34e2dc250cc10e34d` |
| `ucd` | `2e1efc1dcb59c575eedf5ccae60f95229f706ee6d031835247d843c11d96470c` |
| `cp` | `e7a93b009565cfce55919a381437ac4db883e9da2126fa28b91d12732bc53d96` |
