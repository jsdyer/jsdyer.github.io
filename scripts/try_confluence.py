"""A small atlas of confluence puzzles, built entirely from a pinned stream network."""
from html import escape
import json

REGIONS = {'bc': 'British Columbia', 'nb': 'New Brunswick', 'ns': 'Nova Scotia'}


def chart(pair):
    a, b, shared = pair['a'], pair['b'], pair['common']
    ax, ay = a['start']
    bx, by = b['start']
    km, px = pair['scale']
    junction = ''
    if shared:
        x, y = shared['start']
        junction = f'<circle class="cf-hit" cx="{x}" cy="{y}" r="10"/>'
    ends = ''
    for p in ([shared] if shared else [a, b]):
        x, y = p['finish']
        ends += f'<rect x="{x-7}" y="{y-7}" width="14" height="14" rx="1"/>'
    strokes = ''.join(f'<path class="cf-{key}" d="{pair[key]["line"]}" pathLength="100"/>'
                      for key in ('a', 'b', 'common') if pair[key])
    return f'''<svg class="cf-map" viewBox="0 0 540 380" aria-hidden="true" fill="none">
      <g stroke-linecap="round" stroke-linejoin="round">
        <path class="cf-tributaries" d="{pair['context']}"/>
        <g class="cf-tracks">{strokes}</g>
        <g class="cf-trace">{strokes}</g>
      </g>
      <g class="cf-markers">{junction}{ends}</g>
      <g class="cf-pin"><circle cx="{ax}" cy="{ay}" r="22" fill="#54eee0"/>
        <rect x="{bx-21}" y="{by-21}" width="42" height="42" rx="6" fill="#ffbf66"/></g>
      <g class="cf-letters"><text x="{ax}" y="{ay+9}">A</text><text x="{bx}" y="{by+9}">B</text></g>
      <g class="cf-key">
        <path d="M30 44L40 15L50 44L40 38Z" fill="#e6f7ff"/>
        <text x="31" y="68">N</text>
        <path d="M19 347v9h{px}v-9" stroke="#e6f7ff" stroke-width="3"/>
        <text x="{px+30}" y="362">{km:g} km</text>
      </g>
    </svg>'''


def card(pair, index, inputs):
    a, b, common = pair['a'], pair['b'], pair['common']
    area = pair['region']
    url = f'/watershedjourney/#area={area}&amp;a={a["id"]}&amp;b={b["id"]}'
    if common:
        outcome = f'They share {common["km"]:.2f} km.'
        explanation = (f'It takes {a["km"]:.2f} km along A and {b["km"]:.2f} km along B to reach '
                       f'the join on the {escape(common["name"])}. The yellow line follows their shared route.')
    else:
        outcome = 'Two different outlets.'
        explanation = (f'Route A runs {a["km"]:.2f} km and route B runs {b["km"]:.2f} km. '
                       'Each ends at its own mapped watershed outlet.')
    upstream = ('<a href="https://catalogue.data.gov.bc.ca/dataset/freshwater-atlas-stream-network">BC Freshwater Atlas</a> · March 2026'
                if area == 'bc' else
                '<a href="https://open.canada.ca/data/en/dataset/ae385105-e48c-4b54-bd0f-dfb7303301cb">Canadian Hydrospatial Network</a> · November 2026')
    sources = ''.join(f'<li>{label} · {escape(p["unit"])} · <code>{escape(p["id"])}</code></li>'
                      for label, p in [('Start A', a), ('Start B', b), ('First shared reach', common)] if p)
    return f'''<section class="cf-card" data-join="{'yes' if common else 'no'}"
        aria-labelledby="cf-place-{index}" {'' if index==1 else 'hidden'}>
      <div class="cf-field">{chart(pair)}</div>
      <div class="cf-panel">
        <h3 id="cf-place-{index}" tabindex="-1">{REGIONS[area]}</h3>
        <div class="cf-names"><p><b>A</b>{escape(a['name'])}</p><p><b>B</b>{escape(b['name'])}</p></div>
        <div class="cf-guess" hidden>
          <p>The starts are about <strong>{pair['gap']:.1f} km apart</strong> in a straight line.
          Do the routes share a channel downstream?</p>
          <div class="cf-actions"><button type="button" value="yes">They meet</button>
          <button type="button" value="no">They stay apart</button></div>
        </div>
        <div class="cf-result">
          <h4 tabindex="-1"><span class="cf-verdict"></span>{outcome}</h4>
          <p>{explanation}</p>
          <div class="cf-actions" hidden>
            <button type="button" class="cf-next">Next pair →</button>
            <button type="button" class="cf-replay">Trace again</button>
          </div>
          <a class="cf-open" href="{url}">Open both routes in Watershed Journey →</a>
          <details><summary>Check the map records</summary>
            <p>{upstream}</p>
            <ul>{sources}</ul>
            <p><a href="{escape(inputs[area])}">Saved regional network (JSON)</a>. Find these IDs in the legs table,
            following the fourth field to the next ID. Add the third fields in metres for each part of the route.</p>
          </details>
        </div>
      </div>
    </section>'''


def render(root):
    data = json.loads((root / 'facts/experiences/confluence.json').read_text(encoding='utf-8'))
    cards = ''.join(card(p, i, data['inputs']) for i, p in enumerate(data['pairs'], 1))
    nums = ''.join(f'<button type="button" aria-label="Pair {i}">{i}</button>'
                   for i in range(1, len(data['pairs'])+1))
    return f'''<section id="cf-game" aria-labelledby="cf-title">
      <div class="cf-header">
        <h2 id="cf-title">River challenge</h2>
        <div class="cf-status" hidden><span id="cf-count"></span><strong id="cf-score"></strong></div>
      </div>
      {cards}
      <nav class="cf-nav" aria-label="Choose a pair of streams" hidden>{nums}</nav>
      <p class="cf-complete" hidden><span></span> <button id="cf-reset" type="button">Play in a new order</button></p>
      <noscript><p>Here is the first pair with its answer. Enable JavaScript to play all {len(data['pairs'])} rounds.</p></noscript>
      <div class="cf-notes"><h3>How to read a river</h3>
      <p>North is up. Fine lines are nearby waterways. A square marks the end of a trace.
      A confluence is where streams join. Lines can appear to touch, so a match requires the same downstream reach ID.
      Separate pairs end at two distinct recorded outlets. The gap between starts is an estimate from latitude and longitude. Branches and side channels can be missing.</p>
      <p>Paths show simplified geography. Distances come from the source records and stop at the last mapped point.
      The drawing speed has no relationship to water speed.
      <a href="/watershedjourney/">Try other waterways</a> in the December 2026 edition of Watershed Journey.</p>
      <details><summary>Map credits and licences</summary>
        <p>Adapted from the BC Freshwater Atlas and Natural Resources Canada’s Canadian Hydrospatial Network.
        Contains information licensed under the <a href="https://www2.gov.bc.ca/gov/content/data/open-data/open-government-licence-bc">Open Government Licence – British Columbia</a>
        and the <a href="https://open.canada.ca/en/open-government-licence-canada">Open Government Licence – Canada</a>.</p>
      </details></div>
    </section>'''
