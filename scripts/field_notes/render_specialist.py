"""Render specialist 1200 × 630 previews using local data. By Jeffrey Dyer."""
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
    slug = 'london-stamp-packet-2'
    packets = table(slug, 'staebler-packets.csv')
    def order(month):
        items = [r for r in packets if r['edition']==month and r['packet'] in ('2','4','14','15')]
        return sum(int(r['price_cents']) for r in items), sum(int(r['advertised_count']) for r in items)
    yield (slug,'London, Ontario  /  1892','What happened to a dollar’s worth of stamps in two months?',
           ''.join(bar(month+' list', f'{count} advertised for {price}¢',count/320)
                   for month in ('January','March') for price,count in [order(month)]),
           'The same four packet numbers in L. M. Staebler’s shop. Postage extra.')

    slug = 'comox-herring-three-beaches'
    sites = table(slug, 'comox-march.csv')
    yield (slug,'Comox Valley  /  March 2026','The farthest herring pin was the only one to match the date',
           ''.join(pair(r['walk'], r['point_to_line_m']+' m', label)
                   for r,label in zip(sites,['2 days earlier','Same day','2 days later'])),
           'First volunteer sign versus DFO start. Distance from each survey line to its nearest pin.')

    slug = 'fredericton-wilmot-polaris'
    skies = table(slug, 'polaris.csv')
    yield (slug, 'Fredericton  /  Object D','Could the North Star line up with a wooden finger on a church spire?',
           ''.join(bar(label, f'{angle:.2f}° west of north',angle/3)
                   for label,angle in [('Direction to the finger',float(skies[0]['object_d_west_deg'])),
                    ('Polaris at its western limit',float(next(r['west_of_north_deg'] for r in skies if r['sample_utc'].startswith('1874'))))]),
           'A bearing from Jack’s 1874 report and a sky replay for October 15 of the same year.')

    slug = 'healey-falls-lock-map'
    locks = table(slug, 'campbellford-locks.csv')[-1]
    yield (slug,'Trent–Severn  /  Healey Falls','How did a flight of locks lose 27 feet between two records?',
           pair('Locks 16 and 17','Metres','Feet')+
           pair('Station page',locks['station_page_m'],locks['station_page_ft'])+
           pair('Waterway chart',locks['chart_lift_m'],locks['chart_lift_ft']),
           'Look for two faint numbers on the 1933 Campbellford map to check the total.')

    slug = 'fredericton-flippins-trackball'
    parts = table(slug,'atari-trackballs.csv')
    yield (slug,'Flippins  /  Fredericton','A bearing from an Atari trackball. Which game does it belong to?',
           pair('Manual entry','Centipede','Millipede')+
           ''.join(pair(p['part'],p['centipede_mini'],p['millipede_midi']) for p in [parts[1],parts[0]]),
           'Two manuals, nine shared numbers and one missing year on the pinball list.')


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
