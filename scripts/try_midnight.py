"""Recover the issue date by applying each record's own printed UTC offset."""
from html import escape
import json

from fact_pages import credits


def render(root):
    data = json.loads((root / "facts/inputs/marine-midnight.json").read_text())
    records, links = [], []
    for area, name in [("m0000053", "Halifax Harbour"), ("m0000028", "Strait of Georgia")]:
        row = next(r for r in data["files"] if r["areaId"] == area and r["language"] == "en")
        link = data["archive"] + row["path"]
        links.append(f'<a href="{escape(link)}">{name} XML</a>')
        records.append({"name": name, "local": row["local"], "offset": int(row["utcOffset"]),
                        "stamp": row["rawUtc"], "link": link})
    payload = escape(json.dumps(records), quote=True)
    return f'''<section id="coast-clock" data-records="{payload}" hidden aria-label="Convert the local forecast time to UTC">
      <div class="cc-board">
        <div class="cc-panel">
          <div class="cc-places" role="group" aria-label="Archived forecast">
            <button data-case="0" aria-pressed="true">Halifax Harbour</button>
            <button data-case="1" aria-pressed="false">Strait of Georgia</button>
          </div>
          <p class="cc-local" id="cc-local"></p>
          <div class="cc-screen"><span id="cc-date"></span><strong id="cc-time"></strong><span>UTC</span></div>
          <div class="cc-label"><label for="cc-dial">Hours to add</label><b id="cc-delta"></b></div>
          <div class="cc-knob">
            <button id="cc-back" aria-label="Subtract one hour">−</button>
            <input id="cc-dial" type="range" min="0" max="8" step="1" value="0" aria-describedby="cc-local">
            <button id="cc-forward" aria-label="Add one hour">+</button>
          </div>
          <p id="cc-result" role="status"></p>
          <button id="cc-next" hidden></button>
        </div>
        <div class="cc-log">
          <img src="/assets/cab-midnight.svg" alt="" width="480" height="176">
          <div><h2 id="cc-caption"></h2><code id="cc-raw"></code>
          <p id="cc-hint"></p><a id="cc-xml">Read the archived XML →</a></div>
        </div>
      </div>
      <div class="cc-practice" role="group" aria-label="Simulated cases">
        <b>Try February 28 at 8 p.m.</b>
        <button data-case="2" aria-pressed="false">2027</button>
        <button data-case="3" aria-pressed="false">2028</button>
        <small>Practice only · simulated times</small>
      </div>
    </section>
    <details class="cc-notes"><summary>Check both answers and the original files</summary>
      <p>On December 31, 2026, the Halifax file shows 20:00 at UTC−4. Add four hours to reach 00:00 UTC on January 1, 2027. The Strait of Georgia file shows 21:30 at UTC−7, which becomes 04:30 UTC on January 1. On local clocks the gap looks like 90 minutes. In UTC it’s four and a half hours.</p>
      <p>Find <code>regularForecast</code> in each file and compare the two issue timestamps. The UTC fields say <code>202612320000</code> and <code>202612320430</code>. Keep the original intact and use the explicit offset beside the valid local date to do the calculation.</p>
      <p>{' · '.join(links)}</p>
      <p>In the January 1 capture, 88 affected download links led to 44 distinct files covering 21 marine areas. These are the areas in the sample. Other areas may have had the same problem.</p>
      <p><a href="/facts/inputs/marine-midnight.json">Check the 88 links and file hashes</a> · <a href="/buoybench/#month-end">Explore the Buoy Bench archive →</a></p>
      {credits("marine-midnight")}
    </details>'''
