"""One set of playable tools for the public collection and the V2 visual picker."""
from html import escape
import json
from hashlib import sha256

ROUTE = "/topics/interactive-canada/"
ORIGIN = "https://coolcode.ca"
# Visual ID, project ID, picker label, question, instructions, card title and source note.
PLAYS = (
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
     "Pick a Canadian region and replay a query across the map. Try another region and see whether the same city answers.",
     "Replay a DNS query", "This replays recorded K-root replies. The lines connect estimated probe regions to answering cities and do not trace the cables."),
    ("transfer", "transferwindow", "Catch the connection", "Can you still make", "the next bus?",
     "Add a few minutes of delay to a Metro Vancouver transfer. Change your walking time and watch the connection slip away or hold.",
     "Catch the 555 connection", "The timetable comes from TransLink. The delay and the walk are adjustable examples."),
    ("skyline", "sightlines", "Build a skyscraper", "How tall is too tall", "for this view?",
     "Raise a tower in front of a Canadian landmark. See when it blocks the view, then explore the city’s protected sightlines.",
     "Build a skyscraper", "The skyline is an illustration. Use the municipal maps in Sightlines to explore actual protected views."),
)
PLAY_LABELS = {tool: title for _, tool, title, *_ in PLAYS}
EXHIBITS = tuple((slug, title, lead, accent, intro)
                 for slug, _, title, lead, accent, intro, *_ in PLAYS)


SOURCES = {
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
    <p>{escape(note)} <a href="{SOURCES[tool][1]}">{escape(SOURCES[tool][0])}</a></p><a href="{ROUTE}">Play more in Interactive Canada →</a>
  </section>
</section>''' for slug, tool, title, *_, note in PLAYS)


def build(stage, root, tools):
    out = stage / ROUTE.strip("/")
    out.mkdir(parents=True, exist_ok=True)
    by_id = {t["id"]: t for t in tools if t["access"] == "browser"}
    cards, items = [], []
    for index, (slug, tool, _, lead, accent, intro, title, note) in enumerate(PLAYS, 1):
        url = by_id[tool]["url"] + "#play"
        image = f"/assets/visual-data-tools/play-{slug}.webp"
        if not (stage / image.lstrip("/")).is_file():
            raise ValueError("Missing activity preview " + image)
        items.append(dict({"@type":"ListItem"}, position=index, name=title, url=ORIGIN+url, image=ORIGIN+image))
        cards.append(f'''<article><a href="{url}" aria-labelledby="{slug}-title {slug}-play">
          <img src="{image}" alt="" width="720" height="450" loading="{'eager' if index <= 3 else 'lazy'}">
          <div><small>{escape(by_id[tool]["title"])}</small>
          <h2 id="{slug}-title">{escape(title)}</h2><p>{escape(intro)}</p></div>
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
    page = page.replace("{{CARDS}}", "\n".join(cards)).replace("{{PATCHBAY}}", panel)
    (out/"index.html").write_text(page.replace("{{SCHEMA}}", json.dumps(schema).replace("<",r"\u003c")), encoding="utf-8")
