"""Render the second set of 1200 × 630 previews using local data. By Jeffrey Dyer."""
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
    slug = 'aklavik-ice-road-daylight'
    years = {r['season_start_year']:float(r['aklavik_daylight_hours']) for r in table(slug, 'aklavik.csv')}
    yield (slug, 'Northwest Territories', 'Two 140-day ice road seasons, 286 hours of daylight apart',
           ''.join(bar(k, f'{round(years[y]):,} daylight hours', years[y]/1400)
                   for y,k in [('2004','6 Dec 2004 – 25 Apr 2005'), ('2010','22 Dec 2010 – 11 May 2011')]),
           'Modelled at Aklavik, including opening day and excluding closing day.')

    slug = 'cbc-kids-halifax-vancouver-tv-clocks'
    starts = table(slug, 'cbc-starts.csv')
    examples = [next(r for r in starts if r['show'].startswith(show)) for show in ['Mini-Jon', 'Unicorn']]
    yield (slug, 'CBC Kids  /  September 2026', 'The same cartoon on two coasts. What counts as the same time?',
           pair('Local start', 'Halifax', 'Vancouver') +
           ''.join(pair(label, r['Halifax_local'], r['Vancouver_local'])
                   for label,r in zip(['Mini-Jon and Mini-Maple', 'Unicorn Academy'], examples)),
           'On Sept 1 the clocks match. On Sept 5 the broadcasts start at the same instant.')

    slug = 'toronto-elevators'
    rows = table(slug, 'elevator-intervals.csv')
    yield (slug, 'Toronto  /  Rental buildings', 'Two top elevator maintenance marks. What happened in between?',
           ''.join(bar(label, f'{a} of {b} addresses', a/b)
                   for r,label in zip(rows[2:], ['Outage of 14+ days','Outage of 30+ days'])
                   for a,b in [(int(r['top_maintenance_both_times']), int(r['addresses']))]),
           'Addresses with two 3/3 marks among those with a qualifying outage between visits.')

    slug = 'sackville-river-salmon-counts'
    levels = table(slug, 'bedford-levels.csv')
    yield (slug, 'Bedford, Nova Scotia  /  2023', 'From low water to a flood in 49 days on the Sackville River',
           ''.join(bar(label, r['water_level_m']+' m', float(r['water_level_m'])/5)
                   for label,r in zip(['June 2  ·  Annual low','July 21  ·  Estimated high'],levels)),
           'Water levels above the gauge reference point. What happened to the salmon count?')

    slug = 'plaskett-plate-dates'
    rows = table(slug, 'plate-dates.csv')
    plates = [next(r for r in rows if r['plate']==n) for n in ('7213', '26649')]
    yield (slug, 'Plaskett’s Star  /  Victoria, BC', 'Two plates, the same fraction of a day and a puzzle in the dates',
           pair('Plate  /  HJD fraction', 'Printed date', 'Greenwich*') +
           ''.join(pair('#'+r['plate']+'  /  .736',r['printed_date'],r['greenwich_proxy'][:10]) for r in plates),
           '*Approximate date with a midnight boundary. Try moving the boundary to noon.')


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
