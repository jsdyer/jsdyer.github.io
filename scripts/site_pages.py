"""Give public catalogue pages stable counter IDs without sending visitor URLs."""
from hashlib import sha256
from html import unescape
import json
import re

SECTIONS = {
    "": "Homepages", "v1": "Homepages", "field-notes": "Field Notes",
    "facts": "Facts", "ask": "Questions", "topics": "Topics",
    "lessons": "About", "connections": "Connections", "about": "About", "directory": "Directory", "explore": "Explore CoolCode",
    "places": "Connections", "sources": "Datasets",
    "datasets": "Datasets", "results": "Results", "feed": "Feed", "updates": "Updates", "news": "Site News",
}
HOME = {"/": "Homepage", "/v1/": "Original homepage (V1)"}


def page_id(route):
    # A move must not split historical page counts or orphan earlier reports.
    stable = {"/news/": "/v2/news/"}.get(route, route)
    return sha256(stable.encode()).hexdigest()[:16]


def write_site_pages(stage, tools, feature_routes=()):
    # API examples, MCP downloads and the passive crawl study never emit pageviews.
    excluded = {"api", "admin", "report", "metrics", "tools", "crawl-study"} | {t["id"] for t in tools}
    pages = {}
    for file in sorted(stage.rglob("index.html")):
        folder = file.parent.relative_to(stage).as_posix()
        route = "/" if folder == "." else "/" + folder + "/"
        section = route.split("/")[1]
        if section in excluded or route.startswith(tuple(feature_routes)):
            continue
        html = file.read_text(encoding="utf-8")
        head = html.partition("</head>")[0]
        if re.search(r'<meta\b[^>]*(?:noindex|http-equiv=["\']refresh)|data-coolcode-redirect', head, re.I):
            continue
        if section not in SECTIONS or (section == "news" and route != "/news/"):
            raise ValueError("Classify this public page for site counts or explicitly exclude it: " + route)
        key = page_id(route)
        if key in pages:
            raise ValueError("Duplicate site counter ID for " + route)
        title = re.search(r"<title>(.*?)</title>", head, re.I | re.S)
        if not title or "</head>" not in html:
            raise ValueError("Missing page title or head for " + route)
        name = unescape(title[1]).strip().split(" · CoolCode")[0]
        group = SECTIONS[section]
        if route.startswith("/facts/questions/"):
            group = "Questions"
        elif route.startswith("/facts/quiz/"):
            group = "Quiz"
        pages[key] = dict(path=route, title=HOME.get(route, name), group=group)
        marker = f'<meta name="coolcode-page" content="{key}">'
        if not re.search(r'/assets/(?:tool-metrics|page-views)\.js', html):
            marker += '\n<script defer src="/assets/page-views.js?v=direct-5" referrerpolicy="no-referrer"></script>'
        file.write_text(html.replace("</head>", marker + "\n</head>", 1), encoding="utf-8")
    for name, data in [("site-pages", pages), ("site-page-ids", sorted(pages))]:
        (stage / "assets" / (name + ".json")).write_text(
            json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
