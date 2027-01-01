"""Build the optional cross-site finder from the same public pages as both homepages."""
from collections import Counter, defaultdict
import json
import math
import re
import unicodedata
from urllib.parse import urlsplit

import connections
import tool_paths
import curiosity
import directory_notes
import experiences
import interactive_canada
import news_preview
import public_questions


# Only alternate names that aren't reliably present in titles. Keys alone
# never publish a destination. Retired tools drop out with the catalogue.
ALIASES = {
    "telecompulse": ("ITU",),
    "ix-ledger": ("IX", "IXP", "TorIX", "internet exchange", "peering", "CIRA", "RIPE K-root", "Nutrien", "OVHcloud"),
    "anycastcompass": ("K-root", "anycast", "DNS root server"),
    "carecompass": ("daycare", "day care", "childcare", "child care"),
    "carehomeatlas": ("nursing homes", "long term care"),
    "priceatlas": ("groceries", "grocery", "grocery prices", "food prices"),
    "charityflows": ("charity", "charities"),
    "lastmilepercentile": ("speed test", "internet speed"),
    "namewaves": ("baby names",),
    "parcelbench": ("Canada Post", "parcel tracking", "shipping calculator"),
    "planetpapers": ("exoplanets",),
    "processinghistory": ("immigration wait times", "IRCC", "IRCC country", "applying from", "search by country"),
    "gamblingregulatorwatch": ("gambling", "casino licences"),
    "terminalpulse": ("airports", "airport traffic"),
    "dnslens": ("DNS lookup",),
    "salestax": ("GST", "HST", "sales tax"),
    "streamatlas": ("radio", "internet radio"),
    "slowweb": ("dial-up",),
}

# No snippets are shown. Store distinct supporting words, omitting filler
# and words already present in higher-ranked fields.
FILLER = set("the a an and or of to for by is are in on at as it its that this with from your you can how what which where when who do does did".split())


def words(text):
    folded = unicodedata.normalize("NFKD", text.casefold())
    return re.findall(r"[^\W_]+", "".join(c for c in folded if not unicodedata.combining(c)))


def read(path, missing):
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else missing


# Editorial picks informed by recent aggregate readership. No counts or visitor
# histories ship with the site. Missing or retired IDs are skipped at build time.
PICKS = ("priceatlas", "businessbench", "carecompass", "namewaves", "portwindow",
         "planetpapers", "inspectiontrail", "halifaxtimelens", "salmonlines",
         "gamblingregulatorwatch")


# Small subject groups disambiguate broad categories and overlapping place names.
# Each link works both ways. Retired or unpublished tools never enter the pool.
RELATED = (
    "townheritage museumatlas halifaxtimelens headlinevault archive-shelf ephemeraatlas",
    "planetpapers otherworldnames skyarchive missionmedia skygeometry nightfinder",
    "salmonlines herringshore trawldeck occurrenceatlas saraatlas riverpulse",
    "charityflows granttrail researchgrants researchledger disclosureatlas donationradar",
    "gamblingregulatorwatch registrationcheck corporateghosts offshorerecords fraudpulse fineprintledger",
    "inspectiontrail violationsheet recallradar waternotice beachsheet donairafterdark",
    "strikewatch sameflight flightweather terminalpulse",
    "strikewatch parcelbench",
    "strikewatch transitreceipt ferryrecord",
    "portwindow harbournow dockdiary ferryrecord tidereceipt buoybench",
    "carecompass schoolcompass recreationatlas benefitcalendar movebench census-lens",
    "namewaves streetnamesakes namesforget census-lens postmarkplaces",
)


def suggestions(browser, contexts, reviewed=None):
    """Pack five links per context as offsets into the existing ordered labels."""
    ids = list(browser)
    positions = {key: i for i, key in enumerate(ids)}
    popular = [key for key in PICKS if key in browser]
    featured = list(dict.fromkeys(popular + ids))
    # Weight uncommon subject words and normalize for the length of each listing.
    terms = {}
    for key, item in browser.items():
        text = " ".join([item.get("title", ""), item.get("description", ""), *item.get("tags", [])])
        terms[key] = {w.rstrip("s") for w in words(text) if len(w) > 2 and w not in FILLER}
    counts = Counter(word for row in terms.values() for word in row)
    weights = {w: math.log((len(ids) + 1) / n) ** 2 for w, n in counts.items()}
    norm = {k: math.sqrt(sum(weights[w] for w in sorted(row))) or 1 for k, row in terms.items()}
    neighbours = defaultdict(Counter)
    curated = defaultdict(set)
    for line in RELATED:
        members = set(line.split()) & positions.keys()
        for key in members:
            curated[key].update(members)
    groups = []
    for path, keys in contexts.items():
        if path.startswith(("/connections/", "/topics/")):
            groups.append(keys)
    for group in groups:
        members = set(group) & positions.keys()
        # A broad collection such as Interactive Canada is weak evidence of similarity.
        for key in members:
            for other in members:
                neighbours[key][other] += 12 / max(3, len(members))

    def pack(keys, skip=None):
        unique = dict.fromkeys([*keys, *featured])
        return [positions[k] for k in unique if k in positions and k != skip][:5]

    packed = {"": pack([])}
    for key, item in browser.items():
        def score(other):
            shared = terms[key] & terms[other]
            similarity = sum(weights[w] for w in sorted(shared)) / (norm[key] * norm[other])
            return (3 * (other in curated[key]) + min(2, neighbours[key][other]) + 10 * similarity +
                    0.45 * (item.get("category") == browser[other].get("category")) +
                    0.12 * (other in popular))
        weights_by_tool = (reviewed or {}).get(key, {})
        ranked = sorted((k for k in ids if k != key),
                        key=lambda k: (weights_by_tool.get(k, 0), score(k)), reverse=True)
        packed[key] = pack(ranked[:5], key)
    for path, keys in contexts.items():
        valid = list(dict.fromkeys(k for k in keys if k in positions))
        if valid:
            related = [ids[i] for i in packed[valid[0]]]
            packed[path] = pack(valid + related)
    return packed


def write_index(stage, root, tools):
    """Write one row per public URL and return tool labels and contextual picks."""
    from mark_registry import section_kind
    browser = {t["id"]: t for t in tools if t["access"] == "browser"}
    names = {key: t.get("brand_name") or t.get("title", key) for key, t in browser.items()}
    pages = {}
    contexts = defaultdict(list)

    def add(href, title, group, *details, aliases=(), tags=(), kind=None, owner=None):
        if href.startswith("https://coolcode.ca/"):
            href = href[len("https://coolcode.ca"):]
        if (not href.startswith("/") or href.startswith("//") or "\\" in href
                or any(c.isspace() for c in href) or ".." in urlsplit(href).path.split("/")):
            raise ValueError(f"Invalid finder destination {href!r}")
        kinds = {"Tool": "tool", "Installable tool": "install", "Topic": "topic",
                 "Connection": "connection", "Field Note": "field-note", "Fact": "fact",
                 "Facts": "facts", "Interactive": "interactive", "CoolCode": "site"}
        owner = owner or urlsplit(href).path.split("/")[1]
        row = pages.setdefault(href, [href, title, group, [], [], [], kind or kinds.get(group, "record"),
                                      owner if owner in browser else ""])
        row[3].extend([title, *aliases])
        row[4].extend(tags)
        row[5].extend(details)

    data = root / "data"
    if (data / "lessons.json").is_file():
        import lessons
        add("/lessons/", "Things we learned", "CoolCode", "Project notebook", aliases=["lessons", "fixes"])
        for entry in lessons.load(root):
            add("/lessons/#" + entry["id"], entry["title"], "Things we learned",
                entry["tool"], entry["topic"], entry["keywords"], kind="site")
    categories = {c["id"]: c["title"] for c in read(data / "categories.json", [])}
    notes = read(data / "personal-tool-notes.json", {})
    for tool in tools:
        if tool["access"] == "install":
            add("/v1/#" + tool["id"], tool["title"], "Installable tool", tool.get("description", ""),
                aliases=[tool["id"]], tags=tool.get("tags", ()))
    for key, tool in browser.items():
        url = tool.get("url", "/" + key + "/")
        name = names[key]
        intro = directory_notes.context(tool, notes.get(key))["intro"] if "readme" in tool else ""
        add(url, name, "Tool", tool.get("description", ""), intro, categories.get(tool.get("category"), ""),
            aliases=[key, tool.get("title"), tool.get("task_label"), *ALIASES.get(key, ())],
            tags=tool.get("tags", ()))
        for item in [*tool.get("use_cases", []), tool.get("result_directory")]:
            if item:
                add(url + item["path"], item["title"], name)
        if key in interactive_canada.PLAY_LABELS:
            add(url + "#play", interactive_canada.PLAY_LABELS[key], name, "play interactive", kind="interactive")

    # Saved searches and map selections can include query strings and fragments.
    # Keep these out of the sitemap of canonical documents.
    for item in read(data / "finder-highlights.json", []):
        owner = urlsplit(item["href"]).path.split("/")[1]
        if owner not in browser:
            raise ValueError("Unknown highlight owner " + owner)
        add(item["href"], item["title"], names[owner], aliases=item.get("aliases", ()))
    for key, path, question in read(data / "preview-questions.json", []):
        if key in browser:
            add(browser[key]["url"] + path, question, names[key])
    if (stage / "topics/holiday-workshop/index.html").is_file():
        add("/topics/holiday-workshop/", "Holiday Workshop", "Topic",
            "A year of Canadian holiday countdowns, activities and printable cards.",
            aliases=["holiday countdown", "holiday activities", "Canadian holiday workshop"])
        add("/topics/holiday-workshop/#christmas", "Light up a Christmas village", "Topic",
            "Make a printable Christmas card with a snowy village and coloured lights.",
            aliases=["Christmas card", "Christmas lights", "Christmas village"])
    for slug, topic in read(data / "topics.json", {}).items():
        add("/topics/" + slug + "/", topic["title"], "Topic", topic["intro"])
        if slug == "what-happened-to-old-websites":
            route = "/topics/" + slug + "/"
            add(route, topic["title"], "Topic", aliases=["What happened to the old web?", "internet time machine",
                "retro internet", "internet archaeology", "web history search", "old internet"])
            for fragment, title, terms in [
                ("evening=1999", "An Evening Online in Canada", ["1999 dial-up simulator", "old internet", "Old Web Explorer", "modem sounds", "retro desktop", "Canadian ISP", "download an MP3"]),
                ("evening=1993&city=citylangleybc", "Call a bulletin board in 1993", ["Langley BBS", "dial up a modem", "FidoNet"]),
                ("evening=1999&city=cityhalifaxns", "Spend an evening in Halifax in 1999", ["Chebucto Community Net", "Nova Scotia internet"]),
                ("canada=2002", "What was it like to get online in Canada?", ["Canada by Year", "Canadian internet history", "dial-up share", "home broadband", "internet time machine"]),
                ("canada=1948", "Before the internet in Canada", ["DATAR", "teletype", "early computer networks", "Lake Ontario"]),
                ("canada=1993", "Dial into a Canadian bulletin board", ["FidoNet", "local BBS", "dial-up directory", "1993"]),
                ("q=Winamp", "Trace Winamp across the old web", ["Winamp skins", "MP3", "Tucows"]),
                ("q=GeoCities", "What happened to GeoCities?", ["homepage neighbourhoods", "OoCities", "TimesSquare"]),
                ("c=ansi&year=1996", "Browse the ANSI art packs of 1996", ["16colo.rs", "ASCII art", "BBS art"]),
                ("c=modules", "Which tracker music files fit on a floppy?", ["Modland", "Protracker", "chiptune"]),
                ("c=emoji", "Trace emoji to early Japanese mobile carriers", ["emoji origins", "SoftBank", "DoCoMo"]),
                ("c=bytes&q=0x80", "See a byte in 13 character encodings", ["code pages", "mojibake", "Windows-1252"]),
            ]:
                add(route + "#" + fragment, title, "Topic", aliases=terms)

        for task in topic["tasks"]:
            key = task["tool"]
            if key not in browser:
                continue
            contexts["/topics/" + slug + "/"].append(key)
            tool = browser[key]
            path = task.get("example", "")
            if "record" in task:
                path = tool["result_directory"]["path"] + task["record"] + "/"
            add(tool["url"] + path + task.get("selection", ""), task["label"], names[key],
                task.get("help", ""), topic["title"])
    for item in connections.comparisons(root):
        contexts[item["href"]].extend(urlsplit(path).path.split("/")[1] for _, path in item["tools"])
        add(item["href"], item.get("title") or item["question"], "Connection",
            item["description"], item["link"], *(t[0] for t in item["tools"]), aliases=[item["question"]])
    if (root / "field-notes/feed.xml").is_file():
        for item in news_preview.entries(root):
            if item["kind"] == "Field Note":
                add(item["url"], item["title"], "Field Note", item["summary"])
    fact_aliases = {
        "inspections": ["inspection facts", "restaurant inspection facts", "food inspection questions"],
        "party-contributions": ["political donation facts", "Donation Radar facts", "party donation questions"],
        "offshore": ["offshore facts", "Panama Papers facts"],
        "lightkeepers": ["lightkeeper facts", "lighthouse keeper facts"],
        "flybys": ["flyby facts", "asteroid questions"],
        "storm-internet": ["Grid Dark facts", "storm internet facts"],
        "transit-timing": ["bus timing facts", "Transit Receipt facts"],
        "ip-ranges": ["IP address facts", "TELUS facts", "Canadian IP history"],
        "record-retention": ["record retention facts", "how long does the government keep records"],
        "atip-requests": ["ATIP facts", "interesting ATIP requests", "freedom of information requests"],
        "importers": ["Import Trail facts", "Canadian import facts", "major importers quiz"],
    }
    for item in read(stage / "facts/bank.json", []):
        if "permalink" not in item:  # Minimal shared-layout fixtures only describe topic ownership.
            continue
        owner = urlsplit(item.get("record", "")).path.strip("/").split("/")[0]
        contexts["/facts/" + item["topicSlug"] + "/"].append(owner)
        add(item["permalink"], item.get("prompt", item["title"]), "Fact", item["topic"], item["fact"],
            item["question"], aliases=[item["title"]], owner=owner)
        add("/facts/" + item["topicSlug"] + "/", item["topic"], "Facts",
            aliases=fact_aliases.get(item["topicSlug"], ()))
    for row in public_questions.load(root, tools):
        add(row["href"], row["title"], "Question", row["answer"][0], *row["names"],
            aliases=row.get("aliases", ()), tags=[row["group"]], kind="fact", owner=row["tools"][0])
        contexts[row["href"]].extend(row["tools"])
    # Index the published Explorer routes on site search only. Each also
    # contains the full homepage, so keep these variants out of the sitemap.
    for visual in read(stage / "visuals.json", []):
        slug = visual["id"]
        if (stage / slug / "index.html").is_file():
            add("/" + slug + "/", visual["title"], "CoolCode Explorer",
                "homepage interactive visual", aliases=["Explorer " + visual["title"]], kind="interactive")
    for slug, exhibit in curiosity.EXHIBITS.items():
        if exhibit.tool in browser:
            add(curiosity.href(slug), exhibit.title, "Interactive", exhibit.intro, exhibit.invitation, owner=exhibit.tool)
            contexts[curiosity.href(slug)].append(exhibit.tool)
    for card in read(data / "visual-gallery.json", {}).get("cards", []):
        add(card["href"], card["title"], card["project"], card["action"], card["description"], kind="gallery")
    for path, title in (("places", "PlaceFile"), ("sources", "SourceWatch"), ("about", "About CoolCode"), ("facts", "Facts and quizzes"),
                        ("facts/questions", "Questions worth asking"), ("facts/try", "Curiosity Cabinet"), ("connections", "Connections"),
                        ("field-notes", "Field Notes"), ("ask", "Ask the Record"),
                        ("topics/how-canada-works", "How Canada Works"),
                        ("topics/interactive-canada", "Interactive Canada"), ("results", "Common questions")):
        if (stage / path / "index.html").is_file():
            aliases = {"places": ["place file", "look up a place", "community profile", "city census"],
                       "sources": ["source watch", "collection status", "data freshness", "source dates"]}
            add("/" + path + "/", title, "CoolCode", aliases=aliases.get(path, ()), kind=section_kind(path + "/"))
            if path == "about":
                add("/about/#counting", "What counts as a CoolCode pageview?", "About CoolCode",
                    aliases=["what counts as a pageview", "page views", "visitor statistics"], kind="site")

    if (stage / "feed/index.html").is_file():
        add("/feed/", "The Feed", "CoolCode", "Scroll through the whole site",
            aliases=["endless scroll", "site feed", "random tools", "surprise me", "charts facts news APOD"], kind="site")

    if (stage / "news/index.html").is_file():
        add("/news/", "Site News and Field Notes", "CoolCode",
            "Search announcements, new tools and stories, or subscribe to RSS feeds.",
            aliases=["what’s new", "site news", "RSS feeds", "latest releases", "new tools"], kind="site")

    # Keep the former example headings searchable. A featured activity has
    # one canonical result even when it is also a gallery image and a task.
    if (stage / "explore/index.html").is_file():
        add("/explore/", "Explore CoolCode", "CoolCode", "Pick a hands-on activity",
            aliases=["Experience", "Experiences", "Activities", "Activities inside tools", "Things to try"], kind="interactive")
        entries = experiences.read(root)
        trails = experiences.public_catalogue(entries)["trails"]
        if trails:
            add("/explore/#trails", "Browse CoolCode trails", "Explore CoolCode",
                "Choose a starting point or go straight to a stop.", aliases=["All trails"], kind="interactive")
        for trail in trails:
            add("/explore/#trail-" + trail["id"], trail["name"], "Trail · Explore CoolCode",
                str(len(trail["stops"])) + " stops", kind="interactive")
        for entry in entries:
            url, name, key = entry["href"], entry["name"], entry["parent"]
            # Distinguish a playable or hands-on destination from the many
            # ordinary records that share its parent's name in the finder.
            kind = experiences.KINDS[entry["kind"]]
            label = "Experience · " + names.get(key, kind)
            add(url, name, label, entry["intro"], aliases=entry["aliases"], tags=[kind], kind="interactive", owner=key)
            row = pages[url]
            row[1:3] = [name, label]
            row[6] = "interactive"
    for row in pages.values():
        href, title, group, aliases, tags, details = row[:6]
        row[3] = list(dict.fromkeys(x for x in aliases if x and x != title))
        seen = FILLER.union(words(" ".join([title, group, *row[3]])))
        for i, values in ((4, tags), (5, details)):
            tokens = dict.fromkeys(words(" ".join(values)))
            row[i] = " ".join(w for w in tokens if w not in seen)
            seen.update(tokens)
        while not row[-1]:
            row.pop()
    output = stage / "assets/tool-finder.json"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(list(pages.values()), ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    reviewed = tool_paths.links(root, tools, connections.handoffs(root, tools))
    return names, suggestions(browser, contexts, reviewed)
