"""V2-only reading trails. Edit TRAILS and SHELF with reviewed facts/data IDs.

A stop supplies its invitation here. The build gets all figures, destinations
and evidence links from the same reviewed edition as the public facts pages.
"""
from hashlib import sha256
from html import escape as esc
import json
from urllib.parse import urlsplit

from fact_pages import read_collections


TRAILS = [
    ("halifax", "Around Halifax", "From the harbour to a dial-up modem", [
        ("lights-atl327-range", "Look for a light on the harbour",
         "Start on the water. A light’s nominal range tells you how far its signal is rated to reach under standard conditions."),
        ("lakes-chocolate-august", "Go ten metres below Chocolate Lake",
         "Head inland. Two summer swims might have felt much the same until you went deeper."),
        ("fungi-halifax-september", "Look down on the walk home",
         "The woods have surprises too. A busy day for mushroom spotters can leave an enormous mark on the calendar."),
        ("internet-opening-gap", "Dial back to 1994",
         "Today you can share a local sighting online in seconds. When could Halifax first log on to its own community network?"),
    ]),
    ("travel", "Getting around Canada", "From a lost letter to the evening bus", [
        ("postmarks-springfields", "Where would you send this letter?",
         "Imagine sorting the mail in 1874. Someone has written only “Springfield, Canada” on the envelope."),
        ("locks-closest-stations", "Trade the mailbag for a boat",
         "Travel through Peterborough by water and you barely have time to settle in between two locks."),
        ("winterroads-wekweeti-spring", "Catch a road before it disappears",
         "In the Northwest Territories, even a perfect address won’t tell you when you can drive there."),
        ("buses-555-flip", "Find the quieter ride",
         "Finish in Metro Vancouver. On Route 555, the busy direction flips between the morning and afternoon peaks."),
    ]),
    ("day", "How long is a day?", "From a flash in the sky to a very short year", [
        ("fireballs-eight-minutes", "Start a stopwatch",
         "Two flashes appear in NASA’s catalogue on the same date. You could fit the gap between them into a coffee break."),
        ("quakes-whitehorse-day", "Watch a single date fill up",
         "Now look at the ground. A decade of earthquake records around Whitehorse has one extraordinarily busy day."),
        ("sunlight-langley", "Save some July sunshine",
         "How many December days would it take to collect one July day’s solar energy in Langley?"),
        ("space-catalogue-shortest-orbital-period", "Celebrate another new year before supper",
         "Leave Earth’s calendar behind. Multiply the shortest orbital period below by 24 and a whole year comes to just over four hours."),
    ]),
]

SHELF = [
    ("names-emma-emily", "Two baby names tied for first. Then what?"),
    ("music-anka", "How many different Paul Anka titles fill over two thousand rows?"),
    ("fungi-winnipeg-january", "More Winnipeg mushroom sightings in January or July?"),
    ("elections-same-count", "Can two MPs win with exactly the same vote count?"),
    ("herring-qualicum-march", "How reliably do Qualicum Beach herring keep to a calendar?"),
    ("museums-all-nine", "Which institution turned up in every museum survey subject?"),
]


def links(row):
    return (f'<p class="proof"><a class="record" href="{esc(row["record"])}">'
            f'Open {esc(row["tool"])}</a> <a class="evidence" href="{esc(row["proof"])}">'
            'Figures and original source</a></p>')


def write(stage, root):
    folder = stage / "v2/detours"
    folder.mkdir(parents=True, exist_ok=True)
    tools = {row["id"]: row["title"] for row in json.loads((root / "data/tools.json").read_text())}
    bank = {}
    for rows in read_collections(root).values():
        for row in rows:
            record = row["record"]
            tool = tools[urlsplit(record).path.split("/")[1]]
            bank[row["id"]] = dict(topic=row["topic"], fact=row["fact"], tool=tool,
                                   record=record, proof=row["permalink"])

    def stop(number, total, key, title, lead):
        row = bank[key]
        return f'''<li class="stop"><p class="label">Stop {number} of {total} · {esc(row["topic"])}</p>
          <h3 tabindex="-1">{esc(title)}</h3><p>{esc(lead)}</p>
          <p class="finding">{esc(row["fact"])}</p>{links(row)}</li>'''

    routes, jumps = [], []
    for slug, name, intro, stops in TRAILS:
        if len({bank[key]["tool"] for key, *_ in stops}) != len(stops):
            raise ValueError(f"Pick a different tool for each stop on {slug}")
        jumps.append(f'<a href="#{slug}">{esc(name)}</a>')
        listing = "".join(stop(i, len(stops), *item) for i, item in enumerate(stops, 1))
        routes.append(f'''<section class="route" id="{slug}" aria-labelledby="{slug}-title">
          <div class="cover"><svg aria-hidden="true" viewBox="0 0 300 118"><use href="#art-{slug}"/></svg>
          <div><h2 id="{slug}-title">{esc(name)}</h2><p>{esc(intro)}</p></div></div>
          <div class="journey"><ol>{listing}</ol><div class="stepper" hidden>
          <button class="back" type="button">Previous</button>
          <button class="next" type="button">Next stop →</button></div></div></section>''')
    curios = []
    for key, question in SHELF:
        row = bank[key]
        curios.append(f'''<article class="oddity"><p class="label">{esc(row["topic"])}</p>
          <h3>{esc(question)}</h3><div id="answer-{key}" class="answer">
          <p>{esc(row["fact"])}</p>{links(row)}</div></article>''')
    first = bank["quakes-langley-depth"]
    template = (root / "templates/personal-detours.html").read_text()
    # Fetch the wider choice only when the visitor asks for a surprise.
    data = json.dumps(list(bank.values()), separators=(",", ":"), ensure_ascii=False)
    filename = f'draw.{sha256(data.encode()).hexdigest()[:12]}.json'
    (folder / filename).write_text(data, encoding="utf-8")
    for suffix in ("css", "js"):
        (folder / f"detours.{suffix}").write_bytes((root / f"templates/personal-detours.{suffix}").read_bytes())
    for key, value in dict(JUMPS="".join(jumps), ROUTES="".join(routes), SHELF="".join(curios),
                           FIRST=f'<p class="label">{esc(first["topic"])}</p><p class="finding">{esc(first["fact"])}</p>{links(first)}',
                           DRAW=filename, COUNT=str(len(bank))).items():
        template = template.replace("{{" + key + "}}", value)
    (folder / "index.html").write_text(template, encoding="utf-8")
