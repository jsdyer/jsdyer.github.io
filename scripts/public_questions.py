"""Reviewed explainers shared by the question index, tool prompts and site finder."""
from html import escape as h
import json
import re
from urllib.parse import urljoin, urlsplit

BASE = "/facts/questions/"
TOPICS = {
    "Immigration and citizenship": "lmia",
    "Costs, education and careers": "nunavut-basket tuition research-awards fees-and-thresholds rental-inflation importers export-markets msb schools product-origins",
    "Internet and infrastructure": "vancouver-web broadband early-internet early-web exchanges fediverse internet-paths linux-images npm-releases power route-history storm-internet locks",
    "Space, weather and the ground": "marine-midnight four-stars eclipse-hour felt fire-perimeters fireballs flybys forecast gravitational-waves impact-structures orion snow sunlight",
    "Maps and movement": "nova-scotia-ferries travel-records airports aviation-reports border-waits bridges buses flight-decisions harbour lightkeepers postmarks road-reports toronto-maps transit-timing winterroads wrecks",
    "How statistics work": "public-snapshots ages canada-ca homepage-requests virus-peaks",
    "Nature and local history": "heritage-photos beach-stations fountains fungi grain herring lakes langley museums names parks publicart salmon species-ranges",
}
GROUPS = {slug: group for group, slugs in TOPICS.items() for slug in slugs.split()}
MODELS = {
    "grocery": ("What if more people buy on sale?", [
        ("Regular price ($)", 6), ("Packages at regular price", 2),
        ("Sale price ($)", 4), ("Packages on sale", 8)],
        "Try swapping the quantities while keeping both prices fixed. This example uses one identical package throughout. The published averages combine many eligible products."),
    "peering": ("What would the two routes cost each month?", [
        ("Canadian port and local connections ($)", 500), ("Transport to the Canadian exchange ($)", 250),
        ("US port and local connections ($)", 250), ("Transport to the US exchange ($)", 650)],
        "Illustrative quotes in Canadian dollars for the same capacity and reach. Include the fixed charges for each option. Change the transport costs to see the cheaper route switch. Real routes can also differ in traffic commitments, latency and redundancy."),
    "tuition": ("Compare two annual tuition quotes", [
        ("Domestic tuition ($)", 8021), ("International tuition ($)", 42062), ("Years", 4)],
        "Starting values are the preliminary 2026/27 Canadian undergraduate averages in Canadian dollars. Replace both figures with quotes for the same program and year. This holds rates constant and leaves out aid, living costs and other fees."),
    "imports": ("What would the order cost at your door?", [
        ("Goods and assumed value for duty (C$)", 100), ("Duty rate (%)", 0), ("Illustrative sales tax (%)", 13),
        ("Shipping (C$)", 0), ("Carrier charges including their tax (C$)", 9.95)],
        "Illustration only. This assumes ordinary goods, duty on the entered value and one tax on value plus duty. Shipping and carrier charges are added separately. Actual valuation, exemptions, surtaxes, excise and provincial tax rules can change the bill."),
    "tide": ("How far above the prediction was the water?", [
        ("Predicted level (m)", 1.6), ("Measured level (m)", 1.9)],
        "Use the same station, time and vertical reference for both heights. These starting values are illustrative. Do not use this for navigation."),
    "voltage": ("Why raise the voltage for a long trip?", [
        ("Starting voltage (kV)", 10), ("Higher or lower voltage (kV)", 100)],
        "A simplified comparison at constant delivered power, power factor and wire resistance. Current varies inversely with voltage. Resistive heat varies with current squared. Other losses and equipment limits are outside this example."),
    "bus": ("Can the sighting be early and the prediction late?", [
        ("First sighting relative to timetable (seconds)", -372), ("Prediction relative to timetable (seconds)", 52)],
        "Zero is the scheduled time. Enter negative seconds for early and positive seconds for late. The starting values reproduce a Bridge Terminal example. The sighting is a nearby position report."),
}


def load(root, tools):
    path = root / "facts/answers.json"
    if not path.exists():
        return []
    rows = json.loads(path.read_text())
    names = {t["id"]: t.get("brand_name", t["title"]) for t in tools if t["access"] == "browser"}
    seen = set()
    for r in rows:
        slug = r["slug"]
        if (not re.fullmatch('[a-z0-9]+(-[a-z0-9]+)*', slug) or slug in seen
                or not r.get("reviewed") or not r["title"].endswith("?") or not r["tools"] or not r["sources"]
                or len(r["answer"]) < 2 or not all(x.strip() for x in r["answer"])
                or any(k not in names for k in r["tools"]) or not r["group"]
                or ("model" in r and r["model"] not in MODELS)):
            raise ValueError(f"Check question {slug}")
        for label, url in r["sources"]:
            if not label or urlsplit(url).scheme != "https" or not urlsplit(url).hostname:
                raise ValueError(f"Check source for {slug}")
        for label, url in r.get("explore", []):
            if not label or not url.startswith("/") or urlsplit(url).netloc or url.split("/")[1] not in names:
                raise ValueError(f"Check tool link for {slug}")
        seen.add(slug)
        r["names"] = [names[k] for k in r["tools"]]
        r["href"] = BASE + slug + "/"
    return rows


# Match tool examples to the same subjects used for explanations and facts.
TOOL_SUBJECTS = {
    "Costs, education and careers": "researchgrants registrationcheck maplelabel trademarktrail carehomeatlas sunshineledger researchledger businessbench tuitiontrail",
    "Immigration and citizenship": "lmiatrail",
    "Internet and infrastructure": "ghostlinks distropilot openseed fedifootprint packagepulse routearchaeologist atlas-canada govtrackercensus exploitgraveyard malwarelineage tariffxray gearautopsy gridpulse canadaanalytics lastmilepercentile dnslens drivecohort spectrum-explorer protocol-cabinet composediff onionpulse telecompulse",
    "Space, weather and the ground": "cratershelf quakeecho satpasses weatherarchive planetpapers nightfinder flightweather radonregions",
    "Maps and movement": "pipepulse depotfinder terminalpulse borderpulse sameflight bridgeledger lastrefill dockdiary roadpulse trailglass strangeskies",
    "How statistics work": "respiratoryseasons violationsheet archive-shelf",
    "Nature and local history": "forgottenplaces beachsheet pollutantledger saraatlas spillledger toxic-ground salmonlines campcalendar shopfrontdiary headlinevault halifaxtimelens",
}


def explorations(root, tools):
    path = root / "data/preview-questions.json"
    if not path.exists():
        return []
    by_id = {t["id"]: t for t in tools}
    subjects = {key: group for group, keys in TOOL_SUBJECTS.items() for key in keys.split()}
    rows = []
    seen = set()
    for key, route, title in json.loads(path.read_text()):
        tool = by_id[key]
        paths = {item["path"] for item in tool.get("use_cases", [])}
        if tool.get("result_directory"):
            paths.add(tool["result_directory"]["path"])
        if route not in paths or not title.strip() or title.casefold() in seen:
            raise ValueError(f"Check featured question for {key}: {route}")
        seen.add(title.casefold())
        rows.append(dict(owner=key, name=tool.get("brand_name", tool["title"]),
                         title=title, href=urljoin(tool["url"], route),
                         group=subjects.get(key, "Everyday records")))
    return rows


def exploration_card(row):
    return f'''<a class="reader-question tool-question" href="{h(row['href'])}" data-fact-card
        data-group="{h(row['group'])}" data-terms="{h(row['group']+' '+row['owner'])}">
        <span class="reader-label"><span class="finder-preview" aria-hidden="true" data-finder-kind="record"
          data-finder-tool="{h(row['owner'])}"></span>{h(row['name'])}</span>
        <span>{h(row['title'])} <small class="tool-label">Open tool →</small></span></a>'''


def link(url, label):
    return f'<a href="{h(url)}">{h(label)}</a>'


def card(r):
    terms = " ".join([r['group'], *r["names"], *r["tools"], *r.get("aliases", []), *r["answer"]])
    action = "Try the numbers and see sources" if r.get("model") else "Read the full answer and sources"
    badge = '<small class="try-label">Try the numbers</small>' if r.get('model') else ''
    return f'''<details class="reader-question" data-fact-card data-group="{h(r['group'])}" data-terms="{h(terms)}">
      <summary><span class="reader-label"><span class="finder-preview" aria-hidden="true" data-finder-kind="fact"
        data-finder-tool="{h(r['tools'][0])}"></span>{h(r['names'][0])}</span><span>{h(r['title'])} {badge}</span></summary>
      <p>{h(r['answer'][0])}</p><p>{link(r['href'], action)} · {link('/'+r['tools'][0]+'/', 'Explore '+r['names'][0])}</p></details>'''


def model(key):
    title, fields, note = MODELS[key]
    inputs = []
    for i, (label, value) in enumerate(fields):
        minimum = -100000 if key in ('bus', 'tide') else 1 if key == 'tuition' and i == 2 else 0.01 if key == 'voltage' else 0
        step = '1' if key == 'bus' or (key == 'grocery' and i % 2) or (key == 'tuition' and i == 2) else 'any'
        maximum = 20 if key == "tuition" and i == 2 else 100000000
        inputs.append(f'<label>{h(label)}<input type="number" required min="{minimum}" max="{maximum}" step="{step}" value="{value}"></label>')
    return f'''<form class="answer-model" data-model="{key}" hidden>
      <h2>{h(title)}</h2><p>{h(note)}</p><div class="model-fields">{"".join(inputs)}</div>
      <output aria-live="polite"></output><button type="reset">Restore example</button></form>'''


def page(r, rows):
    peers = sorted((x for x in rows if x != r and (x['group'] == r['group'] or set(x['tools']) & set(r['tools']))),
                   key=lambda x: not bool(set(x['tools']) & set(r['tools'])))[:3]
    related = ''.join('<li>'+link(x['href'], x['title'])+'</li>' for x in peers)
    tools = ''.join('<li>'+link('/'+k+'/', name)+'</li>' for k, name in zip(r['tools'], r['names']))
    tools = "".join("<li>"+link(url, label)+"</li>" for label, url in r.get("explore", [])) + tools
    sources = ''.join('<li>'+link(url, label)+'</li>' for label, url in r['sources'])
    paragraphs = ''.join('<p>'+h(p)+'</p>' for p in r['answer'][1:])
    return f'''<article class="answer-page"><header class="page-head"><div class="wrap">
      <a href="{BASE}">← Questions worth asking</a><p>{h(r['group'])}</p>
      <h1>{h(r['title'])}</h1></div></header><div class="wrap answer-body">
      <div><p class="answer-lead">{h(r['answer'][0])}</p>{paragraphs}
      {model(r['model']) if r.get('model') else ''}
      <h2>Check the sources</h2><p class="edition">Reviewed {h(r['reviewed'])}</p><ul>{sources}</ul></div>
      <aside><h2>Explore on CoolCode</h2><ul>{tools}</ul>
      {'<h2>Related questions</h2><ul>'+related+'</ul>' if related else ''}
      <a href="{BASE}">Browse all questions →</a></aside></div></article>'''
