"""Check a standalone tool build whose pages share project-relative tab icons."""
import argparse
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlsplit
from xml.etree import ElementTree


class Icons(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links = []
        self.base = ""

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "base" and attrs.get("href"):
            self.base = attrs["href"]
        if tag == "link" and "icon" in (attrs.get("rel") or "").lower().split():
            self.links.append(attrs.get("href") or "")


def icons(root, page):
    head = Icons()
    head.feed(page.read_text(encoding="utf-8").partition("</head>")[0])
    if head.base:
        raise ValueError("base URL needs a browser check")
    if not head.links:
        raise ValueError("missing tab icon")
    paths = set()
    for link in head.links:
        url = urlsplit(link)
        name = unquote(url.path)
        if url.scheme or url.netloc or not name or name.startswith("/"):
            raise ValueError(f"expected a project-relative icon, got {link!r}")
        path = (page.parent / name).resolve()
        if not path.is_relative_to(root) or not path.is_file() or not path.stat().st_size:
            raise ValueError(f"missing, empty or outside this build: {link}")
        paths.add(path)
    return paths


def audit(directory):
    root = directory.resolve()
    expected = icons(root, root / "index.html")
    for path in expected:
        if path.suffix.lower() == ".svg":
            svg = ElementTree.parse(path).getroot()
            if svg.tag != "{http://www.w3.org/2000/svg}svg":
                raise ValueError(f"invalid SVG root in {path}")
    pages = sorted(root.rglob("*.html"))
    for page in pages:
        try:
            if icons(root, page) != expected:
                raise ValueError("tab icons differ from the landing page")
        except ValueError as exc:
            raise ValueError(f"{page.relative_to(root)}: {exc}") from exc
    return len(pages)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directories", nargs="+", type=Path)
    failed = False
    for directory in parser.parse_args().directories:
        try:
            print(f"{directory} · {audit(directory)} pages checked")
        except (OSError, ValueError, ElementTree.ParseError) as exc:
            print(f"{directory} · {exc}")
            failed = True
    raise SystemExit(int(failed))
