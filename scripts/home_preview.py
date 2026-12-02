"""Build the portable preview directory from CoolCode's existing public catalogue."""
from hashlib import sha256
import json
import re
from html import escape
from urllib.parse import urljoin, urlsplit
from import_preview_register_dates import tobique_year_split

ORIGIN = "https://coolcode.ca/"
FIRST = ["halifaxtimelens", "renewalbench", "atip", "fedifootprint"]
EXHIBITS = (
    ("spectrum", "Radio waves", "How long is", "a radio wave?",
     "Drag the amber dot until four waves fit across six metres. Then see which radio services Canada lists at that frequency."),
    ("salmon", "Salmon runs", "How many sockeye", "came home?",
     "Pick a B.C. river. Each scale on the fish is a year. Select one to see the estimate of adult sockeye that spawned naturally."),
    ("winterroads", "Winter roads", "When did the winter road", "connect four towns?",
     "Trace three stretches of road from Wrigley to Fort Good Hope in the Northwest Territories. Slide through a winter to see when their recorded seasons overlapped."),
    ("lock", "Lift locks", "How high can", "a boat climb?",
     "Raise a boat, rewind a Toronto street map or race an exoplanet. Play with real maps, measurements and records."),
    ("maps", "Toronto maps", "What stood", "here before?",
     "Slide between Toronto’s 1884 and 1890 fire insurance maps. Pick a site and look for what moved, appeared or disappeared."),
    ("weather", "Station weather", "Same day.", "Different skies?",
     "Pick two Canadian weather stations and slide through a month of rain, snowfall, snow depth or wind gusts."),
    ("orbit", "Orbit clock", "How long is a year", "somewhere else?",
     "Start the clock. Watch Earth circle the Sun while a planet in another system circles its own star."),
    ("prices", "Grocery prices", "How far does", "a dollar go?",
     "Check one grocery shelf on opposite coasts. Pick an item and compare monthly average prices in British Columbia and Nova Scotia."),
    ("bus", "Rush hour", "Which way does", "rush hour go?",
     "Compare the morning and afternoon loads on four Metro Vancouver bus routes in TransLink’s fall 2025 weekday data."),
    ("licences", "Gambling licences", "When do gambling", "licences expire?",
     "Pick a gambling regulator and a year to see the licence expiry or permission end dates published in its register."),
)
EXTRA_PANELS = ("spectrum", "salmon", "winterroads", "lock", "maps", "weather", "licences")


def absolute(path, base=ORIGIN):
    url = urljoin(base, path)
    target = urlsplit(url)
    if target.scheme != "https" or not target.hostname or target.username or target.password:
        raise ValueError(f"Invalid catalogue destination {path}")
    return url


def extract(item):
    page = absolute(item["url"])
    result = {
        "id": item["id"], "name": item["title"], "topic": item["category"], "url": page,
        "description": item["description"], "task": item.get("task_label", ""),
        "tags": " ".join(item["tags"]), "browser": item["access"] == "browser",
    }
    if item["access"] == "install" or item.get("install_url"):
        result["install"] = absolute(item.get("install_url") or item["url"])
        result["requires"] = item.get("requirements", "")
    if item.get("use_cases"):
        result["examples"] = [[case["title"], absolute(case["path"], page)] for case in item["use_cases"]]
    return result


def initial_card(item, topics):
    topic = topics[item["topic"]]
    return f'''<li class="dir-card"><span class="dir-topic">{escape(topic)}</span>
<h3><a href="{escape(item["url"],quote=True)}">{escape(item["name"])}</a></h3>
<p>{escape(item["description"])}</p></li>'''


def write_home_preview(stage, root, categories, catalogue):
    tools = [extract(item) for item in catalogue]
    topics = {item["id"]: item["title"] for item in categories}
    ordered = sorted(tools, key=lambda t: (FIRST.index(t["id"]) if t["id"] in FIRST else len(FIRST),
                                           t["name"].casefold(), t["id"]))
    data = json.dumps({"topics": topics, "tools": ordered}, ensure_ascii=False, separators=(",", ":"))
    data = data.replace("&", "\\u0026").replace("<", "\\u003c").replace(">", "\\u003e")
    options = "".join(f'<option value="{escape(k,quote=True)}">{escape(v)}</option>' for k,v in topics.items())
    page = (root / "templates/home-v2.html").read_text(encoding="utf-8")
    panels = [(root / "templates" / f"v2-{slug}.html").read_text(encoding="utf-8") for slug in EXTRA_PANELS]
    tokens = {"TOPICS": options, "DATA": data, "COUNT": str(len(ordered)),
              "INITIAL": "".join(initial_card(t, topics) for t in ordered[:4]),
              "EXHIBIT_KEYS": json.dumps([row[0] for row in EXHIBITS]),
              "EXHIBIT_COUNT": str(len(EXHIBITS)),
              "EXHIBIT_PANELS": "\n".join(panels),
              "EXHIBIT_STYLES": "\n  ".join(f'<link rel="stylesheet" href="./assets/{slug}.css">'
                                            for slug in ("orbit", *EXTRA_PANELS)),
              "EXHIBIT_SCRIPTS": "\n  ".join(f'<script defer src="./assets/{slug}.js"></script>'
                                             for slug in EXTRA_PANELS)}
    for key, filename in (("REGISTER_DATA", "v2-register-dates.json"), ("SPECTRUM_DATA", "v2-spectrum.json"),
                          ("WINTERROADS_DATA", "v2-winterroads.json")):
        raw = (root / "data" / filename).read_text(encoding="utf-8")
        tokens[key] = raw.replace("<", "\\u003c").replace(">", "\\u003e")
    tokens["TOBIQUE_YEAR_SPLIT"] = tobique_year_split(json.loads(tokens["REGISTER_DATA"])["tobique"])
    for key, value in tokens.items():
        page = page.replace("{{" + key + "}}", value)
    preview = stage / "v2"
    asset_dir = preview / "assets"
    asset_dir.mkdir(parents=True, exist_ok=True)

    def version_asset(match):
        name = match.group("name")
        contents = (root / "v2" / "assets" / name).read_bytes()
        stem, suffix = name.rsplit(".", 1)
        filename = f"{stem}.{sha256(contents).hexdigest()[:12]}.{suffix}"
        (asset_dir / filename).write_bytes(contents)
        return match.group("attribute") + "./assets/" + filename

    page = re.sub(r'(?P<attribute>(?:src|href)=")\./assets/(?P<name>[\w-]+\.(?:js|css))(?=")',
                  version_asset, page)
    for route in (None, *EXHIBITS):
        selected, title, hero_lead, hero_accent, hero_intro = route or EXHIBITS[0]
        prefix = "../" if route else "./"
        folder = preview / (selected if route else "")
        folder.mkdir(exist_ok=True)
        tabs, choices = [], []
        for slug, label, lead, accent, intro in EXHIBITS:
            active = slug == selected
            attrs = " ".join(f'data-{key}="{escape(value, quote=True)}"'
                             for key, value in (("lead", lead), ("accent", accent), ("intro", intro)))
            tabs.append(f'<a href="{prefix}{slug}/" role="tab" id="dd-tab-{slug}" data-desk-tab="{slug}" '
                        f'aria-controls="dd-{slug}" aria-selected="{str(active).lower()}" {attrs}>{escape(label)}</a>')
            choices.append(f'<option value="{slug}"{" selected" if active else ""}>{escape(label)}</option>')
        view_tokens = {
            "LEAD": escape(hero_lead), "ACCENT": escape(hero_accent), "INTRO": escape(hero_intro),
            "META_DESCRIPTION": escape(hero_intro, quote=True) if route else
                "Tune a radio wave, explore sockeye runs or follow a winter road. Play with real Canadian maps, measurements and records on CoolCode.",
            "TITLE": f"{escape(title)} · CoolCode.ca" if route else "CoolCode.ca · Interactive homepage preview",
            "ROOT_PREFIX": prefix, "EXHIBIT_TABS": "\n".join(tabs), "EXHIBIT_OPTIONS": "".join(choices),
        }
        html = page.replace('="./assets/', f'="{prefix}assets/')
        for key, value in view_tokens.items():
            html = html.replace("{{" + key + "}}", value)

        def show_route(match):
            return match[1] + ("" if match[2] == selected else " hidden") + ">"

        html = re.sub(r'(<section id="dd-([a-z]+)" role="tabpanel" aria-labelledby="dd-tab-\2")(?: hidden)?>',
                      show_route, html)
        (folder / "index.html").write_text(html, encoding="utf-8")
