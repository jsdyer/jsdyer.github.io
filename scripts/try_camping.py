"""The long weekend guessing game, based on successful reservations."""
import json
from html import escape
from urllib.parse import urlencode


def render(root):
    edition = json.loads((root / "facts/experiences/camping.json").read_text())
    groups = edition["groups"]
    default = "2024-09-02/all"
    parks = ("Rissers Beach", "Caribou Munroes")
    def record(park):
        return "/campcalendar/weekends/?" + escape(urlencode(dict(
            name="Labour Day", year="2024", equipment="all", park=park)))
    records = []
    for park in parks:
        n, lead = groups[default][park]
        records.append(f'<li><a href="{record(park)}">{park}</a> · {lead} days ahead ({n} bookings)</li>')
    payload = json.dumps(dict(groups=groups, start=[default,*parks]), ensure_ascii=False,
                         separators=(',',':')).replace('<', r'\u003c')
    return f'''<section class="cmp" aria-label="Nova Scotia camping challenge">
    <div class="cmp-stage">
      <div class="cmp-poster"><img src="/assets/cab-camping.svg" width="480" height="176" alt="">
        <strong>Nova Scotia<br>provincial parks</strong></div>
      <div id="cmp-game" hidden>
        <div class="cmp-line"><span id="cmp-stamps"></span><strong id="cmp-score"></strong></div>
        <h2 tabindex="-1" id="cmp-title"></h2>
        <p id="cmp-when"></p>
        <div id="cmp-options">
          <button type="button" data-park="0"></button>
          <button type="button" data-park="1"></button>
        </div>
        <div class="cmp-centre"><button id="cmp-tie" type="button">Same number of days</button></div>
        <div id="cmp-result" hidden>
          <h3 tabindex="-1" id="cmp-verdict"></h3>
          <p id="cmp-insight"></p>
          <div id="cmp-bars"></div>
          <button id="cmp-next" type="button">Next pair →</button>
        </div>
        <details id="cmp-custom"><summary>Choose your own parks and dates</summary>
          <div class="cmp-fields">
            <label>Long weekend<select id="cmp-date"></select></label>
            <label>Equipment<select id="cmp-kit"></select></label>
            <label>First park<select id="cmp-a"></select></label>
            <label>Second park<select id="cmp-b"></select></label>
          </div>
          <button id="cmp-set" type="button">Use this pair</button>
          <p>Only groups with at least five bookings appear. Changing a pair starts a fresh score.</p>
        </details>
        <p class="cmp-foot"><a href="#cmp-records">How it works</a> · <a id="cmp-link" href="">Link to this pair</a></p>
      </div>
      <noscript><p>At Rissers Beach and Caribou Munroes, campers arrived on August 30 or 31, 2024. Which park’s visitors typically booked further ahead? Open the records to check.</p></noscript>
    </div>
    <details id="cmp-records">
      <summary>Check the records and try an example</summary>
      <p>For Labour Day 2024, these were the median booking times among tent and RV reservations for Friday and Saturday arrivals.</p>
      <ul>{''.join(records)}</ul>
      <p>For each park, subtract the booking date from the arrival date. Sort the results from shortest to longest. The median is the middle value, using the lower middle for an even count. Each qualifying overnight reservation counts once.</p>
      <p>We compare the Friday and Saturday before the first Monday of August or September. The records only include successful bookings. They can’t tell you when a campground filled up or when you should reserve.</p>
      <p><a href="https://data.novascotia.ca/datasets/4zt7-x443">Nova Scotia reservation records</a> ·
      <a href="{escape(edition['source'])}">Provincial CSV</a> ·
      <a href="https://github.com/jsdyer/campcalendar/blob/{edition['edition']}/web/data/weekends.json">Saved summaries, {edition['retrieved']}</a></p>
      <p>Filter BookingCategory to Campsite, then use Park, Equipment, ArrivalDate, CreateDate and LengthOfStay(Nights). Count single and multiple tents as tents. Only the four RV size categories count as RVs. In this edition, the broader TentOrRV flag put 50,081 multi-tent bookings in the RV group. Keep stays of at least one night with a booking date on or before arrival. Questions use the holiday weekend medians and counts.</p>
      <p>Contains information licensed under the <a href="https://support.novascotia.ca/services/open-data-portal-licence">Open Government Licence – Nova Scotia</a>.</p>
    </details>
    <p class="cmp-more"><a href="/campcalendar/weekends/">Compare long weekends in Camp Calendar</a> · <a href="/datadrawer/new-charts/#camps">Compare nearby weekends in Data Drawer</a></p>
    <script id="cmp-data" type="application/json">{payload}</script></section>'''
