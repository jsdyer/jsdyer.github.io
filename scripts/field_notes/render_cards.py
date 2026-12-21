"""Render the five data comparisons at social preview size. Run after editing a story."""
from html import escape
from pathlib import Path
from playwright.sync_api import sync_playwright

NOTES = Path(__file__).resolve().parents[2] / 'field-notes'
CARDS = {
    'toronto-bike-share-world-series-game-7': (
        'Toronto · 2 November 2025', 'The last out and the midnight ride',
        'Bike-share starts in five-minute blocks from midnight to 1 a.m.', '.plot'),
    'lost-villages-st-lawrence-island-names': (
        'Ontario · 1956–1958', 'The Lost Villages on two clocks',
        'Days from island name decision to village post office closure', '.pair, .rail'),
    'uda-r-corkum-1927-august-gale': (
        'Nova Scotia · 1927', 'The search for the Uda R. Corkum',
        'From the August gale to a patrol report on Middle Bank', '.timeline'),
    'quebec-electricity-montreal-eclipse': (
        'Québec · 8 April 2024', 'An 82-second eclipse in an hourly average',
        'Provincial electricity demand around totality in Montréal', '.snap, .minutes, .pair'),
    'alberta-saskatchewan-corn-deliveries-harvest': (
        'Alberta · 2021–22', 'More corn than the province grew?',
        'The 2021 corn harvest and the three largest 2021–22 delivery totals', '.grain'),
}
STYLE = """
body{background:var(--ground);padding:51px 66px;color:white;display:block}
header{display:flex;justify-content:space-between;color:var(--mark);font:600 24px var(--mono)}
header b{color:var(--hot)}
h1{font-size:57px;margin:32px 0 14px}p{font-size:28px;margin:0}
article{margin-top:35px}article,.pair,.timeline li{font-size:24px}
.timeline li{grid-template-columns:205px 1fr;padding:8px 0;line-height:1.29;font-size:22px}
.timeline a,.grain .pair:nth-child(n+9),.grain .rail:nth-child(n+9){display:none}
.rail{margin-bottom:19px;height:13px}.rail i{background:var(--mark)!important}
.rail.ref i{background:var(--hot)!important}
.snap{margin:0 0 50px}.snap span{font-size:22px}
.plot{height:177px;margin:44px 0 38px}
.bin span,.bin em{font-size:18px}.key{font-size:22px!important}
a{color:white;text-decoration:none}b,strong,.timeline time{color:var(--hot)}
"""
with sync_playwright() as pw:
    browser = pw.chromium.launch()
    page = browser.new_page(viewport={'width':1200,'height':630})
    for slug, (tag, title, blurb, sel) in CARDS.items():
        folder = NOTES / slug
        page.goto((folder / 'index.html').as_uri())
        plate = page.locator('figure').first
        fragment = plate.evaluate("""(node, sel) => {
            const root = node.querySelector('[data-choice]') || node;
            const key = sel === '.plot' ? root.querySelector('p').outerHTML : '';
            return key + [...root.querySelectorAll(sel)].map(x => x.outerHTML).join('');
        }""",sel)
        page.evaluate("""markup => {document.body.innerHTML=markup}""",
                      f'<header><b>CoolCode.ca / Field Notes</b>{escape(tag)}</header>'
                      f'<h1>{escape(title)}</h1><p>{escape(blurb)}</p><article>{fragment}</article>')
        page.add_style_tag(content=STYLE)
        box = page.locator('article').bounding_box()
        if box['height'] + box['y'] > 604:
            raise ValueError((slug,box))
        page.screenshot(path=folder/'share.png')
    browser.close()
