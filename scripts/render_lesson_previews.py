"""Run after scripts/build.py to refresh the four How Canada Works cover diagrams."""
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from xml.etree import ElementTree as ET

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "assets/how-canada-works/previews"
LESSONS = ("applianceplate", "fibrefloor", "riversection", "marginlab")


def render(page, base, lesson):
    page.goto(f"{base}/topics/how-canada-works/{lesson}/")
    page.wait_for_selector("#result strong")
    # Keep the actual default diagram, including the packet's position. Export text
    # styles since the stylesheet of the parent page cannot reach inside an image.
    markup = page.locator("#scene").evaluate("""svg => {
      for (const node of svg.querySelectorAll('text')) {
        const css = getComputedStyle(node);
        node.setAttribute('style', 'font:'+css.font+';letter-spacing:'+css.letterSpacing+';fill:'+css.fill);
      }
      const offset = (516 - svg.viewBox.baseVal.height) / 2;
      return '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 600 516" width="600" height="516">' +
        '<rect width="600" height="516" fill="#11263a"/>' +
        '<g transform="translate(20 '+offset+')">'+svg.innerHTML+'</g></svg>';
    }""")
    ET.register_namespace("", "http://www.w3.org/2000/svg")
    image = ET.fromstring(markup)
    if any(node.tag.split("}")[-1] in {"script", "foreignObject", "image"} for node in image.iter()):
        raise ValueError("Expected a self-contained diagram")
    ET.indent(image)
    (OUTPUT / f"{lesson}.svg").write_text(ET.tostring(image, encoding="unicode") + "\n")


if __name__ == "__main__":
    OUTPUT.mkdir(parents=True, exist_ok=True)
    handler = partial(SimpleHTTPRequestHandler, directory=ROOT / "dist")
    with ThreadingHTTPServer(("127.0.0.1", 0), handler) as server:
        Thread(target=server.serve_forever, daemon=True).start()
        base = f"http://127.0.0.1:{server.server_port}"
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            page = browser.new_page(reduced_motion="reduce", locale="en-CA")
            page.route("**/*", lambda r: r.continue_() if r.request.url.startswith(base + "/") else r.abort())
            for lesson in LESSONS:
                render(page, base, lesson)
            browser.close()
        server.shutdown()
