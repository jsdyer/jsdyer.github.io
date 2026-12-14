"""Match two illustrated postmarks using the dated names of actual post offices."""
from datetime import date
from html import escape
import json


def stamp():
    return '''<svg class="pm-stamp" viewBox="0 0 126 76" aria-hidden="true">
      <rect x="66" y="4" width="56" height="68" fill="#fff6d5" stroke="#fff6d5" stroke-width="6" stroke-dasharray="4 3"/>
      <rect x="69" y="7" width="50" height="62" fill="currentColor"/>
      <path d="M73 11h42v54H73z" fill="none" stroke="#fff6d5"/>
      <g fill="#fff6d5">
       <path d="m94 19-4 8-4-2 2 12-6-6-1 4-5 1 3 3-2 3 12 7-2 4 6-1v7h2v-7l6 1-2-4 12-7-2-3 3-3-5-1-1-4-6 6 2-12-4 2z"/>
       <circle cx="78" cy="16" r="2"/><circle cx="110" cy="16" r="2"/><circle cx="78" cy="60" r="2"/><circle cx="110" cy="60" r="2"/>
      </g>
      <g stroke="#172e41" opacity=".75" stroke-width="1.6" fill="none" transform="rotate(-8 47 48)">
        <circle cx="47" cy="48" r="22"/><circle cx="47" cy="48" r="17"/>
        <path d="M33 44h28M33 52h28M66 37q9 4 20 0t20 0m-37 8q9 4 20 0t20 0m-40 8q9 4 20 0t20 0m-45 8q9 4 20 0t20 0"/>
      </g>
    </svg>'''


def longdate(iso):
    d = date.fromisoformat(iso)
    return f"{d.strftime('%B')} {d.day}, {d.year}"


def letter(mark, label):
    return f'''<span class="pm-letter">
        <span class="pm-label">{label}</span>{stamp()}
        <span class="pm-place">{escape(mark["name"])}</span>
        <time datetime="{mark["day"]}">{longdate(mark["day"])}</time>
      </span>'''


def render(root):
    data = json.loads((root / "facts/experiences/postmark.json").read_text(encoding="utf-8"))
    sample, match, decoy = data["deals"][0]
    ledger = ""
    for office in data["offices"]:
        when = ("Before " if office["before"] else "From ") + longdate(office["start"])
        ledger += f'''<li><a href="/postmarkplaces/records/offices/{office["id"]}/">
          <span>{when}<strong>{escape(office["old"])}</strong></span>
          <b aria-hidden="true">→</b><span>From {longdate(office["change"])}<strong>{escape(office["new"])}</strong></span>
          </a></li>'''
    payload = json.dumps(data, separators=(",", ":")).replace("<", "\\u003c")
    return f'''<section class="pm" aria-labelledby="pm-title">
    <script type="application/json" id="pm-data">{payload}</script>
    <div class="pm-board">
      <div class="pm-head"><span>Langley · British Columbia</span><span id="pm-score"></span></div>
      <h2 id="pm-title" tabindex="-1">Which one came from the same office?</h2>
      <p id="pm-guide">Look at the reference envelope, then pick A or B. Check the dates carefully.</p>
      <div class="pm-desk">
        <div id="pm-reference">{letter(sample, "Reference")}</div>
        <div class="pm-trays" id="pm-trays" hidden>
          <button type="button">{letter(decoy, "A")}<span class="pm-choice">Choose A</span></button>
          <button type="button">{letter(match, "B")}<span class="pm-choice">Choose B</span></button>
        </div>
        <noscript>
          <div class="pm-static">{letter(decoy, "A")}{letter(match, "B")}</div>
          <p>Which would you pick? Read the answer in the ledger below.</p>
        </noscript>
      </div>
      <section id="pm-feedback" hidden>
        <div><h3 id="pm-verdict" tabindex="-1"></h3>
        <p id="pm-why"></p><a id="pm-proof" href="/postmarkplaces/#names">Compare both office histories</a></div>
        <button type="button" id="pm-next">Next pair →</button>
      </section>
    </div>
    <p class="pm-note">The envelopes are illustrations. The names and dates come from postal records. They tell us which office used a name, but cannot authenticate a stamp or locate a building.</p>
    <details id="pm-ledger">
      <summary>Open the office ledger for a clue</summary>
      <p>Follow one row across to see an office change its name. Choose a row to read its history.</p>
      <ul>{ledger}</ul>
      <p><strong>The first reference envelope matches B.</strong> The office that used the name Langley Prairie on May 15, 1911, became Murrayville the next day. A second office opened as Langley Prairie that same day.</p>
    </details>
    <div class="pm-sources"><h2>Check the dates</h2>
      <p>See the post office table in the Township of Langley’s <a href="{escape(data["source"])}">Our Shared History, page 64</a> (PDF page 65).
      This puzzle uses <a href="{escape(data["input"])}">three recorded histories</a> and applies the new name from the day of each change.</p>
      <p><a href="/postmarkplaces/#names?a=station-innes&amp;b=station-prairie&amp;day=1911-05-15">Step through May 1911 in Postmark Places →</a></p>
    </div>
    </section>'''
