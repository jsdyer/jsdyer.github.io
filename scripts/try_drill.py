"""A depth-matching challenge with a permanent paper trail for all six samples."""
from html import escape
import json
from urllib.parse import urlencode


def record(card):
    left, right = card["tags"]
    query = urlencode(dict(left="BC-"+left, right="NS-"+right, units="ft", depth=card["start"]))
    return escape("https://coolcode.ca/welllayers/?"+query+"#depth-probe")


def source(tag, well):
    if well["province"] == "BC":
        return "https://apps.nrs.gov.bc.ca/gwells/well/"+tag
    return "https://novascotia.ca/nse/groundwater/welldatabase.asp"


def skyline():
    return '''<svg class="dr-sky" viewBox="0 0 480 80" aria-hidden="true">
    <defs><g id="dr-mast">
      <path fill="#a14d31" d="M-14 79 -4 8H4L14 79Z"/>
      <path stroke="#ffcd69" stroke-width="2.5" fill="none" d="M-12 76 9 55 -7 37 5 20 -4 11 M12 76 -9 55 7 37 -5 20 4 11"/>
      <path fill="#223d44" d="M-8 5H8V11H-8Z M-23 73H23V80H-23Z M12 73V58H39V73"/>
      <path fill="#f9b847" d="M15 61H35V67H15Z"/>
    </g>
    <g id="dr-pine" fill="#254a49"><path d="M0 0 -9 23 -5 22 -12 35 -3 34 -3 42H3V34L12 35 5 22 9 23Z"/></g></defs>
    <path fill="#aeDbd9" d="M0 0H480V80H0Z"/><circle fill="#fff2ad" cx="216" cy="32" r="23"/>
    <path fill="#7aafaa" d="M0 24 20 32 45 15 100 59 153 30 224 68 299 44 335 57 423 12 480 45V80H0Z"/>
    <path fill="#4d7971" d="M0 56Q49 33 96 59T244 53T356 60T480 43V80H0Z"/>
    <use href="#dr-pine" x="27" y="36"/><use href="#dr-pine" x="44" y="49"/><use href="#dr-pine" x="179" y="53"/>
    <use href="#dr-pine" x="304" y="49"/><use href="#dr-pine" x="449" y="39"/><use href="#dr-pine" x="467" y="48"/>
    <path fill="#314747" d="M0 74Q100 68 240 74T480 71V80H0Z"/>
    <use href="#dr-mast" x="100"/><use href="#dr-mast" x="380"/></svg>'''


def render(root):
    data = json.loads((root / "facts/experiences/drill.json").read_text(encoding="utf-8"))
    payload = json.dumps(data).replace("<", r"\u003c")
    rows = []
    for i, card in enumerate(data["cards"], 1):
        samples = []
        for tag in card["tags"]:
            well = data["wells"][tag]
            (a, b, name), = [row for row in well["layers"] if row[0] <= card["start"] < row[1]]
            samples.append(f'<li><a href="{source(tag, well)}">{escape(well["place"])}, {well["province"]} · {tag}</a> — {escape(name)} ({a}–{b} ft)</li>')
        rows.append(f'''<li><a href="{record(card)}">Card {i} · compare at {card["start"]} ft in Well Layers</a>
        <ul>{"".join(samples)}</ul>Matching whole feet run from {card["start"]} through {card["end"]-1}.</li>''')
    tracks = '<div class="dr-track"><div class="dr-core"></div><div class="dr-bit"></div></div>'
    ticks = ''.join(f'<span style="top:{n}%">{n}</span>' for n in range(0,101,20))
    return f'''<section class="dr" aria-label="Virtual drill">
    <script type="application/json" id="dr-logs">{payload}</script>
    <div class="dr-game" hidden>
      <div class="dr-ticket">
        <h2 id="dr-number">Sample card</h2>
        <div class="dr-pair" id="dr-wanted"></div>
      </div>
      <div class="dr-bench">
        {skyline()}
        <div class="dr-ground" aria-hidden="true">{tracks}<div class="dr-ruler">{ticks}</div>{tracks}</div>
        <div class="dr-pair" id="dr-now"></div>
      </div>
      <div class="dr-controls">
        <div class="dr-label"><label for="dr-depth">Below ground</label><output for="dr-depth" id="dr-read"></output></div>
        <div class="dr-lever">
          <button id="dr-less" aria-label="Raise one foot">−</button>
          <input id="dr-depth" type="range" min="0" max="{data['limit']-1}" step="1" value="0">
          <button id="dr-more" aria-label="Lower one foot">+</button>
        </div>
        <p id="dr-message" role="status"></p>
        <div class="dr-actions"><button id="dr-collect">Take sample</button><button id="dr-hint">Hint</button></div>
        <a id="dr-check" href="/welllayers/">Check these logs</a>
      </div>
      <div class="dr-tray">
        <strong id="dr-count"></strong>
        <div id="dr-slots" role="group" aria-label="Choose a sample card"></div>
        <button id="dr-reset">Start over</button>
      </div>
    </div>
    <details class="dr-paper">
      <summary>See the answers and check each log</summary>
      <p>On card 1 the Langley log lists till from 28 to 45 ft. Upper Tantallon records a band of red granite from 30 to 36 ft. They overlap from 30 ft up to, but excluding, 36 ft. Try 32 ft (9.75 m).</p>
      <ol>{"".join(rows)}</ol>
    </details>
    <div class="dr-notes">
      <h3>Reading a slice of ground</h3>
      <p>Each well starts at its own ground surface. The first 100 ft (30.48 m) are drawn to the same scale. Each new layer includes its top and excludes its bottom. The drills move in whole feet, so the last stop is 99 ft. Textures illustrate the descriptions. The layers between the wells are unknown.</p>
      <p>These six selected records come from <a href="/welllayers/">Well Layers</a>. The <a href="{escape(data['source'])}">saved logs from {escape(data['captured'])}</a> preserve the provincial well numbers. In the <a href="https://novascotia.ca/nse/groundwater/welldatabase.asp">Nova Scotia Well Logs Database</a>, use the 2020 edition and search the well number to check the stratigraphy.</p>
      <p>Contains information licensed under the <a href="https://www2.gov.bc.ca/gov/content/data/open-data/open-government-licence-bc">Open Government Licence – British Columbia</a>.</p>
    </div></section>'''
