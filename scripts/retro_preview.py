"""Build the unlisted homepage extras and a compact map of the existing catalogue."""
from html import escape
from itertools import zip_longest
import json
from community_directory import entry_anchor
from fact_pages import read_collections
from news_preview import write_news_preview


def make_map(stage, root, categories, tools, collections):
    groups = []
    for category in categories:
        rows = sorted((t for t in tools if t["topic"] == category["id"]), key=lambda t:t["name"].casefold())
        groups.append((category["id"], category["title"], [(t["url"], t["name"] + ("" if t["browser"] else " (install)")) for t in rows]))
    groups.append(("facts-library", "Facts by subject", [("/facts/" + slug + "/", rows[0]["topic"]) for slug, rows in collections.items()]))
    jumps, sections = [], []
    for key, title, links in groups:
        jumps.append(f'<a href="#map-{key}">{escape(title)}</a>')
        listing = ''.join(f'<li><a href="{escape(url)}">{escape(label)}</a></li>' for url,label in links)
        sections.append(f'<section id="map-{key}"><h2>{escape(title)}</h2><ul>{listing}</ul><a href="#top">Back to top ↑</a></section>')
    page = (root / "templates/preview-map.html").read_text().replace("{{JUMPS}}", " ".join(jumps)).replace("{{SECTIONS}}", "\n".join(sections))
    folder = stage / "v2/site-map"
    folder.mkdir(exist_ok=True)
    (folder / "index.html").write_text(page)


def extras(stage, root, categories, tools, exhibits):
    news = write_news_preview(stage, root)
    collections = read_collections(root)
    make_map(stage, root, categories, tools, collections)
    directory = json.loads((root / "data/community-directory.json").read_text())
    # Interleave subjects so that neighbouring weeks explore different interests.
    groups = [[e for e in directory["entries"] if e["category"] == c["id"]] for c in directory["categories"]]
    sites = [[entry_anchor(e),e["name"],e["url"],e["description"]]
             for batch in zip_longest(*groups) for e in batch if e is not None]
    return {
        "NEWS":news, "SITE_COUNT":str(len(sites)),
        "SITES":json.dumps(sites,ensure_ascii=False,separators=(",",":")).replace("<","\\u003c"),
        "FACT_COUNT":str(sum(map(len,collections.values()))),
        "VISUAL_COUNT":str(len(exhibits)),
    }


def add_preview_controls(preview, root, save_versioned):
    assets = {name:save_versioned(name,(root / "v2/assets" / name).read_bytes())
              for name in ("modes.js","modes.css","print.js","print.css")}
    for page in preview.rglob("index.html"):
        html = page.read_text()
        if 'class="mast"' not in html:
            continue
        prefix = '../' * len(page.parent.relative_to(preview).parts) or './'
        paths = {key:prefix+'assets/'+name for key,name in assets.items()}
        tags = f'''<link rel="stylesheet" href="{paths['modes.css']}">
  <script src="{paths['modes.js']}"></script>
  <link rel="stylesheet" href="{paths['print.css']}" media="print">
  <script defer src="{paths['print.js']}"></script>'''
        page.write_text(html.replace('</head>',tags+'\n</head>',1))
