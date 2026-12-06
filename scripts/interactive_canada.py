"""One set of playable tools for the public collection and the V2 visual picker."""
from html import escape
import json
from hashlib import sha256

ROUTE = "/topics/interactive-canada/"
ORIGIN = "https://coolcode.ca"
# Visual ID, project ID, picker label, question, instructions, card title and source note.
ASTRONOMY = (
    ("starwheel", "skygeometry", "Turn the night sky", "When does Orion", "cross your sky?",
     "Turn an overhead star map to follow the Orion Nebula through the night. Switch Canadian cities to compare the sky at the same instant.",
     "Turn the night sky", "The map shows calculated positions above a level horizon. Clouds, buildings and bright lights can hide stars."),
    ("transitlab", "planetpapers", "Catch a planet", "Can a dip in starlight", "give away a planet?",
     "Drag a planet across a star and watch the simulated brightness dip. Make the star bigger and try to spot the same planet again.",
     "Catch a planet", "The model uses a published planet radius and a star size you choose."),
)
SKY_LINKS = (f'<p>Find a target in <a href="{ORIGIN}/skyarchive/">Sky Archive Explorer</a> '
             f'or plan a night out with <a href="{ORIGIN}/nightfinder/">Nightfinder</a>.</p>')

PLAYS = ASTRONOMY + (
    ("dialup", "slowweb", "Dial-up simulator", "Remember waiting", "for a picture?",
     "Pick a modem speed and watch a Halifax postcard arrive. Switch to fibre to see how much of the wait disappears.",
     "Dial into the old web", "The simulator uses file sizes and the line speed you select. A real connection can take longer."),
    ("checkout", "priceatlas", "Grocery checkout", "What would this basket", "cost elsewhere?",
     "Drag an item over the scanner or tap it. Change the place or month and compare receipts for the same groceries.",
     "Run the grocery checkout", "Statistics Canada publishes average retail prices. An individual shop can charge a different amount."),
    ("radio", "atlanticdial", "Atlantic radio", "What’s on the air", "back east?",
     "Turn the dial from Cape Breton to Labrador. Find a station’s next listed show and open its player.",
     "Tune an Atlantic radio", "The dial is a station selector. Listening options depend on the broadcaster."),
    ("anycast", "anycastcompass", "DNS journeys", "One internet address.", "Which city answers?",
     "K-root helps computers look up domain names. Its DNS servers around the world share an address. Compare two Canadian networks. Even neighbours can get replies from different cities.",
     "Replay a DNS query", "The map replays recorded replies. Each line joins an estimated starting region to the answering city. The actual cable route can differ."),
    ("transfer", "transferwindow", "Catch the connection", "Can you still make", "your connection?",
     "Ride the 555 double-decker to a Metro Vancouver transfer. Delay the bus or shorten your walk. Can you still catch the next departure?",
     "Catch the 555 connection", "TransLink supplies the timetable. The bus illustration, delay and walking time are examples."),
    ("skyline", "sightlines", "Build a skyscraper", "How tall is too tall", "for this view?",
     "Raise a tower in front of a Canadian landmark. See when it blocks the view. Curious about the height limit? Open the trigonometry lesson to try the calculation.",
     "Build a skyscraper", "The skyline is an illustration. Use the municipal maps in Sightlines to explore actual protected views."),
)
PLAY_LABELS = {tool: title for _, tool, title, *_ in PLAYS}
EXHIBITS = tuple((slug, title, lead, accent, intro)
                 for slug, _, title, lead, accent, intro, *_ in PLAYS)


SOURCES = {
    "skygeometry": ("IAU star names", "https://www.iau.org/public/themes/naming_stars/"),
    "planetpapers": ("NASA Exoplanet Archive", "https://exoplanetarchive.ipac.caltech.edu/"),
    "slowweb": ("How Slow Web calculates transfer times", "https://github.com/jsdyer/slowweb#readme"),
    "priceatlas": ("Statistics Canada retail prices", "https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=1810024501"),
    "atlanticdial": ("Seaside FM", "https://www.seasidefm.com/"),
    "anycastcompass": ("RIPE NCC on K-root", "https://www.ripe.net/analyse/dns/k-root/"),
    "transferwindow": ("TransLink schedules", "https://www.translink.ca/about-us/doing-business-with-translink/app-developer-resources/gtfs/gtfs-data"),
    "sightlines": ("Vancouver’s public views", "https://vancouver.ca/home-property-development/protecting-public-views.aspx"),
}


def panels():
    return '\n'.join(f'''<section id="dd-{slug}" role="tabpanel" aria-labelledby="dd-tab-{slug}" hidden>
  <div class="play-window" data-play="/{tool}/?embed=1#play" data-title="{escape(title)}"></div>
  <section class="dd-proof" aria-label="About this activity">
    <h3><a href="{ORIGIN}/{tool}/#play">Open {escape(title)} full size ↗</a></h3>
    <p>{escape(note)} <a href="{SOURCES[tool][1]}">{escape(SOURCES[tool][0])}</a></p>
    {SKY_LINKS if slug == "starwheel" else ""}
    {'<p><a href="/sightlines/#trig">Try the trigonometry lesson →</a></p>' if slug == "skyline" else ""}
    <a href="{ROUTE}">Play more in Interactive Canada →</a>
  </section>
</section>''' for slug, tool, title, *_, note in PLAYS)


def build(stage, root, tools):
    out = stage / ROUTE.strip("/")
    out.mkdir(parents=True, exist_ok=True)
    by_id = {t["id"]: t for t in tools if t["access"] == "browser"}
    sky_cards, cards, items = [], [], []
    sky_slugs = {row[0] for row in ASTRONOMY}
    for index, (slug, tool, _, lead, accent, intro, title, note) in enumerate(PLAYS, 1):
        url = by_id[tool]["url"] + "#play"
        image = f"/assets/visual-data-tools/play-{slug}.webp"
        if not (stage / image.lstrip("/")).is_file():
            raise ValueError("Missing activity preview " + image)
        items.append(dict({"@type":"ListItem"}, position=index, name=title, url=ORIGIN+url, image=ORIGIN+image))
        group = sky_cards if slug in sky_slugs else cards
        group.append(f'''<article><a href="{url}" aria-labelledby="{slug}-title {slug}-play">
          <img src="{image}" alt="" width="720" height="450" loading="{'eager' if slug in sky_slugs else 'lazy'}">
          <div><small>{escape(by_id[tool]["title"])}</small>
          <h3 id="{slug}-title">{escape(title)}</h3><p>{escape(intro)}</p></div>
          <span class="play" id="{slug}-play">Play <span aria-hidden="true">→</span></span>
        </a></article>''')
    # Reuse the actual exchange controls and source dates without exposing preview URLs.
    panel = (root/"templates/v2-patchbay.html").read_text()
    panel = panel.replace('role="tabpanel" aria-labelledby="dd-tab-patchbay" hidden', 'aria-labelledby="exchange-title"', 1)
    page = (root/"templates/interactive-canada.html").read_text()
    for name in ("desk.css", "patchbay.css", "patchbay.js"):
        data = (root/"v2/assets"/name).read_bytes()
        filename = sha256(data).hexdigest()[:12] + "-" + name
        (out/filename).write_bytes(data)
        page = page.replace("{{"+name+"}}", filename)
    schema = {"@context":"https://schema.org", "@type":"CollectionPage", "name":"Interactive Canada",
              "url":ORIGIN+ROUTE, "inLanguage":"en-CA",
              "mainEntity":{"@type":"ItemList", "numberOfItems":len(items), "itemListElement":items}}
    sources = " · ".join(f'<a href="{SOURCES[tool][1]}">{escape(SOURCES[tool][0])}</a>'
                         for _, tool, *_ in ASTRONOMY)
    page = page.replace("{{SKY_CARDS}}", "\n".join(sky_cards)).replace("{{SKY_LINKS}}", SKY_LINKS)
    page = page.replace("{{SKY_SOURCES}}", sources)
    page = page.replace("{{CARDS}}", "\n".join(cards)).replace("{{PATCHBAY}}", panel)
    (out/"index.html").write_text(page.replace("{{SCHEMA}}", json.dumps(schema).replace("<",r"\u003c")), encoding="utf-8")
