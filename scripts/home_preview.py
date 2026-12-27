"""Build the interactive homepage and visual pages from CoolCode's existing public catalogue."""
from hashlib import sha256
from directory_notes import context, read_notes, static_details
import experiences
import interactive_canada
import latest_preview
import update_display
from tool_finder import ALIASES, PICKS
import curiosity, preview_shelves, preview_discovery, preview_features, preview_factbar
import personal_preview, personal_thanks, personal_detours, personal_postcards
import json
from home_routes import publish_home
import re
from html import escape
from urllib.parse import urljoin, urlsplit
from retro_preview import extras, add_preview_controls
from community_preview import write_community
from import_preview_register_dates import tobique_year_split

ORIGIN = "https://coolcode.ca/"
FIRST = ["halifaxtimelens", "renewalbench", "atip", "fedifootprint"]
EXPERIENCE_PICKS = ("old-web-explorer", "birthday-radio", "light-shift")
EXHIBITS = (
    ("shopfronts", "Halifax shopfronts", "What happened to", "the Halifax hat shop?",
     "The 1890–91 directory lists G. J. Hiseler selling hats at 80 Upper Water Street. Remember the name on the sign. Switch to 1899–1900 and take a walk along the street."),
    ("buried", "Buried in the reports", "What’s hiding in", "public reports?",
     "Choose a file. See when avocados overtook grapefruit, check CIRA’s books or guess whether a piano outsold a canoe. Each example links to the original record."),
    ("buoytrail", "Buoy trail", "How far did it drift", "to end up closer?",
     "Follow a buoy from the Labrador Sea in three-hour steps. Compare the winding track with the shortest distance from its starting point."),
    ("lastinning", "Last inning", "Can you see", "the comeback coming?",
     "It’s Game 6 in Toronto, October 1993. Reveal half an inning at a time and watch the lead change. Or rewind to the Expos’ very first game."),
    ("instantfilm", "Instant film", "What fits", "in the picture?",
     "Slide the frame along the waterfront. Compare the same scene on two sizes of instant film. Can you keep both the boat and the lighthouse?"),
    ("tapedeck", "Tape deck", "Which machine", "plays this tape?",
     "Hi8 and Digital8 recordings can look identical on the shelf. Choose a recording, line up a player and press Play to check the match."),
    ("icebalance", "Ice balance", "Did both glaciers", "gain snow and ice?",
     "Roll back the years at Peyto and Place glaciers. Look for the rare year when both ended the season with more mass than they started with."),
    ("starlines", "Star rhythm", "Can you recover", "a star’s rhythm?",
     "Fold 19 observations of Plaskett’s Star onto one orbit. Tune the period until measurements taken decades apart trace the same wave."),
    ("chargecurve", "Charge time", "Can you hit", "two seconds?",
     "Pick a resistor and a capacitor, then watch a virtual voltage rise. Try to reach 90% of the supply within a tenth of a second of the target."),
    ("sortlunch", "Lunch bins", "Where does", "the pizza box go?",
     "Sort a Toronto lunch into recycling, organics and garbage. The lid and the greasy base of a pizza box can go different ways."),
    ("fastclock", "Clock drift", "How late is", "one part per million?",
     "Run two clocks side by side for a week or a year. Tune a fast or slow oscillator and see when it slips a whole second."),
    ("wordgrid", "Hidden towns", "Can you spot", "three Canadian towns?",
     "Find three places with observatories in a pocket word search. Tap the first and last letters in any order. A new grid changes the hunt."),
    ("archiveweight", "Vancouver web archive", "Which weighs more,", "video or HTML?",
     "Vancouver’s January 2019 web crawl saved 8,852 HTML responses and just 32 video responses. Switch from counts to bytes, then try PDFs."),
    ("phoneline", "Dial-up ’95", "Could you download", "a demo before dinner?",
     "It’s 1995 and someone wants the phone in ten minutes. Pick a file and a modem speed. How much of the download gets through before the call?"),
    ("ricebowls", "One more bowl", "Why does a sixth bowl", "cost another $4.18?",
     "Cook rice, eggs and vegetables for five people, then invite one more. Watch the checkout total jump when you run out of an ingredient."),
    ("gatewalk", "Gate deadline", "How long can you", "wait in line?",
     "You arrive at Halifax airport at 08:15 with a bag to check. Move the security wait up by 15 minutes. Can you still reach the gate by 09:40?"),
    ("renderlab", "Render race", "Can the faster computer", "use less energy?",
     "Race two computers through the same batch of frames. Turn down the power draw on the faster machine and find the point where they use the same energy."),
    ("perspective", "Lighthouse trick", "Can you hold", "a lighthouse?",
     "Line up an 18-metre tower with an 18-centimetre hand. Double the distance to the lighthouse, then try to make them match again."),
    ("downpour", "Rain barrel", "How much rain", "fills a barrel?",
     "Try a July downpour in Fort Langley, B.C. Change the roof area or tank size to see how many litres spill."),
    ("fixorreplace", "Fridge repair", "Is one extra year", "worth the repair?",
     "A fridge needs a $400 fix. Compare four more years of use with five, then try a different quote. Watch when the cheaper option changes."),
    ("crossingclock", "Border standards", "How often did the border", "meet its wait standard?",
     "Start at Peace Arch in August 2025. Compare the share of time within the service standard a year earlier, or choose another Canadian crossing."),
    ("holidays", "Holiday calendars", "Same Monday,", "different holiday?",
     "Flip between two Canadian calendars. Find the days they share, the ones only one lists and the holidays that change names across a border."),
    ("oil", "100 barrels", "How do 100 barrels", "leave Canada?",
     "Follow Canadian crude oil exports by pipeline, ship and rail. Switch years to see how the mix changed, or pick a route to compare its share across all three years."),
    ("copies", "Popular records", "Which government file", "stayed popular longer?",
     "One document drew 999 copy requests in a single month. Another turned up again and again. Switch the measure to see how the ranking changes."),
    ("prices", "Grocery prices", "Which coast pays more", "at the checkout?",
     "Pick a product and slide through a year of average prices in British Columbia and Nova Scotia. Try coffee, salmon or a dozen eggs."),
    ("snow", "Snow at the door", "How high would the snow", "come up your front door?",
     "Put a weather station’s snow depth against a two-metre door. Move through a snowy month and see when the snow reached the letter slot."),
    ("classroom", "Classroom names", "Which names were popular", "the year you were born?",
     "Pick your birth year. Each desk in this imaginary classroom holds a popular baby name. Choose one to follow it through the years."),
    ("harbour", "Harbour clock", "How many cruise ships", "share the harbour?",
     "Move the clock through a day in a saved port schedule. Watch ships arrive and leave, or jump to the busiest moment on the timetable."),
    ("wrecks", "Shipwreck days", "How many wrecks", "on one day?",
     "Open the Nova Scotia shipwreck register on August 24, 1873. Pick a dot on the chart to meet a vessel, then change dates to see where the reports gather."),
    ("mail", "Mail room 1874", "Which Springfield", "gets this letter?",
     "Canada’s 1874 postal directory lists six Springfields. Use the clue on the envelope to sort a letter, then try another place with more than one office."),
    ("tides", "Tide clock", "How far can the tide", "lift a boat?",
     "Move two boats through the same 24 hours. Compare the Bay of Fundy with Halifax or the Pacific coast using Canadian tide predictions."),
    ("freeze", "First freeze", "When did the temperature", "first reach freezing?",
     "Pick a weather station and a year. Follow the daily lows from July to December and find the first recorded dip to zero."),
    ("sunset", "Sunset race", "Can you fly fast enough", "to see sunset twice?",
     "Take off from Halifax just as the Sun sets. Change your speed or the season and see if you can reach Vancouver in time for a second sunset."),
    ("windows", "Two windows", "Is it still light", "on the other coast?",
     "Look out two Canadian windows at the same moment. Slide through a day, or jump to sunset in one city and see how much daylight the other has left."),
    ("lights", "Lighthouse signals", "When do two lights", "blink together?",
     "Put two coastal lights on the horizon. Start their published patterns together, then move the clock to see when each one shines."),
    ("moonshadow", "Moon shadows", "How long is a shadow", "on the Moon?",
     "Plant a one-metre post at a lunar crater. Move through the recorded evenings and watch its shadow change with the height of the Sun."),
    ("lakes", "Halifax lake dive", "What changes", "as you dive?",
     "Lower a probe through two sampling visits to Lake Banook. Try the same comparison at Kearney Lake, Bayers Lake or another Halifax-area station."),
    ("labels", "Canadian labels", "What does a Canadian", "label tell you?",
     "A coffee roaster can name the town where it roasts the beans and still leave their origin a mystery. Peel a label, then compare five products."),
    ("gifts", "Charity gifts", "Where did this charity’s", "gifts go?",
     "Follow gifts from 20 Canadian charities. Choose a recipient to see its share, then change years to see where the money went."),
    ("desktop", "Desktop 2003", "What did Canadians", "do online in 2003?",
     "Open an activity on a 2003 desktop. Compare how often internet users in two parts of Canada reported doing it."),
    ("disks", "Floppy disks", "How many floppies", "for one photo?",
     "Pack a file onto 3½-inch disks, then see how long the same file would take to download over dial-up, cable or fibre."),
    ("compass", "Compass north", "Why does a compass", "miss true north?",
     "Imagine walking north by compass. In Langley you veer east. In Halifax you veer west. Change the distance to see how far you miss your mark."),
    ("spectrum", "Radio waves", "How long is", "a radio wave?",
     "An FM radio wave can span a room. A Wi-Fi wave fits in your hand. Try both and watch the ruler change as the waves get shorter."),
    ("fountains", "Water stops", "How long to", "the next water stop?",
     "Move along Vancouver’s English Bay waterfront. Compare walking, running and cycling times to the next mapped fountain, or set your own speed."),
    ("patchbay", "Internet exchanges", "Which networks meet", "in your city?",
     "At an internet exchange, networks can pass traffic directly to one another. See who joined or left the listings in Halifax, Winnipeg and Vancouver."),
    ("grain", "Prairie grain", "Who filled the", "grain elevator?",
     "Choose a crop, province and crop year. Each slice of the elevator shows a shipping point’s share of the reported deliveries."),
    ("wikipedia", "Wikipedia ranks", "What climbed Canada’s", "Wikipedia rankings?",
     "Pin an article and move through a week of Canadian readership rankings. Try the eclipse, an election or a recent saved week."),
    ("salmon", "Salmon runs", "How many sockeye", "came home?",
     "Pick a B.C. river. Each scale on the fish is a year. Select one to see the estimate of adult sockeye that spawned naturally."),
    ("winterroads", "NWT winter road", "How long was the whole", "winter road open?",
     "Travelling from Wrigley to Fort Good Hope takes three stretches of seasonal road. Move the date to see when all three recorded seasons overlapped."),
    ("lock", "Lift locks", "How high can", "a boat climb?",
     "Raise a boat in two Ontario lift locks and compare how far each chamber travels."),
    ("maps", "Toronto maps", "What stood", "here before?",
     "Slide between Toronto’s 1884 and 1890 fire insurance maps. Pick a site and look for what moved, appeared or disappeared."),
    ("weather", "Station weather", "Same day.", "Different skies?",
     "Compare two Canadian weather stations day by day. Try a saved month or load another month from Environment and Climate Change Canada."),
    ("orbit", "Orbit clock", "How long is a year", "somewhere else?",
     "Start the clock. Watch Earth circle the Sun while a planet in another system circles its own star."),
    ("bus", "Bus rush hour", "Which way is busier", "at rush hour?",
     "See how full TransLink buses get in Metro Vancouver, or follow a day of Halifax Transit boardings. Try Spring Garden at 8 a.m. and again at 4 p.m."),
    ("licences", "Gambling licences", "When do the licences", "in each register end?",
     "Each bar counts entries with a published end date that year. Pick a register and a year to see which records explain the bar."),
) + interactive_canada.EXHIBITS
PLAY_IDS = tuple(row[0] for row in interactive_canada.EXHIBITS)
EXTRA_PANELS = ("spectrum", "salmon", "winterroads", "lock", "maps", "weather", "licences")
INLINE_PANELS = {"orbit", "prices", "bus", *EXTRA_PANELS, *PLAY_IDS}
PICKER_GROUPS = {
    "New to explore": ("buried", "buoytrail", "lastinning", "instantfilm", "tapedeck", "icebalance",
                       "starlines", "chargecurve", "sortlunch", "fastclock", "wordgrid", "archiveweight"),
    "Quick experiments": ("phoneline", "ricebowls", "gatewalk", "renderlab"),
    "Everyday experiments": ("perspective", "downpour", "fixorreplace", "crossingclock"),
    "Interactive Canada": PLAY_IDS,
    "Places & journeys": ("shopfronts", "harbour", "wrecks", "mail", "windows", "fountains", "lights", "compass", "maps", "lock", "winterroads", "bus"),
    "Water, wildlife & weather": ("tides", "freeze", "snow", "lakes", "salmon", "weather"),
    "Space & science": ("sunset", "moonshadow", "orbit", "spectrum"),
    "Internet & culture": ("classroom", "patchbay", "desktop", "disks", "wikipedia"),
    "Markets & public records": ("oil", "copies", "labels", "grain", "gifts", "prices", "holidays", "licences"),
}


def absolute(path, base=ORIGIN):
    url = urljoin(base, path)
    target = urlsplit(url)
    if target.scheme != "https" or not target.hostname or target.username or target.password:
        raise ValueError(f"Invalid catalogue destination {path}")
    return url


def extract(item, note=None):
    page = absolute(item["url"])
    result = {
        "id": item["id"], "name": item["title"], "topic": item["category"], "url": page,
        "description": item["description"], "task": item.get("task_label", ""),
        "tags": " ".join(item["tags"]), "browser": item["access"] == "browser",
    }
    result.update(context(item, note))
    if item["access"] == "install" or item.get("install_url"):
        result["install"] = absolute(item.get("install_url") or item["url"])
        result["requires"] = item.get("requirements", "")
        if item.get("install_name"):
            result["install_name"] = item["install_name"]
    if item.get("use_cases"):
        result["examples"] = [[case["title"], absolute(case["path"], page)] for case in item["use_cases"]]
    if item["id"] in interactive_canada.PLAY_LABELS:
        result.setdefault("examples", []).insert(0, (interactive_canada.PLAY_LABELS[item["id"]], page+"#play"))
    return result


def initial_card(item, topics):
    topic = topics[item["topic"]]
    mark = f'data-tool-id="{escape(item["id"], quote=True)}"' if item["browser"] else 'data-finder-kind="install"'
    return f'''<li class="dir-card"><span class="dir-topic">{escape(topic)}</span>
<h3><a href="{escape(item["url"],quote=True)}"><span class="dir-mark" {mark} aria-hidden="true"></span>{escape(item["name"])}</a></h3>
<p>{escape(item["intro"])}</p>{update_display.stamp_link(item["id"], item.get("updated", []))}{static_details(item)}</li>'''


# Point to public examples already in the catalogue. The current tool URL and
# example title come from the same source as the sitemap, even after a merge.
STARTING_POINTS = {
    "Money & work": (
        ("priceatlas", "nunavut-food-price-survey/"), ("paygrid", "it-02/"),
        ("paygrid", "it-04/"), ("paygrid", "ec-05/"),
        ("movebench", "vehicle-fees.html"), ("tuitiontrail", "records/international/"),
        ("businessbench", "records/7225/"), ("priceatlas", "shrinkflation/"),
    ),
    "Around town": (
        ("pickupday", "halifax/"), ("waternotice", "isc/"),
        ("carecompass", "alberta-history/"), ("schoolcompass", "catchments/"),
        ("canopycensus", "langley/"), ("halifaxtimelens", "cogswell.html"),
        ("postmarkplaces", "archive/"), ("mainstreetcensus", "records/nova-scotia-fishing/"),
    ),
    "Travel & the outdoors": (
        ("tripbrief", "entry/japan/"), ("ferryrecord", "nova-scotia/"),
        ("weatherarchive", "climate/freezing/"), ("parkvisits", "international/"),
        ("nightfinder", "canadian-dark-hours/"), ("lightkeeper", "keepers/"),
        ("planetpapers", "canadian-discoveries/"), ("lakeprofiles", "stocking/29815fea97d7b3f8/"),
    ),
    "Behind the numbers": (
        ("importtrail", "records/hs-900580/"), ("foodlabledger", "authenticity/"),
        ("gamblingregulatorwatch", "regulators/tobique/"), ("cancon-atlas", "mixed-decisions/"),
        ("charityflows", "nonprofits/"), ("spectrum-explorer", "amateur-call-signs/"),
        ("ballparkdiary", "seasons/montreal-expos-1981/"), ("gridpulse", "flows/"),
    ),
}


def browse_group(key, title, links):
    heading = escape(key, quote=True)
    return (f'<details><summary id="{heading}">{escape(title)} <small>{len(links)}</small></summary>'
            f'<nav aria-labelledby="{heading}">{"".join(links)}</nav></details>')


def browse_section(key, title, count, body):
    return (f'<details id="{key}" name="directory-shelf"><summary>{escape(title)} '
            f'<small>{count}</small></summary>{body}</details>')


def browser_tool_index(catalogue, topics, activities):
    """Build ordinary links on the root, independent of card filters and JavaScript."""
    groups = {key: [] for key in topics}
    examples = {}
    for item in catalogue:
        if item["access"] != "browser":
            continue
        groups[item["category"]].append(item)
        for case in item.get("use_cases", []):
            examples[item["id"], case["path"]] = (urljoin(item["url"], case["path"]), case["title"])
    total = sum(map(len, groups.values()))
    sections = []
    for key, entries in groups.items():
        if not entries:
            continue
        links = []
        for item in sorted(entries, key=lambda row: row["title"].casefold()):
            title, task = item["title"], item.get("task_label")
            subtitle = f' <span>{escape(task)}</span>' if task and task.casefold() != title.casefold() else ""
            links.append(f'<a href="{escape(item["url"])}">{escape(title)}{subtitle}</a>')
        sections.append(browse_group("subject-" + key, topics[key], links))
    tools = browse_section("tool-subjects", "Browser tools by subject", total, "".join(sections))
    kinds = []
    activities = sorted(activities, key=lambda row: row["name"].casefold())
    for kind, label in experiences.KINDS.items():
        links = [f'<a href="{escape(row["href"])}">{escape(row["name"])}</a>'
                 for row in activities if row["kind"] == kind]
        if links:
            kinds.append(browse_group("activity-" + kind, label, links))
    activities_html = browse_section("experience-index", "Experiences", len(activities), "".join(kinds)) if kinds else ""
    picks, count = [], 0
    for i, (name, keys) in enumerate(STARTING_POINTS.items()):
        links = []
        for key in keys:
            if key not in examples:
                continue
            url, title = examples[key]
            links.append(f'<a href="{escape(url)}">{escape(title)}</a>')
        if links:
            picks.append(browse_group(f"example-group-{i}", name, links))
            count += len(links)
    cases = browse_section("example-index", "Selected examples", count, "".join(picks)) if count else ""
    ids = {r["id"] for r in activities}
    trails = [f'<a href="/explore/#trail-{slug}">{escape(title)} <span>{len(keys)} stops</span></a>'
              for slug, (title, keys) in experiences.TRAILS.items() if set(keys) <= ids]
    trail_links = browse_section("trail-index", "Follow a trail", len(trails),
                                 '<nav aria-label="Trails">' + ''.join(trails) + '</nav>') if trails else ""
    return tools + activities_html + trail_links + cases


def experience_picks(activities):
    """Offer a few direct starting points even without JavaScript."""
    by_id = {row["id"]: row for row in activities}
    links = []
    for key in EXPERIENCE_PICKS:
        row = by_id.get(key)
        if not row:
            continue
        links.append(f'<a href="{escape(row["href"])}"><svg class="dir-mark dir-activity" '
                     f'aria-hidden="true" viewBox="0 0 32 32" width="24" height="24">'
                     f'<use href="/assets/experience-marks.svg#{escape(key)}"/></svg>{escape(row["name"])}</a>')
    if not links:
        return ""
    return (f'<nav class="dir-picks" aria-label="Featured experiences" data-no-print>'
            f'<strong>Try an experience</strong>{"".join(links)}'
            f'<a href="/explore/">Browse all {len(activities)}<span class="dir-visually-hidden"> experiences</span> →</a></nav>')


def write_home_preview(stage, root, categories, catalogue, *, features=None):
    slugs = [row[0] for row in EXHIBITS]
    if len(set(slugs)) != len(slugs):
        raise ValueError("Homepage visuals must have unique routes")
    flags = preview_features.settings(root) if features is None else features
    notes = read_notes(root, catalogue)
    tools = [extract(item, notes.get(item["id"])) for item in catalogue]
    changes = update_display.load_changes(root)
    for item, original in zip(tools, catalogue):
        item['updated'] = update_display.stamps(original, changes)
        if item['id'] in ALIASES:
            item['aliases'] = ALIASES[item['id']]
    topics = {item["id"]: item["title"] for item in categories}
    ordered = sorted(tools, key=lambda t: (FIRST.index(t["id"]) if t["id"] in FIRST else len(FIRST),
                                           t["name"].casefold(), t["id"]))
    # Keep separate identities and counts. The browser can look up a parent's
    # subject, name and source link without another copy on every visual page.
    activities = [{key: row[key] for key in ("id", "name", "href", "kind", "intro", "aliases", "parent")}
                  for row in experiences.read(root)]
    data = json.dumps({"topics": topics, "tools": ordered,
                       "experiences": activities, "kinds": experiences.KINDS,
                       "trails": experiences.public_catalogue(activities)["trails"]},
                      ensure_ascii=False, separators=(",", ":"))
    data = data.replace("&", "\\u0026").replace("<", "\\u003c").replace(">", "\\u003e")
    options = "".join(f'<option value="{escape(k,quote=True)}">{escape(v)}</option>' for k,v in topics.items())
    page = (root / "templates/home-v2.html").read_text(encoding="utf-8")
    page = page.replace("{{CHRISTMAS_STRIP}}", (root / "templates/christmas-strip.html").read_text(encoding="utf-8"))
    panels = [(root / "templates" / f"v2-{slug}.html").read_text(encoding="utf-8") for slug in EXTRA_PANELS]
    panels.append(interactive_canada.panels())
    guides = json.loads((root / "data/topics.json").read_text(encoding="utf-8"))
    guide_links = "".join(
        f'<a href="/topics/{escape(slug)}/">{escape(item["title"])}</a>'
        for slug, item in sorted(guides.items(), key=lambda pair: pair[1]["title"].casefold())
    )
    # Share the finder’s editorial choices. Skip installations and retired entries.
    hints = json.loads((root / "data/finder-hints.json").read_text(encoding="utf-8"))
    available = {t["id"]: t for t in tools if t["browser"]}
    popular = [available[key] for key in PICKS if key in available][:4]
    reader_tools = "".join(
        f'<a href="{escape(tool["url"])}"><span class="dir-mark" data-tool-id="{escape(tool["id"])}" '
        f'aria-hidden="true"></span>{escape(hints.get(tool["id"]) or tool["name"])}</a>'
        for tool in popular)
    tokens = {"READER_TOOLS": reader_tools, "LAST_UPDATE": update_display.home_stamp(changes, catalogue), "GUIDES": guide_links, "GUIDE_COUNT": str(len(guides)), "TOPICS": options, "DATA": data, "COUNT": str(len(ordered)),
              "RESULT_COUNT": str(len(ordered) + len(activities)),
              "EXPERIENCE_PICKS": experience_picks(activities),
              "INITIAL": "".join(initial_card(t, topics) for t in ordered[:4]),
              "EXHIBIT_KEYS": json.dumps([row[0] for row in EXHIBITS]),
              "EXHIBIT_COUNT": str(len(EXHIBITS)),
              "EXHIBIT_PANELS": "\n".join(panels),
              "EXHIBIT_STYLES": "\n  ".join(f'<link rel="stylesheet" href="./assets/{slug}.css">'
                                            for slug in ("orbit", *EXTRA_PANELS)),
              "EXHIBIT_SCRIPTS": "\n  ".join(f'<script defer src="./assets/{slug}.js"></script>'
                                             for slug in EXTRA_PANELS)}
    for key, filename in (("HALIFAX_BUS", "v2-halifax-bus.json"), ("REGISTER_DATA", "v2-register-dates.json"), ("SPECTRUM_DATA", "v2-spectrum.json"),
                          ("WINTERROADS_DATA", "v2-winterroads.json")):
        raw = (root / "data" / filename).read_text(encoding="utf-8")
        tokens[key] = raw.replace("<", "\\u003c").replace(">", "\\u003e")
    import apod_panel
    tokens["APOD"] = apod_panel.render(json.loads((root / "data/latest.json").read_text()).get("apod", []))
    tokens["TOBIQUE_YEAR_SPLIT"] = tobique_year_split(json.loads(tokens["REGISTER_DATA"])["tobique"])
    tokens.update(preview_shelves.shelves(root, catalogue, tools))
    # Keep the public promises identical on the landing page and About.
    about = (root / "about/index.html").read_text(encoding="utf-8")
    _, marker, rest = about.partition("<!-- public commitments -->")
    promises, end, _ = rest.partition("<!-- end public commitments -->")
    if not marker or not end or not promises.strip():
        raise ValueError("Missing public commitments in about/index.html")
    tokens["COMMITMENTS"] = promises.strip()
    tokens.update(extras(stage, root, categories, tools, EXHIBITS))
    for key, value in tokens.items():
        page = page.replace("{{" + key + "}}", value)
    preview = stage / "v2"
    asset_dir = preview / "assets"
    asset_dir.mkdir(parents=True, exist_ok=True)

    # Admin uses the same choices and labels as the public exhibit picker.
    (preview / "visuals.json").write_text(json.dumps(
        [{"id": slug, "title": title} for slug, title, *_ in EXHIBITS],
        ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    page = page.replace("{{LATEST}}", latest_preview.build(root, preview, catalogue))

    def save_versioned(name, contents):
        stem, suffix = name.rsplit(".", 1)
        filename = f"{stem}.{sha256(contents).hexdigest()[:12]}.{suffix}"
        (asset_dir / filename).write_bytes(contents)
        return filename

    page = page.replace("{{GALLERY_PICKS}}", preview_shelves.gallery_picks(root, save_versioned))
    page = page.replace("{{DISCOVERY_INDEX}}", save_versioned("discovery.json", preview_discovery.build(root, EXHIBITS)))
    page = page.replace("{{FACT_BAR}}", preview_factbar.build(root, save_versioned))
    covers = []
    for key, item in curiosity.featured():
        name = f"cab-{key}.svg"
        cover = save_versioned(name, (root / "assets" / name).read_bytes())
        covers.append(f'<a class="visual-card" href="{urljoin(ORIGIN, curiosity.href(key))}">'
                      f'<img loading="lazy" src="./assets/{cover}" alt="" width="480" height="176">'
                      f'<span class="visual-text"><small>{escape(item.action)}</small>'
                      f'<strong>{escape(item.title)}</strong></span></a>')
    page = page.replace("{{CABINET}}", "".join(covers)).replace("{{CABINET_COUNT}}", str(len(curiosity.EXHIBITS)))

    for key, value in personal_preview.build(root, preview, catalogue, save_versioned).items():
        page = page.replace("{{" + key + "}}", value)

    if flags["forum"]:
        write_community(preview, root, tools, EXHIBITS, save_versioned)

    def version_asset(match):
        name = match.group("name")
        filename = save_versioned(name, (root / "v2/assets" / name).read_bytes())
        return match.group("attribute") + "./assets/" + filename

    page = re.sub(r'(?P<attribute>(?:src|href)=")\./assets/(?P<name>[\w-]+\.(?:js|css))(?=")',
                  version_asset, page)
    # New exhibits travel independently, so a visit to the homepage does not
    # download a dozen unrelated illustrations and datasets.
    visuals, fragments = {}, {}
    for slug, *_ in EXHIBITS:
        if slug in INLINE_PANELS:
            continue
        source = (root / "templates" / f"v2-{slug}.html").read_text(encoding="utf-8")
        if "{{EXAMPLE_DATA}}" in source:
            if slug == "archiveweight":
                crawl = json.loads((root / "facts/inputs/vancouver-web-2019.json").read_text(encoding="utf-8"))
                raw = json.dumps({key: crawl[key] for key in ("responseFormats", "responseBlockBytesByFormat")})
            else:
                raw = (root / "data" / f"v2-{slug}.json").read_text(encoding="utf-8")
                json.loads(raw)
            source = source.replace("{{EXAMPLE_DATA}}", raw.replace("<", "\\u003c").replace(">", "\\u003e"))
        fragments[slug] = source
        payload = json.dumps(source, ensure_ascii=False).encode("utf-8")
        visuals[slug] = {"panel": save_versioned(f"{slug}.panel.json", payload)}
        for suffix in ("css", "js"):
            filename = f"{slug}.{suffix}"
            visuals[slug][suffix] = save_versioned(filename, (root / "v2/assets" / filename).read_bytes())
    page = page.replace("{{VISUAL_ASSETS}}", json.dumps(visuals, separators=(",", ":")))
    home_title = "CoolCode.ca · Canadian public data tools and calculators"
    metadata = (root / "templates/home-metadata.html").read_text().rstrip()
    tool_index = browser_tool_index(catalogue, topics, activities)
    for route in (None, *EXHIBITS):
        selected, title, hero_lead, hero_accent, hero_intro = route or EXHIBITS[0]
        prefix = "../" if route else "/"
        folder = preview / (selected if route else "")
        folder.mkdir(exist_ok=True)
        tabs, choices = [], {}
        for slug, label, lead, accent, intro in EXHIBITS:
            active = slug == selected
            attrs = " ".join(f'data-{key}="{escape(value, quote=True)}"'
                             for key, value in (("lead", lead), ("accent", accent), ("intro", intro)))
            tabs.append(f'<a href="{prefix}{slug}/" role="tab" id="dd-tab-{slug}" data-desk-tab="{slug}" '
                        f'aria-controls="dd-{slug}" aria-selected="{str(active).lower()}" {attrs}>{escape(label)}</a>')
            choices[slug] = f'<option value="{slug}"{" selected" if active else ""}>{escape(label)}</option>'
        chooser = "".join(f'<optgroup label="{escape(group, quote=True)}">' +
                          "".join(choices[slug] for slug in members) + "</optgroup>"
                          for group, members in PICKER_GROUPS.items())
        view_tokens = {
            "METADATA": '  <meta name="robots" content="noindex,follow">' if route else metadata,
            # Keep a stable homepage heading as the featured question changes.
            "BRAND_TAG": "span" if route else "h1", "QUESTION_TAG": "h1" if route else "h2",
            "TOOL_INDEX": '<a class="dir-index-link" href="/#browse-all">Browse all tools, experiences and examples →</a>' if route else tool_index,
            "HOME_TITLE": home_title, "POSITION": f"{EXHIBITS.index(route or EXHIBITS[0]) + 1:02}",
            "LEAD": escape(hero_lead), "ACCENT": escape(hero_accent), "INTRO": escape(hero_intro),
            "META_DESCRIPTION": escape(hero_intro, quote=True) if route else
                "CoolCode.ca is an independent Canadian project. Explore public data with free tools, maps and calculators. Check the original sources and read the code on GitHub.",
            "TITLE": f"{escape(title)} · CoolCode.ca" if route else home_title,
            "NEW_VISUALS": " ".join(f'<a href="/{slug}/">{escape(label)}</a>'
                                    for slug, label, *_ in EXHIBITS if slug in PICKER_GROUPS["New to explore"][:4]),
            "ROOT_PREFIX": prefix, "DISCUSSION_VIEW": selected, "EXHIBIT_TABS": "\n".join(tabs), "EXHIBIT_OPTIONS": chooser,
        }
        view_tokens["VISUAL_PANELS"] = "\n".join(
            fragments[slug].replace('="./assets/', f'="{prefix}assets/') if slug == selected else
            f'<section id="dd-{slug}" role="tabpanel" aria-labelledby="dd-tab-{slug}" hidden data-pending-panel>'
            '<p class="visual-noscript" role="status">Opening visual…</p></section>'
            for slug in fragments)
        active_assets = visuals.get(selected)
        view_tokens["VISUAL_STYLE"] = (
            f'<link rel="stylesheet" href="{prefix}assets/{active_assets["css"]}" data-visual-style="{selected}">'
            if active_assets else "")
        view_tokens["VISUAL_SCRIPT"] = (
            f'<script defer src="{prefix}assets/{active_assets["js"]}" data-visual-code="{selected}"></script>'
            if active_assets else "")
        html = page.replace('="./assets/', f'="{prefix}assets/')
        for key, value in view_tokens.items():
            html = html.replace("{{" + key + "}}", value)

        def show_route(match):
            return match[1] + ("" if match[2] == selected else " hidden") + ">"

        html = re.sub(r'(<section id="dd-([a-z]+)" role="tabpanel" aria-labelledby="dd-tab-\2")(?: hidden)?>',
                      show_route, html)
        # Existing category bookmarks open the matching directory filter. Only
        # send anchors exclusive to the original layout back to that layout.
        legacy = []
        classic = stage / "v1/index.html"
        if not route and classic.exists():
            def ids(markup):
                return set(re.findall(r'\sid="([a-zA-Z0-9_-]+)"', markup))
            legacy = sorted(ids(classic.read_text()) - ids(html) - topics.keys())
        html = html.replace("{{CLASSIC_ANCHORS}}", json.dumps(legacy))
        (folder / "index.html").write_text(html, encoding="utf-8")
    for section in (personal_thanks, personal_detours, personal_postcards):
        section.write(stage, root)
    preview_features.apply(preview, flags)
    add_preview_controls(preview, root, save_versioned)

    return publish_home(stage, tools)
