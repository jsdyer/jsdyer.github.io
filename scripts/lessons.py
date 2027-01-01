"""Publish the reviewed project notebook as permanent, linkable HTML and RSS."""
from datetime import date, datetime, timezone
from email.utils import format_datetime
from html import escape
import json
import re
from urllib.parse import urlsplit
from xml.etree import ElementTree as ET

URL = "https://coolcode.ca/lessons/"
TOPICS = ("Data surprises", "Robot visits", "Getting data", "Reliability", "Design")
FIELDS = ("id", "topic", "tool", "when", "updated", "title", "story", "change", "check", "keywords")


def load(root):
    rows = json.loads((root / "data/lessons.json").read_text(encoding="utf-8"))
    seen = set()
    if not isinstance(rows, list) or not rows:
        raise ValueError("Missing lessons")
    for item in rows:
        if not all(isinstance(item.get(f), str) and item[f].strip() for f in FIELDS):
            raise ValueError(f"Incomplete lesson {item.get('id')}")
        slug = item["id"]
        if (not re.fullmatch("[a-z][a-z0-9-]*", slug) or slug in seen
                or item["topic"] not in TOPICS):
            raise ValueError(f"Check lesson ID and topic for {slug}")
        seen.add(slug)
        date.fromisoformat(item["updated"])
        for name in ("figures", "links"):
            pairs = item.get(name)
            if (not isinstance(pairs, list) or not pairs or
                    any(not isinstance(pair, list) or len(pair) != 2 or
                        any(not isinstance(s, str) or not s.strip() for s in pair) for pair in pairs)):
                raise ValueError(f"Check {name} for {slug}")
        if len(item["figures"]) not in (2, 3):
            raise ValueError(f"Expected two or three figures for {slug}")
        for _, link in item["links"]:
            if not (link.startswith("/") and not link.startswith("//") or
                    link.startswith("https://") and urlsplit(link).hostname) or re.search(r'[\s\\]', link):
                raise ValueError(f"Invalid evidence link in {slug}")
    return rows


def article(row, num):
    fig = "".join(f'<div><dt>{escape(label)}</dt><dd>{escape(value)}</dd></div>'
                  for value, label in row["figures"])
    links = "".join(f'<li><a href="{escape(url)}">{escape(label)} <span aria-hidden="true">↗︎</span></a></li>'
                    for label, url in row["links"])
    r = {key: escape(row[key]) for key in FIELDS}
    return f'''<article id="{r["id"]}" data-topic="{r["topic"]}" data-keys="{r["keywords"]}" tabindex="-1">
      <header><div class="tag">{num:02} / {r["topic"]}</div>
        <div class="details">{r["tool"]} · {r["when"]}</div></header>
      <h2><a href="#{r["id"]}">{r["title"]}</a></h2>
      <dl class="figures">{fig}</dl>
      <p>{r["story"]}</p>
      <h3>What we learned</h3>
      <p>{r["change"]}</p>
      <aside><h3>Next time</h3><p>{r["check"]}</p></aside>
      <h3>See the evidence</h3><ul class="links">{links}</ul>
    </article>'''


def feed(folder, rows):
    rss = ET.Element("rss", version="2.0")
    channel = ET.SubElement(rss, "channel")
    ET.SubElement(channel, "title").text = "Things we learned · CoolCode.ca"
    ET.SubElement(channel, "link").text = URL
    ET.SubElement(channel, "description").text = "Notes on building and maintaining CoolCode, by Jeffrey Dyer."
    for row in sorted(rows, key=lambda r: r["updated"], reverse=True):
        node = ET.SubElement(channel, "item")
        ET.SubElement(node, "title").text = row["title"]
        ET.SubElement(node, "category").text = row["topic"]
        ET.SubElement(node, "link").text = ET.SubElement(node, "guid").text = URL + "#" + row["id"]
        stamp = datetime.fromisoformat(row["updated"]).replace(tzinfo=timezone.utc)
        ET.SubElement(node, "pubDate").text = format_datetime(stamp, usegmt=True)
        ET.SubElement(node, "description").text = escape(row["story"] + " " + row["check"])
    ET.ElementTree(rss).write(folder / "feed.xml", encoding="utf-8", xml_declaration=True)


def build(stage, root):
    rows = load(root)
    folder = stage / "lessons"
    folder.mkdir(exist_ok=True)
    template = (root / "templates/lessons.html").read_text(encoding="utf-8")
    latest = date.fromisoformat(max(row["updated"] for row in rows))
    counts = {"All": len(rows)}
    for topic in TOPICS:
        count = sum(r["topic"] == topic for r in rows)
        if count:
            counts[topic] = count
    fields = {
        "DATE": latest.isoformat(),
        "HUMAN_DATE": f'{latest:%B} {latest.day}, {latest.year}',
        "COUNT": str(len(rows)),
        "FILTERS": "".join(f'<button type="button" data-filter="{topic}" aria-pressed="{str(topic=="All").lower()}">{topic} <span>{count}</span></button>' for topic, count in counts.items()),
        "INDEX": "".join(f'<li><a href="#{row["id"]}"><span>{n:02}</span>{escape(row["title"])}</a></li>'
                         for n, row in enumerate(rows, 1)),
        "LESSONS": "\n".join(article(row, n) for n, row in enumerate(rows, 1)),
    }
    html = re.sub(r"{{([A-Z_]+)}}", lambda m: fields[m[1]], template)
    (folder / "index.html").write_text(html, encoding="utf-8")
    feed(folder, rows)
