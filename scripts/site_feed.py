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
import sync_feed
import update_display
from visual_gallery import ASSETS, KINDS, PREVIEW_CREDITS


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def local(url):
    return (
        url.removeprefix("https://coolcode.ca")
        if url.startswith("https://coolcode.ca/")
        else url
    )


def public_record(row, publishers):
    """Only the reviewed publisher and HTTPS host together qualify."""
    url = urlsplit(row["source"])
    return url.scheme == "https" and row["publisher"] in publishers.get(url.netloc, [])


def destination(url):
    parsed = urlsplit(url)
    return not any(c.isspace() or c == "\\" for c in url) and (
        (url.startswith("/") and not url.startswith("//"))
        or (
            parsed.scheme == "https"
            and bool(parsed.hostname)
            and parsed.username is None
        )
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
    publishers = read(data / "feed-public-publishers.json")
    facts = read(stage / "facts/bank.json")
    # A question from the same project is a separate worked example.
    # Never present its source as proof of the whole project or a different image.
    examples = {}
    for fact in facts:
        path = urlsplit(local(fact["record"]))
        if path.netloc or not public_record(fact, publishers):
            continue
        project = "/" + path.path.strip("/").split("/")[0] + "/"
        if project in {"/facts/", "/topics/", "/connections/"}:
            continue
        examples.setdefault(project, []).append(fact)

    def example(url, key):
        path = urlsplit(local(url))
        choices = examples.get("/" + path.path.strip("/").split("/")[0] + "/")
        if path.netloc or not choices:
            return {}
        fact = choices[int(sha256(key.encode()).hexdigest()[:8], 16) % len(choices)]
        return {"example": ["fact-" + fact["id"], fact["question"]]}

    def preview(row):
        return dict(
            image=ASSETS + row["image"],
            alt=row["alt"],
            credits=Credit(PREVIEW_CREDITS.get(row["id"], "")).parts,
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
            **example(url, key),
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
            **example(r["href"], r["id"]),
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
    experiments = read(data / "feed-experiments.json")
    sync_feed.validate(experiments)
    for r in experiments:
        key = r["slug"]
        extra = {"play": "clocks"} if key == "clocks" else {}
        yield dict(
            id="science-" + key,
            kind="science",
            topic=r["label"],
            title=r["title"],
            owner="sciencearcade",
            text=r["intro"],
            references=r["references"],
            image="/sciencearcade/pictures/" + key + ".svg",
            url="/sciencearcade/" + key + "/",
            action="Try the experiment",
            links=[["Science Arcade", "/sciencearcade/"]],
            **extra,
        )
    for r in facts:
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
            publicSource=public_record(r, publishers),
            proof=dict(method=r["method"], rows=r["evidence"], archive=r["input"]),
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
            publicSource=True,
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
        # Keep the exact deep link. A release may show a different example
        # from the gallery or the project's latest public-source question.
        url = local(r["url"])
        slug = urlsplit(url).path.split("/")[1]
        extra = {}
        if slug in names:
            extra.update(owner=slug, label=names[slug])
        if series := r.get("series"):
            extra["series"] = series
            extra["label"] = " · ".join(filter(None, [extra.get("label"), series]))
        yield dict(
            id="news-" + r["key"],
            kind="news",
            topic="Site update" if r["kind"] == "Update" else r["kind"],
            date=r["date"].date().isoformat(),
            title=r["title"],
            text=r["summary"],
            url=url,
            action=(
                "Read Field Note" if r["kind"] == "Field Note" else "Explore the update"
            ),
            links=[["Site news", "/news/#" + r["key"]]],
            **extra,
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
            publicSource=public_record(r, publishers),
            links=[["Latest in the data", "/latest/"]],
        )


def write_feed(stage, root, tools, categories):
    rows = list(records(root, stage, tools, categories))
    ids = set()
    proofs = {}
    for r in rows:
        if r["id"] in ids or not r["title"] or not r["url"]:
            raise ValueError("Check feed item " + r["id"])
        ids.add(r["id"])
        if proof := r.get("proof"):
            if (
                not proof["method"]
                or not proof["rows"]
                or not destination(proof["archive"])
            ):
                raise ValueError("Incomplete fact evidence " + r["id"])
            if any("url" in v and not destination(v["url"]) for v in proof["rows"]):
                raise ValueError("Invalid evidence link " + r["id"])
            # Fetch only when opened. A stale page cannot silently display
            # numbers from a newer edition of the same question.
            body = json.dumps(proof, ensure_ascii=False, separators=(",", ":"))
            name = sha256(body.encode()).hexdigest() + ".json"
            proofs[name] = body
            r["proof"] = "/feed/evidence/" + name
        for url in [
            r["url"],
            r.get("source"),
            r.get("image"),
            r.get("commit"),
            *(v for _, v in r.get("links", [])),
            *(v for _, v in r.get("credits", [])),
            *(v for _, v in r.get("references", [])),
        ]:
            if url and not destination(url):
                raise ValueError(f"Invalid feed destination {url}")
    if any(r["example"][0] not in ids for r in rows if "example" in r):
        raise ValueError("Missing example question")
    folder = stage / "feed"
    folder.mkdir(exist_ok=True)
    (folder / "evidence").mkdir(exist_ok=True)
    for name, body in proofs.items():
        (folder / "evidence" / name).write_text(body, encoding="utf-8")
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
    # Keep the entry point and its imports on the same cache key. In
    # particular, an older selector would silently ignore the source filter.
    for module in (stage / "assets/feed").glob("*.mjs"):
        code = re.sub(r'"(\./[a-z-]+\.mjs)"', rf'"\1?v={version}"', module.read_text())
        module.write_text(code, encoding="utf-8")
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
