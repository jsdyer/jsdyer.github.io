"""A score whose four notes fall on the median dates of volunteer reports."""
from datetime import date, timedelta
from html import escape
import json

START = "NS-2004"
LABELS = {"leaf": "Leafing out", "ice": "Ice off", "bloom": "First bloom", "frog": "Calls"}


def stamp(day):
    first = date(2000, 1, 1) + timedelta(days=int(day) - 1)
    other = first + timedelta(days=1)
    return f"{first:%b} {first.day}" + (f" / {other:%b} {other.day}" if day % 1 else "")


def render(root):
    data = json.loads((root / "facts/experiences/spring.json").read_text())
    calendars = data["calendars"]
    options = "".join(f'<option value="{code}"{" selected" if code == START else ""}>{escape(c["region"])} · {c["year"]}</option>'
                      for code, c in calendars.items())
    tiles = "".join(f'''<button type="button" data-sign="{key}" aria-pressed="false">
      <svg viewBox="0 0 64 64" aria-hidden="true"><use href="/assets/cab-spring.svg#sp-{key}"/></svg>
      <span>{label}</span><strong></strong><b aria-hidden="true"></b></button>''' for key, label in LABELS.items())
    source_list = "".join(f'<li><a href="{escape(s["url"])}">{s["name"]} XML</a> · {s["from"]} to {s["to"]}, downloaded {s["downloaded"]}</li>'
                          for s in data["sources"])
    worked = sorted(((values[0], kind) for kind, values in calendars[START]["groups"].items()),
                    key=lambda pair: pair[0]["day"])
    entries = "".join(f'<li>{stamp(row["day"])} · {escape(" ".join(reversed(row["name"].split(", "))))}{(" · " + LABELS[k].lower()) if k != "ice" else ""} ({row["n"]} site-days)</li>'
                      for row, k in worked)
    payload = json.dumps(calendars, ensure_ascii=False, separators=(",", ":")).replace("<", r"\u003c")
    return f'''<section id="spring-band" aria-label="Spring score">
      <div id="sp-board" hidden>
        <div class="sp-settings">
          <label>Province and year<select id="sp-place">{options}</select></label>
          <label>Round<select id="sp-round"></select></label>
          <button id="sp-next" type="button">Surprise me</button>
        </div>
        <div class="sp-columns">
          <div><h2>Which sign came first?</h2>
          <p id="sp-hint">Guess the order of the median dates. Tap each sign from earliest to latest. Tap again to undo.</p>
          <div class="sp-tiles">{tiles}</div></div>
          <div class="sp-sheet">
            <h2 id="sp-head">Your tune</h2>
            <p id="sp-status" role="status"></p>
            <div id="sp-notes" aria-hidden="true"></div>
            <div class="sp-buttons">
              <button type="button" id="sp-check" disabled>Reveal dates</button>
              <button type="button" id="sp-play" disabled>Play my tune</button>
              <button type="button" id="sp-reset" disabled>Clear</button>
            </div>
            <label class="sp-sound"><input id="sp-sound" type="checkbox" checked> Sound on playback</label><p id="sp-audio" role="status"></p>
          </div>
        </div>
        <div id="sp-result" hidden><h3 tabindex="-1" id="sp-score"></h3><p>Open a date to inspect that year in Spring Clock. A slash means the median fell halfway between two dates.</p><ol id="sp-ledger"></ol></div>
        <p class="sp-links"><a id="sp-record" href="/springclock/">Check this calendar in Spring Clock</a>
        <button type="button" id="sp-url">Copy round link</button></p>
        <p id="sp-copied" role="status"></p>
      </div>
      <noscript><h2>Nova Scotia in 2004</h2>
      <p>Put ice disappearance, spring peeper calls, dandelion blooms and lilac leaves in order. Which came first?</p>
      <details><summary>Check your order</summary><ol>{entries}</ol></details>
      <a href="/springclock/#view=calendar&amp;place=NS&amp;year=2004">See this year in Spring Clock</a></noscript>
      <p>The notes climb from ice to frog calls, first blooms and new leaves. Your tune uses even beats. After the reveal, one week lasts half a second and tied notes sound together. Turn sound off to follow the dots in silence.</p>
      <details><summary>Where the dates come from</summary>
      <p>Each date is the middle of the reports for one sign, province and year. Either order counts for a tie. First bloom describes the plant observed. The frogs may have called earlier elsewhere.</p>
      <p>Spring Clock counts one report per location and day for each sign. There must be at least five, and one site may contribute many times. Locations and participation vary. Comparing medians cannot tell us which sign came first everywhere in the province.</p>
      <p>There are {sum(c['count'] for c in calendars.values())} combinations across {len(calendars)} calendars with all four signs. Round 1 uses the most frequently reported example of each type. Other rounds cover every other combination. These are synthesized notes. Pitch identifies the sign and horizontal distance shows the time between medians.</p>
      <p><a href="https://www.naturewatch.ca/">NatureWatch Canada</a>, University of Ottawa, Canada. <a href="https://www.naturewatch.ca/download/">August 31, 2026 archive</a> used under its <a href="https://www.naturewatch.ca/data-policy/">educational data policy</a>.</p>
      <ul>{source_list}</ul>
      <p><a href="{data['input']}">Saved Spring Clock counts and dates</a> · <a href="https://github.com/jsdyer/springclock#sources-and-methods">How observations were grouped</a></p>
      </details>
      <script type="application/json" id="sp-calendars">{payload}</script>
    </section>'''
