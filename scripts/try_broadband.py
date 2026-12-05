"""A hundred lights represent one survey percentage, with static figures and sources."""
from html import escape
import json


def render(root):
    series = json.loads((root / 'facts/experiences/broadband.json').read_text())
    earliest = series[0]
    choices, rows = '', ''
    for row in series:
        year, age, share = row['year'], row['age'], row['share']
        choices += f'<button type="button" data-year="{year}" aria-pressed="{str(row == earliest).lower()}">{year}</button>'
        rows += f'''<li data-year="{year}" data-age="{age}" data-share="{share}">
          <strong>{year}</strong><span class="bb-track" aria-hidden="true"><i style="width:{share}%"></i></span>
          <b>{share}%</b><span class="bb-ref">Ages {age}+ · <a href="{escape(row["pdf"])}">{escape(row["page"])}</a>
          · <a href="{escape(row["original"])}">Publisher PDF</a></span></li>'''
    lights = ''.join('<i></i>' for _ in range(100))
    return f'''<section class="bb" aria-label="High-speed internet in Canada">
      <div id="bb-play" hidden>
        <div class="bb-console">
          <div class="bb-controls">
            <h2>Pick a survey year</h2>
            <div class="bb-years" role="group" aria-label="Survey year">{choices}</div>
            <p id="bb-base"></p>
            <div id="bb-guess">
              <label for="bb-slider">How many used high speed?</label>
              <input type="range" min="0" max="100" value="50" step="1" id="bb-slider">
              <div class="bb-ends"><span>None</span><strong id="bb-count"></strong><span>All 100</span></div>
              <button type="button" id="bb-check">Check my guess</button>
            </div>
            <div id="bb-result" hidden>
              <h3 id="bb-verdict" tabindex="-1"></h3>
              <p id="bb-gap"></p>
              <a id="bb-page">Read the survey report</a>
            </div>
            <div class="bb-actions">
              <button type="button" id="bb-next" hidden>Next year →</button>
              <button type="button" id="bb-reset" hidden>Start over</button>
            </div>
          </div>
          <figure class="bb-case" aria-hidden="true">
            <div class="bb-face">
              <div class="bb-display"><span id="bb-mode"></span><strong id="bb-total"></strong></div>
              <div class="bb-lights">{lights}</div>
              <div class="bb-strip"><span id="bb-year"></span><span>1 light = 1 in 100</span></div>
            </div>
          </figure>
        </div>
      </div>
      <noscript><p>The modem guessing game uses JavaScript. You can compare all three results below.</p></noscript>
      <div class="bb-notes">
        <div>
          <h2>What counted as high speed?</h2>
          <p>A phone cable alone gives little away. A dial-up modem made a call and tied up the line.
          DSL could use that same line while someone talked. In 2005, about 59% of home internet users
          connecting by telephone line said they had high speed.
          <a href="/facts/broadband/#broadband-phone">Check the telephone figures</a>.</p>
          <p>Statistics Canada used the high-speed categories of the time. The share left over includes anyone
          outside that category. Counting them all as dial-up users would go beyond what the surveys tell us.</p>
        </div>
        <details id="bb-reports" open>
          <summary>All three survey results and sources</summary>
          <p>Share of Canadian home internet users with a high-speed connection, as reported by Statistics Canada in <cite>The Daily</cite>.</p>
          <ul>{rows}</ul>
          <p>The 2008 release gives the 2005 comparison. The survey expanded to include ages 16 and 17 in 2007.
          Each year is a separate estimate. The lights do not track individual people.</p>
          <a href="/archive-shelf/?pair=2008-06-12.4,2010-05-10.3#reader">Compare the reports in Archive Shelf →</a>
        </details>
      </div>
      <p class="bb-more">Keep exploring · <a href="/facts/early-internet/">Canada’s early internet providers</a> ·
      <a href="/facts/linux-images/">How long would a download take on dial-up?</a></p>
    </section>'''
