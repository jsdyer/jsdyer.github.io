# Tape Index

<!-- coolcode:guide -->
Keep a trusted manifest outside your collection. Use verify to check a copy or compare two saved manifests while both disks are offline. A unique size and digest match suggests a move. Repeated matches are grouped for review.
<!-- /coolcode:guide -->

Give a box of digitized prints, field recordings or WARC captures a checksum catalog you can keep on another disk. Tape Index records each regular file's relative path, exact size in bytes and SHA-256 digest in a readable JSON manifest. You can verify a copy under a different directory name.

## Try it on Linux

Slackware and Ubuntu can run this with their system Python 3.8 or later. From `tools/tape-index` in the CoolCode checkout, try a disposable collection.

```sh
work=$(mktemp -d)
mkdir -p "$work/field-notes"
printf 'Rain at the ferry terminal.\n' > "$work/field-notes/roll-01.txt"
python3 tape_index.py create "$work/field-notes" "$work/field-notes.json"
python3 tape_index.py verify "$work/field-notes" "$work/field-notes.json"
```

The last line should report `Verified 1 file(s).` To see how damage or editing shows up, change the sample and verify it again.

```sh
printf 'More rain.\n' >> "$work/field-notes/roll-01.txt"
python3 tape_index.py verify "$work/field-notes" "$work/field-notes.json"
```

```text
CHANGED "roll-01.txt"
1 difference(s).
```

## Did a file move or disappear?

Use two saved manifests even if neither disk is connected. To try a possible move and then an ambiguous match, continue with the disposable collection above. Capture a fresh baseline first.

```sh
python3 tape_index.py create "$work/field-notes" "$work/before.json"
mv "$work/field-notes/roll-01.txt" "$work/field-notes/ferry.txt"
python3 tape_index.py create "$work/field-notes" "$work/after.json"
python3 tape_index.py compare "$work/before.json" "$work/after.json"

cp "$work/field-notes/ferry.txt" "$work/field-notes/second.txt"
python3 tape_index.py create "$work/field-notes" "$work/copies.json"
python3 tape_index.py compare "$work/before.json" "$work/copies.json"
```

Both comparisons return status 1 because paths changed. The first reports a `POSSIBLE MOVE` from roll-01.txt to ferry.txt. The second groups both destinations under `AMBIGUOUS` and leaves the pairing undecided.

- A possible move needs a missing path and a new path with the same byte count and SHA-256 digest, unique across each entire snapshot. Copying a file and deleting its original can produce the same result.
- A second copy on either side makes a match ambiguous. Other paths with matching content are shown for context, including any retained copy.
- Paths present on both sides stay in the unchanged count or appear as `CHANGED`. The remaining unpaired paths appear as `MISSING` or `ADDED`.

Add `--json` for structured output. Each change appears in one category. Within ambiguous groups, `other_before` and `other_after` give context from paths present on both sides. Comparison reads only the two manifest files. It cannot detect later damage to files on disk. Protect both manifests and comparison reports since they contain filenames.

## Use it on an archive

Create the manifest from a stable collection, then verify future copies against that same manifest. Replace the example mount paths with your own.

```sh
mkdir -p "$HOME/manifests"
python3 tape_index.py create /mnt/original/polaroids "$HOME/manifests/polaroids.json"
python3 tape_index.py verify /mnt/backup/polaroids "$HOME/manifests/polaroids.json"
```

During verification, a moved file appears as `MISSING` under its old name and `ADDED` under its new one. Files with different bytes appear as `CHANGED`, including changes that preserve length and timestamp. Timestamps, permissions, empty directories, symlinks and special files are outside the catalog. A WARC or compressed tarball is hashed as a single file.

The manifest's parent directory must exist outside the collection and support hard links (for example, ext4). Creation publishes the completed manifest atomically and requires an unused filename. Keep a trusted copy of it. For a collection that changes while you work, catalog a filesystem snapshot or pause writers first.

Exit codes are `0` for successful creation or a complete match, `1` for differences and `2` for a usage, read or write error.

Run `python3 -m unittest -v` from `tools/tape-index` to test the CLI on temporary files.

[Report a problem with this tool](https://coolcode.ca/report/?tool=tape-index).
