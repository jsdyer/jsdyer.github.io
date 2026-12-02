"""Build the portable preview directory from CoolCode's existing public catalogue."""
import json
from html import escape
from urllib.parse import urljoin, urlsplit

ORIGIN = "https://coolcode.ca/"
FIRST = ["halifaxtimelens", "renewalbench", "atip", "fedifootprint"]
EXHIBITS = (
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
    ("licences", "Licence dates", "When does the", "licence run out?",
     "Pick a regulator and a year to see which expiry or permission term-end dates appear in its saved register."),
)
EXTRA_PANELS = ("lock", "maps", "weather", "licences")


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
    tabs, choices = [], []
    for index, (slug, label, lead, accent, intro) in enumerate(EXHIBITS):
        attrs = " ".join(f'data-{key}="{escape(value, quote=True)}"'
                         for key, value in (("lead", lead), ("accent", accent), ("intro", intro)))
        selected = "true" if index == 0 else "false"
        tabs.append(f'<button type="button" role="tab" id="dd-tab-{slug}" data-desk-tab="{slug}" '
                    f'aria-controls="dd-{slug}" aria-selected="{selected}" tabindex="{0 if index == 0 else -1}" '
                    f'{attrs}>{escape(label)}</button>')
        choices.append(f'<option value="{slug}">{escape(label)}</option>')
    panels = [(root / "templates" / f"v2-{slug}.html").read_text(encoding="utf-8") for slug in EXTRA_PANELS]
    tokens = {"TOPICS": options, "DATA": data, "COUNT": str(len(ordered)),
              "INITIAL": "".join(initial_card(t, topics) for t in ordered[:4]),
              "LEAD": escape(EXHIBITS[0][2]), "ACCENT": escape(EXHIBITS[0][3]),
              "INTRO": escape(EXHIBITS[0][4]), "EXHIBIT_TABS": "\n".join(tabs),
              "EXHIBIT_COUNT": str(len(EXHIBITS)), "EXHIBIT_OPTIONS": "".join(choices),
              "EXHIBIT_PANELS": "\n".join(panels),
              "EXHIBIT_STYLES": "\n  ".join(f'<link rel="stylesheet" href="./assets/{slug}.css">'
                                            for slug in ("orbit", *EXTRA_PANELS)),
              "EXHIBIT_SCRIPTS": "\n  ".join(f'<script defer src="./assets/{slug}.js"></script>'
                                             for slug in EXTRA_PANELS),
              "REGISTER_DATA": (root / "data/v2-register-dates.json").read_text(encoding="utf-8")
                              .replace("<", "\\u003c").replace(">", "\\u003e")}
    for key, value in tokens.items():
        page = page.replace("{{" + key + "}}", value)
    (stage / "v2/index.html").write_text(page, encoding="utf-8")
