"""Check built public HTML for one CoolCode search provider per standalone page."""
import argparse
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit

PROVIDERS = {f"/assets/tool-{kind}.js" for kind in ("metrics", "layout", "finder")}


class Navigation(HTMLParser):
    def __init__(self):
        super().__init__()
        self.providers = []
        self.exempt = False
        self.document = False
        self.inert = 0

    def handle_starttag(self, tag, attrs):
        if tag in {"template", "noscript"}:
            self.inert += 1
        if self.inert:
            return
        values = dict(attrs)
        if tag in {"html", "head", "body", "title"}:
            self.document = True
        if tag == "body" and "data-no-coolcode-layout" in values:
            self.exempt = True
        if tag == "meta" and (values.get("http-equiv") or "").lower() == "refresh":
            self.exempt = True
        if tag == "script":
            src = urlsplit(values.get("src") or "")
            if src.netloc in ("", "coolcode.ca") and src.path in PROVIDERS:
                self.providers.append(src.path)

    def handle_endtag(self, tag):
        if tag in {"template", "noscript"} and self.inert:
            self.inert -= 1


def audit(pages):
    missing, checked = [], 0
    for path in pages:
        page = Navigation()
        page.feed(path.read_text(encoding="utf-8"))
        page.close()
        if page.exempt or not page.document:
            continue
        checked += 1
        if len(page.providers) != 1:
            missing.append(f"{path} ({len(page.providers)} providers)")
    if missing:
        raise ValueError(f"Check navigation on {len(missing)} pages, starting with " + ", ".join(missing[:10]))
    return checked


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directories", nargs="+", type=Path)
    parser.add_argument("--exclude", action="append", default=[], help="Exact isolated HTML path relative to each build")
    args = parser.parse_args()
    for root in args.directories:
        pages = (p for p in root.rglob("*.html") if p.relative_to(root).as_posix() not in args.exclude)
        try:
            count = audit(pages)
            if not count:
                raise ValueError(f"No public documents checked in {root}")
        except (OSError, ValueError) as exc:
            parser.exit(1, str(exc) + "\n")
        print(f"{root} · {count} public pages have one search provider")
