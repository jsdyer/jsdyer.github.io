"""Render a worked example and a local riding selector from the checked edition."""
from html import escape as esc
import json


def render(root):
    edition = json.loads((root / "facts/experiences/votes.json").read_text(encoding="utf-8"))
    districts = edition["districts"]
    initial = "35118"
    riding = districts[initial]
    first, second = riding["first"], riding["second"]
    gap = first[2] - second[2]
    other = riding["total"] - first[2] - second[2]
    options = []
    for region in sorted({r["region"] for r in districts.values()}):
        options.append(f'<optgroup label="{esc(region)}">')
        for code, row in districts.items():
            if row["region"] == region:
                fields = esc(json.dumps(row, ensure_ascii=False, separators=(",", ":")))
                selected = " selected" if code == initial else ""
                options.append(f'<option value="{code}" data-row="{fields}"{selected}>{esc(row["name"])}</option>')
        options.append("</optgroup>")

    def tally(side, person, rank):
        name, party, count = person
        return f'''<div class="vt-person vt-{side}">
          <p class="vt-kicker">{rank} in the return</p>
          <h3 id="vote-{side}-name">{esc(name)}</h3>
          <p id="vote-{side}-party">{esc(party)}</p>
          <p class="vt-actual">Actual <strong id="vote-{side}-actual">{count:,}</strong></p>
          <p class="vt-sim">What if <span id="vote-{side}-count">{count:,}</span>
          <small id="vote-{side}-delta">Unchanged</small></p></div>'''

    return f'''<section class="vt" aria-labelledby="vote-title">
      <h2 id="vote-title">{esc(riding["name"])}</h2>
      <p id="vote-region">{esc(riding["region"])} · Federal election · April 28, 2025</p>
      <div class="vt-controls vt-picker" hidden>
        <label for="vote-riding">Choose a riding</label>
        <select id="vote-riding">{''.join(options)}</select>
        <button id="vote-random" type="button">Surprise me</button>
      </div>
      <div class="vt-board">
        <div class="vt-pair">{tally("a", first, "First")}{tally("b", second, "Second")}</div>
        <div class="vt-play">
          <p class="vt-kicker">Hypothetical lead</p>
          <p id="vote-status" role="status" aria-atomic="true">{esc(first[0])} leads by {gap:,} votes.</p>
          <div class="vt-scale" aria-hidden="true">
            <div class="vt-track"><i></i><b></b>
              <svg viewBox="0 0 40 44" fill="none">
                <path d="M20 43 14 35H3V2h34v33H26Z" fill="currentColor"/>
                <rect x="10" y="9" width="20" height="19" rx="2" fill="white"/>
                <path d="m14 19 4 4 8-10" stroke="currentColor" stroke-width="3"/>
              </svg>
            </div>
            <span id="vote-left">{gap:,} ahead</span><span>Tie</span><span id="vote-right">{gap:,} ahead</span>
          </div>
          <div class="vt-controls" hidden>
            <label for="vote-range">Move votes from first to second</label>
            <div class="vt-adjust">
              <button id="vote-less" type="button" aria-label="Move one fewer vote">−</button>
              <input type="range" min="0" max="{gap}" value="0" step="1" id="vote-range">
              <button id="vote-more" type="button" aria-label="Move one more vote">+</button>
            </div>
            <p id="vote-moved">0 votes moved</p>
            <div class="vt-actions">
              <button type="button" id="vote-flip">Reverse the lead</button>
              <button type="button" id="vote-tie">Find the tie</button>
              <button type="button" id="vote-reset">Reset votes</button>
            </div>
          </div>
          <noscript><p>Try the arithmetic below, or enable JavaScript to move votes in any riding.</p></noscript>
        </div>
      </div>
      <p id="vote-math">Each switch cuts the original gap by two. Moving {gap//2:,} votes produces a tie.
        Moving {gap//2+1:,} gives {esc(second[0])} the lead.</p>
      <p id="vote-total">All {riding["total"]:,} valid votes stay in the count, including {other:,} for other candidates.</p>
      <p class="vt-links"><a id="vote-record" href="/ballothistory/?group=Federal+2025&amp;q=fed-2025-{initial}">Check this riding in Ballot History</a>
        <a href="{esc(edition["official"])}">Elections Canada results</a>
        <a id="vote-share" hidden>Link to this scenario</a></p>
      <details><summary>How the calculation works and where the votes come from</summary>
        <p>Start with the top two candidates in the April 28, 2025 general election. Subtract one vote from first place and add it to second place for each switch. Every other candidate keeps their original total. The smallest number of switches that puts the runner-up ahead is half the original gap, rounded down, plus one.</p>
        <p>The marker tracks the difference between these two candidates. Each end represents the size of the original lead, in opposite directions. The scale changes with each riding. Moving votes is a thought experiment. The return stays fixed, even if later events changed who held the seat.</p>
        <p>Ballot History checked the Elections Canada voting results on {esc(edition["checked"])}.
        We checked the candidate sums against the riding totals in all {len(districts)} returns. Rejected ballots are excluded.
        See the <a href="{esc(edition["snapshot"])}">saved summaries and candidate files</a>.</p>
      </details>
    </section>'''
