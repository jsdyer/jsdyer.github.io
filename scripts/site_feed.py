"""Build the site-wide browse page entirely from the hub's published collections."""

import json
import re
from html import escape
from html.parser import HTMLParser
from urllib.parse import urlsplit
from hashlib import sha256

import apod_panel
import curiosity
import news_preview
import update_display
from interactive_canada import OBSERVATION_CREDITS
from visual_gallery import ASSETS, KINDS


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def local(url):
    return (
        url.removeprefix("https://coolcode.ca")
        if url.startswith("https://coolcode.ca/")
        else url
    )


class Credit(HTMLParser):
    """Preserve text and linked attributions without passing HTML to the renderer."""

    def __init__(self, markup):
        super().__init__()
        self.url = ""
        self.parts = []
        self.feed(markup)

    def handle_starttag(self, tag, attrs):
        if tag != "a":
            raise ValueError("Review new visual credit markup")
        self.url = dict(attrs)["href"]

    def handle_endtag(self, tag):
        self.url = ""

    def handle_data(self, text):
        self.parts.append([text, self.url])


def records(root, stage, tools, categories):
    data = root / "data"
    names = {t["id"]: t["title"] for t in tools}
    category = {r["id"]: r["title"] for r in categories}
    changes = update_display.load_changes(root)
    gallery = read(data / "visual-gallery.json")
    pictures = {r["href"]: r for r in gallery["cards"]}

    def preview(row):
        return dict(
            image=ASSETS + row["image"],
            alt=row["alt"],
            credits=Credit(OBSERVATION_CREDITS.get(row["id"], "")).parts,
        )

    for t in tools:
        key = t["id"]
        install = t["access"] == "install"
        url = t["url"]
        links = [[case["title"], url + case["path"]] for case in t.get("use_cases", [])]
        extra = {}
        if url in pictures:
            extra = preview(pictures[url])
        if t.get("data_info", {}).get("detail"):
            extra["context"] = t["data_info"]["detail"]
        if key in changes:
            extra["changed"] = changes[key]["date"]
            extra["commit"] = changes[key]["url"]
        yield dict(
            id="tool-" + key,
            kind="tools",
            title=t["title"],
            topic=category[t["category"]],
            owner=key,
            text=t["description"],
            url=url,
            action="View installation project" if install else "Open " + t["title"],
            install=install,
            links=links,
            source=t["source"],
            publisher="Source code",
            tags=" ".join(t.get("tags", [])),
            **extra,
        )
    for r in gallery["cards"]:
        yield dict(
            id="visual-" + r["id"],
            kind="visuals",
            title=r["title"],
            topic=gallery["groups"][r["group"]],
            label=KINDS[r["kind"]] + " · " + r["project"],
            text=r["description"],
            url=r["href"],
            action=r["action"],
            **preview(r),
        )
    for key, ex in curiosity.EXHIBITS.items():
        extra = {}
        if key in ("lake", "broadband"):
            extra = dict(
                play=key, values=read(root / "facts/experiences" / (key + ".json"))
            )
        yield dict(
            id="cabinet-" + key,
            kind="cabinet",
            title=ex.title,
            topic=names[ex.tool],
            owner=ex.tool,
            text=ex.intro,
            url=curiosity.href(key),
            action=ex.action,
            image="/assets/cab-" + key + ".svg",
            links=[[names[ex.tool], "/" + ex.tool + "/"]],
            **extra,
        )
    for r in read(data / "feed-experiments.json"):
        key = r["slug"]
        if not re.fullmatch("[a-z0-9-]+", key):
            raise ValueError("Invalid experiment path")
        extra = {"play": "clocks"} if key == "clocks" else {}
        yield dict(
            id="science-" + key,
            kind="science",
            topic=r["label"],
            title=r["title"],
            owner="sciencearcade",
            image="/sciencearcade/pictures/" + key + ".svg",
            url="/sciencearcade/" + key + "/",
            action="Try the experiment",
            links=[["Science Arcade", "/sciencearcade/"]],
            **extra,
        )
    for r in read(stage / "facts/bank.json"):
        yield dict(
            id="fact-" + r["id"],
            kind="facts",
            topic=r["topic"],
            title=r["question"],
            text=r["fact"],
            answer=r["answer"],
            options=r["options"],
            url=local(r["record"]),
            action=r["toolName"],
            source=r["source"],
            publisher=r["publisher"],
            context=r["snapshot"],
            links=[["Evidence and method", r["permalink"]]],
        )
    for r in read(data / "latest.json").get("apod", []):
        if not apod_panel.nasa(r["page"]):
            continue
        photo = r.get("photo", "")
        if r["video"] or not r.get("credit") or not apod_panel.nasa(photo):
            photo = ""
        yield dict(
            id="apod-" + r["date"],
            kind="space",
            title=r["title"],
            topic="NASA Astronomy Picture of the Day",
            date=r["date"],
            image=photo,
            credit=r.get("credit", ""),
            url=r["page"],
            action="Watch at NASA" if r["video"] else "Read the dated NASA entry",
            links=[
                ["NASA Overhead", "/nasa/"],
                ["More astronomy pictures", "/#astronomy"],
            ],
        )
    for r in news_preview.entries(root):
        yield dict(
            id="news-" + r["key"],
            kind="news",
            topic="Site update" if r["kind"] == "Update" else r["kind"],
            date=r["date"].date().isoformat(),
            title=r["title"],
            text=r["summary"],
            url=local(r["url"]),
            action=(
                "Read Field Note" if r["kind"] == "Field Note" else "Explore the update"
            ),
            links=[["Site news", "/news/#" + r["key"]]],
        )
    for r in read(stage / "latest/items.json")["items"]:
        yield dict(
            id="latest-" + r["id"],
            kind="latest",
            topic=r["kind"],
            date=r["when"],
            title=r["title"],
            text=r["detail"],
            url=local(r["url"]),
            action=r["name"],
            source=r["source"],
            publisher=r["publisher"],
            owner=r["tool"],
            links=[["Latest in the data", "/latest/"]],
        )


def write_feed(stage, root, tools, categories):
    rows = list(records(root, stage, tools, categories))
    ids = set()
    for r in rows:
        if r["id"] in ids or not r["title"] or not r["url"]:
            raise ValueError("Check feed item " + r["id"])
        ids.add(r["id"])
        for url in [
            r["url"],
            r.get("source"),
            r.get("image"),
            r.get("commit"),
            *(v for _, v in r.get("links", [])),
            *(v for _, v in r.get("credits", [])),
        ]:
            if url and not (
                url.startswith("/")
                and not url.startswith("//")
                or urlsplit(url).scheme == "https"
                and urlsplit(url).hostname
            ):
                raise ValueError(f"Invalid feed destination {url}")
    folder = stage / "feed"
    folder.mkdir(exist_ok=True)
    payload = json.dumps(rows, ensure_ascii=False, separators=(",", ":"))
    (folder / "cards.json").write_text(payload, encoding="utf-8")
    page = (root / "templates/site-feed.html").read_text()
    # Ordinary links remain useful on slow networks or with scripts disabled.
    fallback = []
    for kind in (
        "visuals",
        "science",
        "cabinet",
        "space",
        "facts",
        "latest",
        "news",
        "tools",
    ):
        r = next((x for x in rows if x["kind"] == kind), None)
        if not r:
            continue
        href = r["links"][0][1] if kind == "facts" else r["url"]
        fallback.append(
            f'<li><a href="{escape(href)}">{escape(r["title"])}</a> · {escape(r["topic"])}</li>'
        )
    page = page.replace("{{FALLBACK}}", "".join(fallback)).replace(
        "{{TOOLS}}", str(len(tools))
    )
    version = sha256(
        b"".join(p.read_bytes() for p in sorted((stage / "assets/feed").glob("*")))
    ).hexdigest()[:12]
    page = page.replace("{{VERSION}}", version)
    (folder / "index.html").write_text(page, encoding="utf-8")
    # Accept the extra e in typed links. Keep one indexed page and one count.
    alias = stage / "feeed"
    alias.mkdir(exist_ok=True)
    (alias / "index.html").write_text(
        """<!doctype html>
<html lang="en-CA"><head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="robots" content="noindex">
<link rel="canonical" href="https://coolcode.ca/feed/">
<title>The Feed · CoolCode</title>
<script>location.replace("/feed/" + location.search + location.hash)</script>
<noscript><meta http-equiv="refresh" content="0;url=/feed/"></noscript>
</head><body data-no-coolcode-layout><a href="/feed/">Open The Feed</a></body></html>
""",
        encoding="utf-8",
    )
