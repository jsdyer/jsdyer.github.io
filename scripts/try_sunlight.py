"""Render the solar listening room with all twelve readings available offline."""
import calendar
from html import escape
import json
from math import ceil

BASE = "https://coolcode.ca/sunledger/"
NASA = "https://power.larc.nasa.gov/docs/services/api/temporal/monthly/"


def render(root):
    data = json.loads((root / "facts/experiences/sunlight.json").read_text(encoding="utf-8"))
    places = data["places"]
    by_slug = {p["slug"]: p for p in places}
    if len(by_slug) != len(places) or any(len(p["values"]) != 12 for p in places):
        raise ValueError("Each solar area needs a unique slug and twelve monthly values")
    first, second = by_slug["langley"], by_slug["halifax"]
    top = max(2, 2 * ceil(max(max(p["values"]) for p in places) / 2))

    def options(selected):
        return "".join(f'<option value="{escape(p["slug"])}"'
                       f'{" selected" if p == selected else ""}>{escape(p["name"])}</option>'
                       for p in places)

    def profile(p):
        rows = "".join(f'<tr><th scope="row">{calendar.month_name[i]}</th>'
                       f'<td>{v:.3f}</td><td>{110 * 2 ** (v / 2):.1f}</td></tr>'
                       for i, v in enumerate(p["values"], 1))
        return f'''<details data-sun-city="{escape(p['slug'])}" data-values="{escape(json.dumps(p['values']))}">
          <summary>{escape(p['name'])}, {escape(p['province'])}</summary>
          <table><caption>{escape(p['name'])} · 2001–2020</caption>
          <thead><tr><th scope="col">Month</th><th scope="col">kWh/m²/day</th><th scope="col">Hz</th></tr></thead>
          <tbody>{rows}</tbody></table>
          <p><a href="{BASE}cities/{escape(p['slug'])}/">City in Sun Ledger</a> ·
          <a href="{escape(p['nasa'])}">NASA monthly data (JSON)</a></p></details>'''

    months = "".join(f'''<button type="button" disabled data-sun-month="{i}"
        data-name="{calendar.month_name[i + 1]}" aria-pressed="{'true' if i == 0 else 'false'}">
        <span class="sun-pair" aria-hidden="true">
        <i style="height:{100 * first['values'][i] / top:.5f}%"></i>
        <i style="height:{100 * second['values'][i] / top:.5f}%"></i></span>
        <span class="sun-label">{calendar.month_abbr[i + 1]}</span></button>''' for i in range(12))
    grid = "".join(f'<span style="bottom:{100 * n / top}%"><b>{n}</b></span>'
                   for n in range(0, top + 1, 2))
    return f'''<section class="sun-room" aria-labelledby="sun-title" data-top="{top}">
      <div class="sun-panel">
        <h2 id="sun-title">Two cities, twelve months</h2>
        <p id="sun-cue">Langley and Halifax almost meet in June. Compare their notes in July.</p>
        <div class="sun-controls" hidden>
          <label><span class="sun-gold">●</span> First note<select id="sun-a">{options(first)}</select></label>
          <label><span class="sun-blue">◆</span> Second note<select id="sun-b">{options(second)}</select></label>
          <button type="button" id="sun-play">Play year</button>
          <button type="button" id="sun-month-play">Hear month</button>
        </div>
        <noscript><p>Gold circles show Langley and blue diamonds show Halifax. Open the city readings below for all values. Enable JavaScript to hear them.</p></noscript>
        <p class="sun-unit">Daily solar energy · kWh/m² · 2001–2020 average</p>
        <div class="sun-chart" role="group" aria-label="Monthly solar energy">
          {('<div class="sun-grid" aria-hidden="true">' + grid + '</div>') * 2}{months}
        </div>
        <div class="sun-readout" hidden>
          <h3 id="sun-month">January</h3>
          <p><span class="sun-gold">●</span> <span id="sun-first"></span></p>
          <p><span class="sun-blue">◆</span> <span id="sun-second"></span></p>
        </div>
        <p id="sun-message" role="status"></p>
        <p class="sun-hint" hidden>Choose a month to inspect it silently. Play that pair or start the year in January.</p>
      </div>
      <p class="sun-links"><a id="sun-link" href="{BASE}?first=langley&amp;second=halifax&amp;month=1">Compare these readings in Sun Ledger</a>
      <a id="sun-share" hidden>Link to this pair and month</a></p>
      <h2>Where the notes come from</h2>
      <p>NASA POWER estimates how much sunlight reaches a horizontal square metre in each city’s grid area, clouds included. For each calendar month we average the daily means from 2001 through 2020, giving every year equal weight. A higher note means more energy.</p>
      <p>The sound is a musical mapping we chose. Zero starts at 110 Hz. Every additional 2 kWh/m²/day raises the pitch one octave, doubling the frequency. Both cities use the same scale. The first plays a smooth sine tone and the second a brighter triangle tone. The chart and sound use the values before display rounding.</p>
      <h3>Check every month</h3>
      <div class="sun-profiles">{''.join(profile(p) for p in places)}</div>
      <p class="sun-credit">NASA Langley Research Center POWER Project · Sun Ledger snapshot retrieved {escape(data['retrieved'])}.
      <a href="{NASA}">NASA monthly method</a> · <a href="{escape(data['input'])}">Exact input file</a> ·
      <a href="/facts/sunlight/">More sunlight facts</a></p>
    </section>'''
