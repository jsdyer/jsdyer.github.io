"""Capture whole diagrams from built sibling checkouts for How Canada Works.

With the five sibling dist directories built, run this script and review the
cards before committing. No network or third-party image service is needed.
"""
from contextlib import ExitStack
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "assets/how-canada-works/previews"
CARDS = [
    ("labnextdoor", "sciencearcade/labnextdoor", "#diagram", ".frame"),
    ("measuredhere", "measuredhere", "#diagram", ".frame"),
    ("canadian78s", "charttimemachine/canadian78s", ".deck svg", ".frame"),
    ("wheel", "maplegarage", ".wheels", "#wheel .band"),
    ("rinkweather", "rinkweather", "#cards article", "#cards article"),
]


def capture(browser, name, repo, selector, background):
    project, _, section = repo.partition("/")
    folder = ROOT.parent / project / "dist" / section
    if not (folder / "index.html").is_file():
        raise ValueError(f"Build {repo} before capturing previews")
    handler = partial(SimpleHTTPRequestHandler, directory=folder)
    with ThreadingHTTPServer(("127.0.0.1", 0), handler) as server, ExitStack() as stack:
        Thread(target=server.serve_forever, daemon=True).start()
        stack.callback(server.shutdown)
        base = f"http://127.0.0.1:{server.server_port}/"
        page = browser.new_page(viewport={"width": 1240, "height": 900}, device_scale_factor=1.5,
                                reduced_motion="reduce", locale="en-CA")
        page.route("**/*", lambda r: r.continue_() if r.request.url.startswith(base) else r.abort())
        page.goto(base)
        item = page.locator(selector).first
        item.wait_for()
        if name in ("labnextdoor", "measuredhere", "wheel"):
            page.locator(selector + " text, " + selector + " path").first.wait_for(state="attached")
        if name == "rinkweather":
            page.locator("#cards .calendar").first.wait_for()
        item.evaluate("""(node, background) => {
          const colour = getComputedStyle(document.querySelector(background)).backgroundColor;
          const cover = document.createElement('div');
          cover.id = 'cover';
          cover.style.cssText = 'display:grid;place-items:center;width:600px;height:420px;background:'+colour;
          const picture = node.cloneNode(true);
          picture.style.cssText = 'width:550px;max-width:none;max-height:none;margin:0';
          if (picture.matches('article')) {
            // Keep one named calendar and its day labels together.
            for (const child of [...picture.children])
              if (!child.matches('small,h3,.calendar')) child.remove();
          }
          if (node.id === 'diagram' && node.getAttribute('viewBox') === '0 0 500 310')
            cover.style.background = '#201f42';
          if (node.matches('.wheels'))
            for (const label of picture.querySelectorAll('strong,small')) label.style.color = '#ffffff';
          cover.append(picture);
          document.body.replaceChildren(cover);
          const box = picture.getBoundingClientRect();
          picture.style.transform = 'scale('+ Math.min(1, 380/box.height, 554/box.width) +')';
        }""", background)
        page.locator("#cover").screenshot(path=OUTPUT / f"{name}.png", animations="disabled")
        page.close()


if __name__ == "__main__":
    OUTPUT.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        for card in CARDS:
            capture(browser, *card)
        browser.close()
