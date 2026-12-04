"""Keep optional community features in source while omitting disabled pages from the build."""
import json
import re
import shutil

BLOCK = re.compile(r"<!-- optional:(forum|webring) -->(.*?)<!-- endoptional -->", re.S)


def settings(root):
    flags = json.loads((root / "data/preview-features.json").read_text())
    if set(flags) != {"forum", "webring"} or not all(type(v) is bool for v in flags.values()):
        raise ValueError("Set forum and webring to true or false in preview-features.json")
    return flags


def apply(preview, flags):
    # Only operate on the temporary publication tree.
    for key, folder in (("forum", "community"), ("webring", "webring")):
        path = preview / folder
        if not flags[key] and path.exists():
            shutil.rmtree(path)
    if not flags["forum"]:
        for name in ("community.css", "community.js"):
            (preview / "assets" / name).unlink(missing_ok=True)

    def choose(match):
        enabled, _, disabled = match[2].partition("<!-- otherwise -->")
        return enabled if flags[match[1]] else disabled

    for path in preview.rglob("*.html"):
        html = path.read_text()
        if "<!-- optional:" in html:
            result = BLOCK.sub(choose, html)
            if "<!-- optional:" in result or "<!-- endoptional -->" in result:
                raise ValueError(f"Unbalanced optional markup in {path}")
            path.write_text(result)
