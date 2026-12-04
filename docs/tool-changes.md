# Last updated dates

The [update directory](https://coolcode.ca/updates/) links each tool date to a source commit. This answers “When did Jeffrey last change the tool?” A separate data date describes what the publisher supplied or when CoolCode checked it. Neither date certifies the latest deployment.

## How a tool gets its date

`scripts/refresh_tool_changes.py` reads each catalogue source on the public main branch. For tools maintained together in the homepage repository, it follows the individual tool directory. It walks first parents from the tip and compares a merge with its first parent. The first qualifying code change supplies its UTC committer date. The saved evidence in `data/tool-changes.json` includes one matching path and a link to the full commit.

The filter includes interface files, application logic, source collectors and page generators. It skips routine GitHub bot commits, data and archive directories, tests, documentation, schedule guards and workflow files. This is a file-based estimate. A wording change in HTML can count. A change confined to a configuration JSON file or a shared homepage component can be missed. Review the linked diff when the distinction matters.

A failed check keeps the preceding evidence for that tool and reports the gap. A tool without verified evidence has no code date. The script never credits a shallow history boundary with every file present on that day.

## Refresh and verify

The existing Catalogue refresh runs four times a day. Each scheduled run checks one of four groups plus undated tools. A manual run of that workflow checks all groups. Each check stops at the previous verified commit or a newer qualifying change. After 32 intervening commits the optional internal `through` field records how far the history has already been checked. This keeps frequently updated archives inexpensive to revisit without moving their displayed code date. Git reads public commit and tree metadata without checking out or executing code from other repositories. Visitors make no GitHub requests to obtain these dates.

Run from the catalogue repository with Python 3 and Git installed.

```sh
python3 scripts/refresh_tool_changes.py
python3 -m unittest discover -s tests -p test_tool_changes.py
python3 scripts/build.py
git diff -- data/tool-changes.json
```

Use `--shard 0` through `--shard 3` to check a smaller group. For a reproducible review, `--offline DIR` reads already fetched main histories at `DIR/<repository name>`. Refresh those copies first. The standard build uses the saved JSON and runs offline.

If a check fails, inspect the named repository, main branch and catalogue source path. History searches start at 64 commits and can extend to 512, or 512 and 4,096 for the shared catalogue. Extend the search or review the file filter if a tool has unusual source paths. An incomplete check exits nonzero after saving verified results. The workflow publishes those results and reports the incomplete check separately.
