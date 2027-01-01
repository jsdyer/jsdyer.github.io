"""A visual matching game using the checked Ontario hourly reports."""
from html import escape
import json
from pathlib import Path


def render(root: Path):
    data = json.loads((root / "facts/inputs/eclipse-hour.json").read_text(encoding="utf-8"))
    generation, demand, report = map(escape, data["sources"])
    hours = data["hoursEndingEST"]
    i = hours.index(15)
    days = data["mondays"]
    eclipse = next(row for row in days if row["day"] == 8)
    low, after = eclipse["solar"][i:i + 2]
    start, peak, end = eclipse["demand"][i - 1:i + 2]
    rows = []
    for day in days:
        before, later = day["solar"][i:i + 2]
        rows.append(f'<tr><th scope="row">Apr {day["day"]}</th><td>{before}</td>'
                    f'<td>{later}</td><td>{later - before:+}</td></tr>')
    payload = json.dumps(dict(mondays=days, hours=hours), separators=(",", ":")).replace("<", r"\u003c")
    return f'''<section class="ec" aria-label="Ontario eclipse challenge">
    <script id="ec-data" type="application/json">{payload}</script>
    <div id="ec-board" hidden>
      <header>
        <h2 id="ec-question" tabindex="-1">Which curve is April 8?</h2>
        <div id="ec-metric" role="group" aria-label="Compare readings">
          <button type="button" data-mode="solar" aria-pressed="true">Grid solar</button>
          <button type="button" data-mode="demand" aria-pressed="false">Ontario demand</button>
        </div>
      </header>
      <p id="ec-scale"></p>
      <div id="ec-charts" role="group" aria-labelledby="ec-question"></div>
      <div class="ec-clock">
        <label for="ec-hour">Hour ending <strong id="ec-time"></strong></label>
        <div class="ec-slider"><span>11 am</span>
          <input type="range" id="ec-hour" min="0" max="{len(hours) - 1}" step="1" value="{i}">
          <span>8 pm</span></div>
      </div>
      <div id="ec-result" hidden>
        <div><h3 id="ec-verdict" tabindex="-1"></h3>
          <p id="ec-solar-note">Move from 4 to 5 pm. Grid solar rebounded from {low} to {after} MW on April 8 (<strong>+{after - low} MW</strong>). It fell over the same hour on every other Monday.</p>
          <p id="ec-demand-note" hidden>In the hours ending at 3, 4 and 5 pm on April 8, demand averaged {start:,}, {peak:,} and {end:,} MW. Both local solar and changes in electricity use could affect the <strong>{peak - start:,} MW rise</strong>. Switch to grid solar to see the rebound.</p></div>
        <button type="button" id="ec-replay">Shuffle &amp; play again</button>
      </div>
    </div>
    <noscript><p>The eclipse was on April 8, 2024. Only one of the five Mondays showed a rise in grid solar from the hour ending at 4 pm to the hour ending at 5 pm EDT. Check the change below.</p></noscript>
    <details id="ec-records">
      <summary>Check the answer and compare all five Mondays</summary>
      <div class="ec-proof">
        <table>
          <caption>Grid solar · MW by hour ending (EDT)</caption>
          <thead><tr><th scope="col">2024</th><th scope="col">4 pm</th><th scope="col">5 pm</th><th scope="col">Change</th></tr></thead>
          <tbody>{''.join(rows)}</tbody>
        </table>
        <div>
          <p>Ontario’s Independent Electricity System Operator (IESO) uses Eastern Standard Time all year. On April 8, <b>Hour 15</b> covered 3:01 to 4 pm on the daylight clock. That puts totality at Niagara Falls in the column headed 4 pm.</p>
          <p>Subtract {low} from {after} to get the <b>{after - low} MW</b> rebound on April 8. The grid solar series excludes panels connected to local distribution systems. Cloud cover varies too. These readings alone can’t tell us how much power the plants would have produced without the eclipse.</p>
        </div>
      </div>
      <p>Check the IESO <a href="{generation}">generator output (XML)</a>,
        <a href="{demand}">Ontario demand (CSV)</a> and
        <a href="{report}">eclipse recap</a>. <a href="/facts/inputs/eclipse-hour.json" download>Download the five Mondays (JSON)</a>.</p>
    </details>
    <p class="ec-links"><a href="/datadrawer/new-charts/eclipse/?view=mondays">Compare the curves in Data Drawer →</a>
      <a href="/field-notes/quebec-electricity-montreal-eclipse/#ontario">Read the Ontario and Québec Field Note →</a></p>
    </section>'''
