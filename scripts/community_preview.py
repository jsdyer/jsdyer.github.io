"""Compile a self-contained discussion preview from the public catalogue and evidence."""
from datetime import date
from html import escape
import json
import re

from fact_pages import read_collections


def write_community(preview, root, tools, exhibits, save_versioned):
    names = {t["id"]: t["name"] for t in tools}
    items = {"view:" + slug: [title, "../" + slug + "/"] for slug, title, *_ in exhibits}
    items.update({"tool:" + t["id"]: [t["name"], t["url"]] for t in tools})
    facts = {row["id"]: row for rows in read_collections(root).values() for row in rows}
    for key, row in facts.items():
        tool = names[row["record"].split("/")[3]]
        items["fact:" + key] = [tool + " · " + row["title"], row["permalink"], row["fact"]]

    # Derive both bar lengths and dates from the same evidence as the fact page.
    spans = []
    for entry in facts["winterroads-dettah-rebound"]["evidence"]:
        start, end, days = re.fullmatch(r"([0-9-]+) to ([0-9-]+) \((\d+) days\)", entry["value"]).groups()
        a, b = date.fromisoformat(start), date.fromisoformat(end)
        if (b - a).days != int(days):
            raise ValueError("Review the Dettah discussion chart against the evidence")
        spans.append((f"{a:%b %d, %Y} – {b:%b %d, %Y}", int(days)))
    peak = max(days for _, days in spans)
    bars = "".join(f'<div class="season"><span>{escape(label)}</span><b>{days} days</b>'
                   f'<meter aria-label="{escape(label)}, days" min="0" max="{peak}" value="{days}"></meter></div>'
                   for label, days in spans)
    html = (root / "templates/community-preview.html").read_text()
    for name in ("home.css", "community.css", "community.js", "polls.css", "polls.js"):
        asset = save_versioned(name, (root / "v2/assets" / name).read_bytes())
        html = html.replace("../assets/" + name, "../assets/" + asset)
    data = json.dumps(items, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    folder = preview / "community"
    folder.mkdir(exist_ok=True)
    (folder / "index.html").write_text(html.replace("{{BARS}}", bars).replace("{{ITEMS}}", data))
