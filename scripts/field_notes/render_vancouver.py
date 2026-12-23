"""Render the Vancouver Field Note preview from the published figure. By Jeffrey Dyer."""
from pathlib import Path

from playwright.sync_api import sync_playwright

FOLDER = Path(__file__).resolve().parents[2] / 'field-notes/vancouver-web-archive-april-2017'
STYLE = """
body {background:var(--ground);padding:48px 70px;color:white;justify-content:space-between}
header {display:flex;justify-content:space-between;align-items:center;
        color:var(--mark);font:600 23px var(--mono);border-bottom:1px solid #ffffff50;padding-bottom:22px}
header b {color:var(--hot)}
h1 {font-size:70px;text-wrap:balance;margin:0}
.plate {padding:0;margin:0}
.share {margin-top:0;font-size:32px}
.strip {height:54px;margin-block:30px}
.keyline {font-size:25px;margin:0}
.keyline dd {font-size:30px;margin-left:1.9rem}
.keyline dt::before {width:1.4rem;height:1.4rem}
"""


def main():
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page(viewport={'width': 1200, 'height': 630})
        page.goto((FOLDER / 'index.html').as_uri())
        page.evaluate("""() => {
            const header = document.createElement('header');
            header.innerHTML = '<b>&gt;_ CoolCode.ca / Field Notes</b>Vancouver · January 2019 crawl';
            const figure = document.querySelector('[data-choice]');
            figure.className = 'plate';
            document.body.replaceChildren(header, document.querySelector('h1'), figure);
        }""")
        page.add_style_tag(content=STYLE)
        assert page.evaluate('document.body.scrollHeight <= 630 && document.body.scrollWidth <= 1200')
        page.screenshot(path=FOLDER / 'share.png')
        browser.close()


if __name__ == '__main__':
    main()
