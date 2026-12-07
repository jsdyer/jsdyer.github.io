"""One set of playable tools for the public collection and the V2 visual picker."""
from html import escape
import json
from hashlib import sha256

ROUTE = "/topics/interactive-canada/"
ORIGIN = "https://coolcode.ca"
# Visual ID, project ID, picker label, question, instructions, card title and source note.
ASTRONOMY = (
    ("starwheel", "skygeometry", "Turn the night sky", "When does Orion", "cross your sky?",
     "Turn an overhead star map and follow Orion. The teal part of the slider shows when your target is above the horizon in darkness. Switch cities to compare the same instant.",
     "Turn the night sky", "The map shows calculated positions above a level horizon. Clouds, buildings and bright lights can hide stars."),
    ("transitlab", "planetpapers", "Catch a planet", "How can you find", "a distant planet?",
     "Try five discovery methods. Drag a planet across a star, track a shift in the star’s spectrum or watch the star wobble. Cut the glare in a telescope image or find a hidden companion from the timing of another planet’s crossings.",
     "Catch a planet", "The transit and stellar motion views use models. Direct imaging and transit timing use published observations."),
)
SKY_LINKS = (f'<p>Find a target in <a href="{ORIGIN}/skyarchive/">Sky Archive Explorer</a> '
             f'or plan a night out with <a href="{ORIGIN}/nightfinder/">Nightfinder</a>.</p>')

METHODS = (("velocity", "Read a spectrograph and watch a dark line shift (radial velocity)"),
           ("astrometry", "Watch the star wobble and trace its movement on a graph (astrometry)"),
           ("imaging", "Cut the glare to spot PDS 70 b in a telescope image (direct imaging)"),
           ("timing", "Find a second planet by timing Kepler-19 b’s crossings (transit timing)"))
OBSERVATION_CREDITS = {
    "play-imaging": ('Image by <a href="https://www.eso.org/public/images/eso1821a/">ESO/A. Müller et al.</a> '
                     '(<a href="https://creativecommons.org/licenses/by/4.0/">CC BY 4.0</a>). '
                     'Planet Papers adds simulated glare and a marker.'),
    "play-timing": 'Measurements from <a href="https://arxiv.org/pdf/1109.1561#page=48">Ballard et al. (2011), Table 2</a>.',
}
METHOD_LINKS = '<p>Try four more ways to find a planet</p>' + ''.join(
    f'<p><a href="{ORIGIN}/planetpapers/?method={key}#play">{label}</a></p>' for key, label in METHODS
) + ''.join(f'<p><small>{credit}</small></p>' for credit in OBSERVATION_CREDITS.values())

MANITOBA_LINK = (f'<p><a href="{ORIGIN}/anycastcompass/?example=manitoba#map-panel">'
                 'Compare 30 tests in Manitoba</a>. One device got Miami all 15 times. '
                 'The other got Amsterdam all 15 times. Both asked 193.0.14.129.</p>')

PLAYS = ASTRONOMY + (
    ("dialup", "slowweb", "Dial-up simulator", "Remember waiting", "for a picture?",
     "Pick an illustrated postcard from any province or territory. Watch it load over dial-up, then try the same page on fibre.",
     "Dial into the old web", "The simulator uses file sizes and the line speed you select. A real connection can take longer."),
    ("checkout", "priceatlas", "Grocery checkout", "What would this basket", "cost elsewhere?",
     "Scan six groceries with prices in every area. Switch shelves or browse the full list to try more products. The receipt compares items priced in both places.",
     "Run the grocery checkout", "Statistics Canada publishes average retail prices. An individual shop can charge a different amount."),
    ("radio", "atlanticdial", "Atlantic radio", "What’s on the air", "back east?",
     "Turn the dial from Cape Breton to Labrador. Find a station’s next listed show and open its player.",
     "Tune an Atlantic radio", "The dial is a station selector. Listening options depend on the broadcaster."),
    ("anycast", "anycastcompass", "DNS journeys", "One internet address.", "Which city answers?",
     "Follow the dotted line on the Canada map. Switch devices and watch the address stay fixed at 193.0.14.129. Does the same city answer?",
     "Replay a DNS query", "K-root servers share one address. The city comes from the server name in a recorded reply. The line on the map connects the two labels. The route is unknown."),
    ("transfer", "transferwindow", "Catch the connection", "Can you still make", "your connection?",
     "Ride the double-decker 555 to Carvolth and try to catch the single-deck 501. Add a delay or change your walking time to see when you miss it.",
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
    {MANITOBA_LINK if slug == "anycast" else ""}
    {SKY_LINKS if slug == "starwheel" else METHOD_LINKS if slug == "transitlab" else ""}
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
        source = "home-desk.css" if name == "desk.css" else name
        data = (root/"v2/assets"/source).read_bytes()
        filename = sha256(data).hexdigest()[:12] + "-" + name
        (out/filename).write_bytes(data)
        page = page.replace("{{"+name+"}}", filename)
    schema = {"@context":"https://schema.org", "@type":"CollectionPage", "name":"Interactive Canada",
              "url":ORIGIN+ROUTE, "inLanguage":"en-CA",
              "mainEntity":{"@type":"ItemList", "numberOfItems":len(items), "itemListElement":items}}
    sources = " · ".join(f'<a href="{SOURCES[tool][1]}">{escape(SOURCES[tool][0])}</a>'
                         for _, tool, *_ in ASTRONOMY)
    page = page.replace("{{SKY_CARDS}}", "\n".join(sky_cards)).replace("{{SKY_LINKS}}", METHOD_LINKS + SKY_LINKS)
    page = page.replace("{{MANITOBA_LINK}}", MANITOBA_LINK)
    page = page.replace("{{SKY_SOURCES}}", sources)
    page = page.replace("{{CARDS}}", "\n".join(cards)).replace("{{PATCHBAY}}", panel)
    (out/"index.html").write_text(page.replace("{{SCHEMA}}", json.dumps(schema).replace("<",r"\u003c")), encoding="utf-8")
