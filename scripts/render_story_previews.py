"""Render the Cabinet's own cover art and titles as static social link previews."""
import argparse
from html import escape
from pathlib import Path

from playwright.sync_api import sync_playwright
from curiosity import EXHIBITS

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--chromium", help="Optional path to a local Chromium executable")
    args = parser.parse_args()
    with sync_playwright() as engine:
        browser = engine.chromium.launch(executable_path=args.chromium)
        page = browser.new_page(viewport={"width": 1200, "height": 630})
        for key, item in EXHIBITS.items():
            art = (ROOT / "assets" / f"cab-{key}.svg").read_text()
            page.set_content(f"""<!doctype html><meta charset="utf-8"><style>
              body {{margin:0;background:#14263a;color:#fff8eb}}
              svg {{display:block;width:1200px;height:440px}}
              p {{font:bold 23px sans-serif;color:#ffcb75;letter-spacing:2px;margin:30px 42px 14px}}
              h1 {{font:bold 54px/1.06 Georgia,serif;margin:0 42px}}
              </style>{art}<p>COOLCODE.CA &nbsp; / &nbsp; THE CURIOSITY CABINET</p>
              <h1>{escape(item.title)}</h1>""")
            page.evaluate("""() => {
              const title = document.querySelector('h1');
              for (let size = 54; title.scrollHeight > 104 && size >= 40; size--)
                title.style.fontSize = size + 'px';
            }""")
            if page.locator("h1").bounding_box()["y"] + page.locator("h1").bounding_box()["height"] > 612:
                raise ValueError(f"Shorten the cover title for {key}")
            page.screenshot(path=ROOT / "assets" / f"cab-{key}.png")
        browser.close()


if __name__ == "__main__":
    main()
