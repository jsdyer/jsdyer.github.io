"""Build the unlisted homepage extras and a compact map of the existing catalogue."""
from hashlib import sha256
from html import escape
from itertools import zip_longest
import json
import experiences
import xml.etree.ElementTree as ET
from community_directory import entry_anchor
from fact_pages import read_collections
from news_preview import write_news_preview


def make_map(stage, root, categories, tools, collections):
    # Keep one catalogue identity per parent. A visitor can also start with
    # a specific project inside it, a standalone guide or an installation.
    topics = json.loads((root / "data/topics.json").read_text())
    parents = {t["id"]: t["name"] for t in tools}
    selections = experiences.read(root)
    activities = [(e["href"], e["name"], " · ".join(filter(None, (
        experiences.KINDS[e["kind"]], parents.get(e["parent"]), e["intro"]))))
        for e in selections]
    standalone = {e["href"] for e in selections if not e["parent"]}
    guides = [(f"/topics/{slug}/", topic["title"], "") for slug, topic in topics.items()
              if f"/topics/{slug}/" not in standalone]
    installs = [(t["install"], t.get("install_name", t["name"]), t["name"] if t.get("install_name") else "")
                for t in tools if t.get("install")]

    def by_name(links):
        return sorted(links, key=lambda row: row[1].casefold())

    names = {item["id"]: item["name"] for item in selections}
    trails = [("/explore/#trail-" + slug, label, " → ".join(names[k] for k in keys))
              for slug, (label, keys) in experiences.TRAILS.items() if set(keys) <= names.keys()]
    groups = [("activities", "Explore CoolCode", by_name(activities)),
              ("trails", "Follow a trail", trails),
              ("guides", "Explorers and guides", by_name(guides)),
              ("install", "Install yourself", by_name(installs))]
    for category in categories:
        rows = sorted((t for t in tools if t["topic"] == category["id"]), key=lambda t:t["name"].casefold())
        groups.append((category["id"], category["title"], [(t["url"], t["name"] + ("" if t["browser"] else " (install)"), "") for t in rows]))
    groups.append(("facts-library", "Facts by subject", [("/facts/" + slug + "/", rows[0]["topic"], "") for slug, rows in collections.items()]))
    jumps, sections = [], []
    for key, title, links in groups:
        jumps.append(f'<a href="#map-{key}">{escape(title)}</a>')
        leading = ('<p><a href="/explore/">Browse experiences by activity →</a></p>'
                   if key == "activities" else "")
        listing = ""
        for url, label, detail in links:
            note = f'<small>{escape(detail)}</small>' if detail else ""
            listing += f'<li><a href="{escape(url)}">{escape(label)}</a>{note}</li>'
        sections.append(f'<section id="map-{key}"><h2>{escape(title)}</h2>{leading}<ul>{listing}</ul><a href="#top">Back to top ↑</a></section>')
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
        if page.parent == preview / "webring":
            # The copied badge works offline and never fetches an image from
            # CoolCode on a member’s site. Use the same artwork as the buttons.
            leaf = ET.parse(root / "v2/assets/maple-leaf.svg").find("{http://www.w3.org/2000/svg}path")
            path = f'<path fill="{leaf.attrib["fill"]}" d="{leaf.attrib["d"]}"/>'
            html = html.replace('<image href="../assets/maple-leaf.svg" width="960" height="960"/>', path)
        # Keep public embed URLs stable while refreshing the picker and dial
        # together with their markup after a release.
        for asset in (*page.parent.glob("*.css"), *page.parent.glob("*.js")):
            ref = f'"./{asset.name}"'
            if ref in html:
                digest = sha256(asset.read_bytes()).hexdigest()[:12]
                html = html.replace(ref, f'"./{asset.name}?v={digest}"')
        prefix = '../' * len(page.parent.relative_to(preview).parts) or './'
        paths = {key:prefix+'assets/'+name for key,name in assets.items()}
        tags = f'''<link rel="stylesheet" href="{paths['modes.css']}">
  <script src="{paths['modes.js']}"></script>
  <link rel="stylesheet" href="{paths['print.css']}" media="print">
  <script defer src="{paths['print.js']}"></script>'''
        page.write_text(html.replace('</head>',tags+'\n</head>',1))
