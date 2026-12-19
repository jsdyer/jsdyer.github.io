"""Build the public news archive, RSS feeds and both homepage selections offline."""
from datetime import datetime
from email.utils import format_datetime, parsedate_to_datetime
from html import escape
import json
import re
from urllib.parse import quote_plus, urlsplit
from xml.etree import ElementTree as ET

ORIGIN = "https://coolcode.ca"
NEWS = ORIGIN + "/news/"
NOTES = ORIGIN + "/field-notes/"


def entries(root):
    rows = []
    for item in json.loads((root / "data/preview-news.json").read_text()):
        key = item["id"]
        if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", key):
            raise ValueError(f"Invalid release ID {key}")
        series = item.get("series")
        if series is not None and (not isinstance(series, str) or not series
                                   or series.strip() != series or series == "Other news"):
            raise ValueError(f"Invalid news series for {key}")
        rows.append(dict(kind="Update", key=key, guid="coolcode.ca:release:" + key,
                         date=datetime.fromisoformat(item["published"]), title=item["title"],
                         summary=item["summary"], url=ORIGIN + item["path"], series=series))
    for item in ET.parse(root / "field-notes/feed.xml").findall("channel/item"):
        url = item.findtext("link", "")
        if not url.startswith(NOTES):
            raise ValueError(f"Invalid Field Note URL {url}")
        rows.append(dict(kind="Field Note", key="note-" + url[len(NOTES):].strip("/").replace("/", "-"),
                         guid=item.findtext("guid", ""), date=parsedate_to_datetime(item.findtext("pubDate")),
                         title=item.findtext("title", ""), summary=item.findtext("description", ""), url=url))
    seen_ids, seen_anchors = set(), set()
    for row in rows:
        url = urlsplit(row["url"])
        if (url.scheme != "https" or url.netloc != "coolcode.ca" or not url.path.startswith("/")
                or url.path.startswith("//") or ".." in url.path.split("/") or "\\" in row["url"]
                or any(c.isspace() for c in row["url"])):
            raise ValueError(f"Expected an absolute CoolCode destination for {row['key']}")
        if (row["date"].utcoffset() is None or not row["title"].strip() or not row["summary"].strip()
                or not row["guid"].strip() or row["guid"] in seen_ids or row["key"] in seen_anchors):
            raise ValueError(f"Check news date, text and unique identifiers for {row['key']}")
        seen_ids.add(row["guid"])
        seen_anchors.add(row["key"])
    return sorted(rows, key=lambda row: row["date"], reverse=True)


def write_feed(folder, filename, title, description, rows):
    rss = ET.Element("rss", {"version": "2.0", "xmlns:atom": "http://www.w3.org/2005/Atom"})
    channel = ET.SubElement(rss, "channel")
    for key, value in (("title", title), ("link", NEWS), ("description", description), ("language", "en-CA")):
        ET.SubElement(channel, key).text = value
    ET.SubElement(channel, "atom:link", {"href": NEWS + filename, "rel": "self", "type": "application/rss+xml"})
    if rows:
        ET.SubElement(channel, "pubDate").text = format_datetime(rows[0]["date"])
    for row in rows:
        node = ET.SubElement(channel, "item")
        ET.SubElement(node, "title").text = row["title"]
        ET.SubElement(node, "link").text = row["url"]
        permalink = row["guid"] == row["url"]
        ET.SubElement(node, "guid", isPermaLink=str(permalink).lower()).text = row["guid"]
        ET.SubElement(node, "pubDate").text = format_datetime(row["date"])
        ET.SubElement(node, "category").text = row["kind"]
        if row.get("series"):
            ET.SubElement(node, "category").text = row["series"]
        # Readers may interpret descriptions as HTML after parsing the XML.
        ET.SubElement(node, "description").text = escape(row["summary"], quote=False)
    ET.indent(rss)
    ET.ElementTree(rss).write(folder / filename, encoding="utf-8", xml_declaration=True)


def stamp(row):
    date = row["date"].date()
    return f'<time datetime="{date.isoformat()}">{date.day} {date:%b %Y}</time>'


def link(row, relative=False):
    href = row["url"].removeprefix(ORIGIN) if relative else row["url"]
    return f'<a href="{escape(href)}">{escape(row["title"])}</a>'


def latest_notes(root):
    notes = [row for row in entries(root) if row["kind"] == "Field Note"]
    return "\n".join(f'<article><p class="category">{stamp(row)}</p>'
                     f'<h3>{link(row, relative=True)}</h3><p>{escape(row["summary"])}</p></article>'
                     for row in notes[:2])


def newest_timestamp(feed):
    date = ET.parse(feed).findtext("channel/pubDate")
    return parsedate_to_datetime(date).isoformat() if date else None


def archive_schema(rows):
    schema = {"@context": "https://schema.org", "@type": "CollectionPage",
              "name": "What’s new on CoolCode", "url": NEWS, "inLanguage": "en-CA",
              "isPartOf": {"@id": ORIGIN + "/#website"},
              "mainEntity": {"@type": "ItemList", "numberOfItems": len(rows),
                             "itemListElement": [
                                 {"@type": "ListItem", "position": i, "url": row["url"], "name": row["title"]}
                                 for i, row in enumerate(rows, 1)]}}
    if rows:
        schema["dateModified"] = rows[0]["date"].isoformat()
    return json.dumps(schema, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")


def write_news_preview(stage, root):
    rows = entries(root)
    folder = stage / "v2/news"
    folder.mkdir(parents=True, exist_ok=True)
    write_feed(folder, "feed.xml", "CoolCode updates and Field Notes",
               "New tools, site changes and practical guides to public records.", rows)
    write_feed(folder, "releases.xml", "CoolCode site updates",
               "New tools, features and collections on CoolCode.",
               [row for row in rows if row["kind"] == "Update"])
    from mark_registry import sources
    marks = sources(root)
    cards = []
    for row in rows:
        kind = row["kind"]
        slug = urlsplit(row["url"]).path.split("/")[1]
        group = {"field-notes": "field-note", "facts": "fact", "topics": "topic"}.get(slug, "site")
        mark = f'data-tool-id="{slug}"' if slug in marks else f'data-finder-kind="{group}"'
        more = ""
        if series := row.get("series"):
            more = (f'<p><a href="/feed/?kind=news&amp;series={quote_plus(series)}">'
                    f'{escape(series)} →</a></p>')
        cards.append(f'<article id="{escape(row["key"])}" data-kind="{kind}">'
                     f'<div class="news-meta"><i class="dir-mark" {mark} aria-hidden="true"></i>'
                     f'<div>{stamp(row)}<span>{kind}</span></div></div>'
                     f'<div><h3>{link(row, relative=True)}</h3><p>{escape(row["summary"])}</p>{more}</div></article>')
    page = (root / "templates/news-preview.html").read_text().replace("{{NEWS_ITEMS}}", "\n".join(cards))
    page = page.replace("{{NEWS_SCHEMA}}", archive_schema(rows))
    (folder / "index.html").write_text(page)
    headlines = "".join(f'<li>{stamp(row)} {link(row, relative=True)}</li>' for row in rows[:3])
    return f'<ul class="news-headlines">{headlines}</ul>'
