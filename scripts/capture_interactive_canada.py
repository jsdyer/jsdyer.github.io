"""Capture the actual controls for the two galleries. Review crops before publishing."""
import argparse
import base64
from pathlib import Path
from playwright.sync_api import sync_playwright
from interactive_canada import PLAYS, ORIGIN, METHODS

OUT = Path(__file__).resolve().parents[1]/"assets/visual-data-tools"
TOP = dict(imaging=0, timing=0, manitoba=0, velocity=424, astrometry=454, starwheel=0, transitlab=318, dialup=58, checkout=46, radio=0, anycast=176, transfer=116, skyline=133)


def capture(base, only=None):
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        pages = [(slug, tool, "") for slug, tool, *_ in PLAYS]
        pages.extend((key, "planetpapers", "&method="+key) for key, _ in METHODS)
        pages.append(("manitoba", "anycastcompass", "&example=manitoba"))
        for slug, tool, query in pages:
            if only and slug not in only:
                continue
            width = {"imaging":936, "timing":720, "manitoba":1200, "transitlab":936, "velocity":936, "astrometry":1000}.get(slug, 720)
            page = browser.new_page(viewport={"width":width,"height":1000})
            page.goto(f"{base.rstrip('/')}/{tool}/?embed=1{query}#play", wait_until="domcontentloaded")
            page.locator("#play").wait_for()
            if slug == "imaging":
                page.click("#point-planet")
                page.locator(".photo img").evaluate("img => img.decode()")
            if slug == "timing":
                page.click('[data-crossing="26"]')
            if slug == "dialup":
                page.select_option("#sample", "vancouver")
            if slug in ("velocity", "astrometry"):
                page.locator("#wobble-lab").wait_for()
                assert page.locator("#method-"+slug).get_attribute("aria-pressed") == "true"
                page.locator("#wb-half").click()
            if slug == "manitoba":
                page.locator("#region-results button").first.wait_for()
            if slug == "anycast":
                page.locator(".duet-steps button").last.click()
            if slug == "checkout":
                page.select_option("#till-right", "YT")
                page.locator("#till-six").click()
            if slug == "transfer":
                page.locator("#scrub").fill("460")
            page.evaluate("document.fonts.ready")
            page.wait_for_timeout(1000)
            left, top = 0, TOP[slug]
            if slug in ("imaging", "timing"):
                target = page.locator(".photo" if slug == "imaging" else "#timing-plot")
                box = target.evaluate("""el => {
                    const r = el.getBoundingClientRect();
                    return [r.x + scrollX, r.y + scrollY, r.width, r.height];
                }""")
                left, width = round(box[0]), round(box[2] / 8) * 8
                top = round(box[1] + (box[3] - width * 5 / 8) / 2)
            if slug == "manitoba":
                top = round(page.locator(".hour-board").evaluate("el => el.getBoundingClientRect().top + scrollY"))
            session = page.context.new_cdp_session(page)
            shot = session.send("Page.captureScreenshot", dict(format="webp", quality=90,
                captureBeyondViewport=True, clip=dict(x=left, y=top, width=width, height=width*5//8, scale=720/width)))
            (OUT/f"play-{slug}.webp").write_bytes(base64.b64decode(shot["data"]))
            page.close()
        browser.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", default=ORIGIN, help="Origin serving the projects at their normal paths")
    parser.add_argument("--only", action="append", choices=sorted(TOP), help="Capture this activity (repeatable)")
    args = parser.parse_args()
    capture(args.base, args.only)
