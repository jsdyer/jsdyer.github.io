"""Render activity 1200 × 630 previews using local data. By Jeffrey Dyer."""
from pathlib import Path
from html import escape
import csv

from playwright.sync_api import sync_playwright

NOTES = Path(__file__).resolve().parents[2] / 'field-notes'
STYLE = """
body {padding:48px 70px 52px;display:flex;flex-direction:column;justify-content:space-between;
      width:1200px;height:630px;background:var(--ground);color:white;font:27px/1.35 var(--sans)}
header, .duo, .pairing {display:flex;align-items:center;justify-content:space-between;gap:18px}
header {color:var(--mark);font:600 23px var(--mono);border-bottom:1px solid #ffffff50;padding-bottom:22px}
h1 {font:500 67px/1 var(--serif);letter-spacing:-2.3px;margin:0;text-wrap:balance}
header b, .duo b, .pairing b {color:var(--hot)}
.duo {font-variant-numeric:tabular-nums;font-size:29px}
.gauge {height:20px;background:#ffffff25;margin-top:8px}
.gauge i {display:block;background:var(--mark);height:100%}
.gauge:last-child i{background:var(--hot)}.gauge + .duo {margin-top:21px}
.pairing {font:26px var(--mono);padding:16px 0;border-top:1px solid #ffffff50}
.pairing b{font-size:33px}.pairing span {width:49%}
footer {padding:0;color:var(--mark);font-size:25px}
"""


def table(slug, file):
    with (NOTES / slug / file).open(encoding='utf-8', newline='') as f:
        return list(csv.DictReader(f))


def bar(label, caption, value):
    assert 0 < value <= 1
    return (f'<div class="duo">{escape(label)}<b>{escape(caption)}</b></div>'
            f'<div class="gauge"><i style="width:{100*value:.3f}%"></i></div>')


def pair(label, left, right):
    return f'<div class="pairing"><span>{label}</span><b>{left}</b><b>{right}</b></div>'


def stories():
    slug = 'halifax-fungi-and-rain'
    data = table(slug, 'halifax-fungi.csv')
    wet = [r for r in data if float(r['rain_mm']) > 0]
    dry = [r for r in data if float(r['rain_mm']) == 0]
    other = sum(int(r['fungi_records']) for r in dry) / len(dry)
    yield (slug, 'Halifax  /  Field records', 'Why did people report twice as many fungi on rainy days?',
           ''.join(bar(label, f'{rate:.2f} per wet day', rate/1.4)
                   for field, label in [('fungi_records', 'All dated reports'),
                                        ('records_without_matches', 'Excluding Biodiversity Day matches')]
                   for rate in [sum(int(r[field]) for r in wet) / len(wet)]),
           f'On {len(dry)} dates with trace or no rain at Halifax Stanfield, the average stayed at {other:.2f}.')

    slug = 'rail-crossings-one-map-pin'
    rows = table(slug, 'crossing-points.csv')
    def counts(province):
        data = [r for r in rows if not province or r['province'] == province]
        return len({r['crossing'] for r in data}), len({(r['report_lat'], r['report_lon']) for r in data})
    yield (slug, 'Railways  /  Mapping exercise', 'The totals match. Can you spot the crossings that share a pin?',
           pair('Matched sample', 'Crossing IDs', 'Map pins') +
           pair('Ontario', *counts('ON')) + pair('Across Canada', *counts(None)),
           'Two crossings share a pin even though their inventory points are 87.8 km apart.')

    slug = 'newfoundland-radio-shack-model-100'
    ads = table(slug, 'radio-shack.csv')
    yield (slug, 'Newfoundland  /  Radio Shack', 'The computer got $700 cheaper. The extra memory still cost $300.',
           pair('Model 100', 'May 1983', 'Nov 1985') +
           ''.join(pair(size, *(f"${float(r['cad']):,.0f}" for r in ads if r['catalogue_number'] == code))
                   for size, code in [('8K', '26-3801'), ('24K', '26-3802')]),
           'One 1983 budget buys both portables in the Gander ad, with a dollar left over.')

    slug = 'anne-murray-two-voices'
    chart = table(slug, 'rpm-1979.csv')
    first = {}
    for row in chart:
        if row['rank'] == '1':
            first.setdefault(row['chart'], row['issue'])
    yield (slug, 'Anne Murray  /  RPM 1979', 'One song topped three charts. Which recording has two voices?',
           ''.join(pair(name, issue, 'No. 1') for name, issue in first.items()),
           '“I Just Fall in Love Again”  /  Capitol 4675-F  /  First week at the top of each chart.')

    slug = 'montreal-cinema-beaubien-parks'
    points = table(slug, 'park-distances.csv')
    yield (slug, 'Montréal  /  Neighbourhood quiz', 'Which of the two parks called Beaubien faces Cinéma Beaubien?',
           ''.join(pair(name, '·', f"{int(r['direct_metres']):,} m") for name, r in zip(
                   ['Molson', 'Beaubien · Rosemont', 'Beaubien · Outremont'], points)),
           'Distances in a straight line from the cinema pin. Where was the outdoor screening?')


if __name__ == '__main__':
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page(viewport={'width':1200, 'height':630})
        for slug, tag, title, visual, note in stories():
            folder = NOTES / slug
            page.goto((folder / 'index.html').as_uri())
            page.evaluate('markup => {document.body.innerHTML=markup}',
                          f'<header><b>&gt;_ CoolCode.ca / Field Notes</b>{escape(tag)}</header>'
                          f'<h1>{escape(title)}</h1><article>{visual}</article><footer>{escape(note)}</footer>')
            page.add_style_tag(content=STYLE)
            assert page.evaluate('document.body.scrollHeight<=630 && document.body.scrollWidth<=1200'), slug
            page.screenshot(path=folder/'share.png')
        browser.close()
