"""Build private-preview fact cards from the same reviewed records as the quiz.

Add or revise a fact through facts/README.md. Every subject is included at build
time. To change the opening example, edit START. To add a scene, add a named
drawing to the scenes object in templates/personal-postcards.js. Run
python3 scripts/build.py and tests/browser_smoke.py before publishing the hub.
"""
from html import escape
import json
import shutil
import xml.etree.ElementTree as ET

from fact_pages import read_collections

START = "lakes-williams-step"


def write(stage, root):
    folder = stage / "v2/fact-postcards"
    folder.mkdir(parents=True, exist_ok=True)
    fields = ("id", "topic", "title", "fact", "publisher", "snapshot", "source", "record", "permalink")
    rows = [{key: row[key] for key in fields}
            for group in read_collections(root).values() for row in group]
    first = next((row for row in rows if row["id"] == START), rows[0])
    # Reuse the same public-domain flag geometry as the V2 webring.
    leaf = ET.parse(root / "v2/assets/maple-leaf.svg").find("{http://www.w3.org/2000/svg}path")
    data = json.dumps(dict(rows=rows, start=first["id"], leaf=leaf.attrib["d"]),
                      ensure_ascii=False, separators=(",", ":")).replace("<", r"\u003c")
    html = (root / "templates/personal-postcards.html").read_text(encoding="utf-8")
    html = html.replace("{{EXAMPLE}}", escape(first["fact"])).replace("{{PROOF}}", escape(first["permalink"]))
    (folder / "index.html").write_text(html.replace("{{DATA}}", data), encoding="utf-8")
    for suffix in ("css", "js"):
        shutil.copyfile(root / f"templates/personal-postcards.{suffix}", folder / f"make.{suffix}")
