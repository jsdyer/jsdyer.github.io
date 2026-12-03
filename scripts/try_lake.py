"""A two-visit LakeWatchers story with an independently readable record at every depth."""
from datetime import date
from html import escape
import json
from urllib.parse import urlencode


def record(data, depth, metric="temperature"):
    first, second = data["dates"]
    return escape("https://coolcode.ca/lakeprofiles/?" + urlencode(dict(
        station=data["station"], first=first, second=second, metric=metric, depth=depth)))


def shore():
    return '''<svg class="lk-shore" viewBox="0 0 600 92" aria-hidden="true" preserveAspectRatio="none">
    <defs>
      <linearGradient id="lk-sky" x2="0" y2="1"><stop stop-color="#92d1e6"/><stop offset="1" stop-color="#ffdf9e"/></linearGradient>
      <path id="lk-pine" d="M0 0l-6 19 4-2-8 15 6-3-9 17h26L5 30l5 2-8-16 4 3Z"/>
      <g id="lk-grove"><use href="#lk-pine" transform="translate(10 12)"/><use href="#lk-pine" x="24"/><use href="#lk-pine" transform="translate(37 9)"/><use href="#lk-pine" transform="translate(52 17)"/></g>
    </defs>
    <path fill="url(#lk-sky)" d="M0 0H600V92H0Z"/>
    <circle fill="#fff6cb" cx="413" cy="40" r="22"/>
    <path fill="#699796" d="M0 36Q50 12 165 55T380 64T600 38V92H0Z"/>
    <path fill="#336966" d="M0 65Q150 30 265 70T600 50V92H0Z"/>
    <g fill="#123d43"><use href="#lk-grove" x="-15" y="19"/><use href="#lk-grove" x="42" y="35"/>
      <use href="#lk-grove" x="83" y="48"/><use href="#lk-grove" x="147" y="59"/>
      <use href="#lk-grove" x="452" y="55"/><use href="#lk-grove" x="510" y="41"/>
      <use href="#lk-grove" x="562" y="19"/>
      <path d="M0 52Q104 74 240 86H400Q520 80 600 54V92H0Z"/></g>
    <path fill="none" stroke="#1d4752" stroke-width="2" d="M273 26q7-2 12 5 5-8 13-7m11 16q4-1 8 3 3-5 8-5"/>
    <path fill="#c6faf1" d="M0 89H600V92H0Z"/></svg>'''


def render(root):
    data = json.loads((root / "facts/experiences/lake.json").read_text())
    rows = data["pairs"]
    by_depth = {r["depth"]: r for r in rows}
    a, b = [date.fromisoformat(day) for day in data["dates"]]
    labels = [day.strftime("%b ") + str(day.day) + ", " + str(day.year) for day in (a, b)]
    t, u = by_depth[0]["temperature"]
    deep_a, deep_b = by_depth[10]["temperature"]
    answer = f"{abs(deep_a-deep_b):.1f}"
    body = ""
    ticks = ""
    for i, row in enumerate(rows):
        depth = row["depth"]
        body += f'<tr data-depth="{depth}"><th scope="row">{depth}</th>'
        for metric in ("temperature", "oxygen"):
            left, right = row[metric]
            body += f'<td><a href="{record(data, depth, metric)}">{left:g}<span class="sr-only"> · check both readings at {depth} m in Lake Profiles</span></a></td><td>{right:g}</td>'
        body += "</tr>"
        y = 100 * depth / rows[-1]["depth"]
        label = f"{depth} m" if depth % 2 == 0 or i == len(rows)-1 else ""
        ticks += f'<span class="lk-tick" style="top:{y:.4f}%"><i></i><b>{label}</b><i></i></span>'
    years = [day.year for day in (a, b)]
    return f'''<section class="lk" aria-labelledby="lk-heading">
      <h2 id="lk-heading">Start at the surface</h2>
      <div class="lk-grid">
        <figure>
          <div class="lk-readings">
            <div>{labels[0]}<strong id="lk-a">{t:g} °C</strong></div>
            <div>{labels[1]}<strong id="lk-b">{u:g} °C</strong></div>
          </div>
          {shore()}
          <div class="lk-water" aria-hidden="true">
            <div class="lk-scale">{ticks}<span id="lk-line"></span></div>
          </div>
          <figcaption id="lk-caption">Surface samples · 0 m below the waterline</figcaption>
        </figure>
        <div class="lk-panel">
          <div id="lk-start">
            <p>The surface readings were only <strong>{abs(t-u):.1f} °C apart</strong>. Picture lowering two thermometers side by side, two years apart.</p>
            <div id="lk-predict" hidden>
              <label for="lake-guess">How far apart will they be at 10 metres?</label>
              <output for="lake-guess" id="lk-estimate">2.0 °C</output>
              <input id="lake-guess" type="range" min="0" max="20" step=".1" value="2">
              <div class="lk-ends"><span>Identical</span><span>20 °C apart</span></div>
              <button id="lake-reveal" type="button">Dive to 10 metres ↓</button>
              <button id="lk-skip" class="lk-plain" type="button">Skip the guess</button>
            </div>
            <noscript><p>How far apart do you think they were at 10 metres? Open the readings below for the answer.</p></noscript>
          </div>
          <div id="lk-explore" hidden>
            <h3 id="lake-result" tabindex="-1">At 10 m they were {answer} °C apart.</h3>
            <p id="lk-verdict"></p>
            <label for="lake-metric">Explore the two visits</label>
            <select id="lake-metric"><option value="temperature">Temperature (°C)</option><option value="oxygen">Dissolved oxygen (mg/L)</option></select>
            <label for="lake-depth" class="lk-level" id="lk-depth-label">Depth</label>
            <input id="lake-depth" type="range" min="0" max="{len(rows)-1}" step="1" value="0">
            <div class="lk-ends"><span>Surface</span><span>{rows[-1]['depth']} m down</span></div>
            <div class="lk-stops" aria-label="Jump to a reading" role="group">
              <button data-lk-jump="0">Surface</button><button data-lk-jump="7">7 m</button><button data-lk-jump="10">10 m</button>
            </div>
            <p id="lk-gap" role="status"></p>
          </div>
          <a id="lake-record" href="{record(data, 0)}">Check the surface in Lake Profiles</a>
          <button id="lake-reset" class="lk-plain" type="button" hidden>Start again</button>
        </div>
      </div>
      <details id="lk-evidence">
        <summary>See the answer and all {len(rows)} paired depths</summary>
        <p>At 10 m, the water measured {deep_a:g} °C in {years[0]} and {deep_b:g} °C in {years[1]}, a difference of {answer} °C. Look at the change from 5 to 7 m. In {years[1]} the water cooled from {by_depth[5]['temperature'][1]:g} to {by_depth[7]['temperature'][1]:g} °C. In {years[0]} it stayed above 23 °C at both depths.</p>
        <table>
          <caption>Each linked value opens the pair in Lake Profiles.</caption>
          <thead><tr><th rowspan="2" scope="col">Depth<br>(m)</th><th colspan="2" scope="colgroup">Water<br>(°C)</th><th colspan="2" scope="colgroup">Oxygen<br>(mg/L)</th></tr>
          <tr><th scope="col">{years[0]}</th><th scope="col">{years[1]}</th><th scope="col">{years[0]}</th><th scope="col">{years[1]}</th></tr></thead>
          <tbody>{body}</tbody>
        </table>
      </details>
      <div class="lk-notes">
        <h3>Where the readings come from</h3>
        <p>Halifax Regional Municipality’s LakeWatchers program sampled Chocolate Lake at station {escape(data["station"])} on {labels[0]} and {labels[1]}. These are two visits to one station. They cannot establish a long-term trend or explain what caused the difference.</p>
        <p>Only depths sampled on both visits appear here. Each gap is the larger reading minus the smaller. The shoreline is an illustration. The scale ends at the deepest shared sample, which may be above the lake bed.</p>
        <p><a href="{escape(data['source'])}">Halifax LakeWatchers source layer</a> · <a href="{escape(data['input'])}">Saved Lake Profiles data from {escape(data['retrieved'])}</a> · <a href="/facts/lakes/#lakes-chocolate-august">Chocolate Lake fact and calculation</a></p>
      </div>
    </section>'''
