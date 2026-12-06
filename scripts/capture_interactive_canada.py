"""Capture the actual controls for the two galleries. Review crops before publishing."""
import argparse
import base64
from pathlib import Path
from playwright.sync_api import sync_playwright
from interactive_canada import PLAYS, ORIGIN

OUT = Path(__file__).resolve().parents[1]/"assets/visual-data-tools"
TOP = dict(starwheel=38, transitlab=145, dialup=65, checkout=46, radio=0, anycast=300, transfer=116, skyline=133)


def capture(base, only=None):
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        for slug, tool, *_ in PLAYS:
            if only and slug not in only:
                continue
            page = browser.new_page(viewport={"width":720,"height":1000})
            page.goto(f"{base.rstrip('/')}/{tool}/?embed=1#play", wait_until="domcontentloaded")
            page.locator("#play").wait_for()
            if slug == "checkout":
                page.locator("#till-six").click()
            if slug == "transfer":
                page.locator("#scrub").fill("460")
            page.evaluate("document.fonts.ready")
            page.wait_for_timeout(1000)
            session = page.context.new_cdp_session(page)
            shot = session.send("Page.captureScreenshot", dict(format="webp", quality=90,
                captureBeyondViewport=True, clip=dict(x=0, y=TOP[slug], width=720, height=450, scale=1)))
            (OUT/f"play-{slug}.webp").write_bytes(base64.b64decode(shot["data"]))
            page.close()
        browser.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", default=ORIGIN, help="Origin serving the projects at their normal paths")
    parser.add_argument("--only", action="append", choices=sorted(TOP), help="Capture this activity (repeatable)")
    args = parser.parse_args()
    capture(args.base, args.only)
