"""After the offline build, render unsigned social cards with the existing CI Chromium.

Run python3 scripts/render_postcard_previews.py before packaging dist/. The maker
keeps its direct editor links until every preview has been produced successfully.
Postcards use only published facts and the four public scenes. Discovery cards
use public page headings, descriptions and guide examples.
"""
import argparse
import base64
from hashlib import sha256
from html import escape
from pathlib import Path
import re
from urllib.parse import quote, urlsplit

from home_routes import keep_bookmark
from render_guide_previews import render_guide_previews

ROOT = Path(__file__).resolve().parents[1]
ORIGIN = "https://coolcode.ca"
BASE = "/fact-postcards/"
MARKER = "<!-- POSTCARD_PREVIEWS -->"

# Keep the same canvas illustration, including the stamp. Set the fact again at
# the wider preview aspect ratio so the source survives a landscape crop.
RENDER = r"""rows => {
  const card = document.getElementById('pc-card');
  if (document.getElementById('pc-note').value) throw Error('Expected a blank note');
  const out = document.createElement('canvas');
  out.width=1200; out.height=630;
  const ctx=out.getContext('2d');
  ctx.drawImage(card,0,0,1800,520,0,0,1200,347);
  function lines(text) {
    const result=[];
    let line='';
    for(const word of text.trim().split(/\s+/u)) {
      const next=line ? line+' '+word : word;
      if(ctx.measureText(next).width>1104 && line) {result.push(line);line=word;}
      else line=next;
    }
    return [...result,line];
  }
  return rows.map(row=>{
    ctx.fillStyle='#fff7df';ctx.fillRect(0,347,1200,283);
    ctx.fillStyle='#396251';ctx.font='bold 22px Arial';
    ctx.fillText(row.topic.toUpperCase(),48,391,880);
    ctx.textAlign='right';ctx.fillText('COOLCODE.CA',1152,391);ctx.textAlign='left';
    ctx.fillStyle='#173832';
    for(let size=46;size>=24;size--) {
      ctx.font=size+'px Georgia, serif';
      const wrapped=lines(row.fact), height=size*1.13;
      if(wrapped.length*height>153) {
        if(size===24) throw Error('Preview text too long for '+row.id);
        continue;
      }
      const start=479-(wrapped.length-1)*height/2+size*.31;
      wrapped.forEach((line,i)=>ctx.fillText(line,48,start+i*height,1104));
      break;
    }
    ctx.fillStyle='#a9b39e';ctx.fillRect(48,563,1104,1);
    ctx.fillStyle='#396251';ctx.font='23px Arial';
    ctx.fillText('Source · '+row.publisher,48,602,1104);
    return out.toDataURL('image/jpeg',.91).split(',')[1];
  });
}"""


def tags(url, title, description, image, alt):
    fields = {"type": "website", "site_name": "CoolCode.ca", "url": url,
              "title": title, "description": description, "image": image,
              "image:type": "image/jpeg", "image:width": "1200", "image:height": "630", "image:alt": alt}
    twitter = {"card": "summary_large_image", "title": title, "description": description,
               "image": image, "image:alt": alt}
    return "\n".join([f'<meta property="og:{key}" content="{escape(value)}">' for key, value in fields.items()] +
                     [f'<meta name="twitter:{key}" content="{escape(value)}">' for key, value in twitter.items()])


def publish(folder, row, scene, label, jpeg):
    if not jpeg.startswith(b"\xff\xd8") or not jpeg.endswith(b"\xff\xd9"):
        raise ValueError("Expected a JPEG preview")
    slug = f"share/{row['id']}/{scene}/"
    target = folder / slug
    target.mkdir(parents=True, exist_ok=True)
    name = f"card-{sha256(jpeg).hexdigest()[:12]}.jpg"
    (target / name).write_bytes(jpeg)
    url = ORIGIN + BASE + slug
    title = row["title"] + " · CoolCode.ca"
    alt = label + " illustration. " + row["fact"] + " Source · " + row["publisher"]
    metadata = tags(url, title, row["fact"], url + name, alt)
    edit = BASE + "?fact=" + quote(row["id"]) + "&amp;scene=" + quote(scene)
    html = f"""<!doctype html>
<html lang="en-CA">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="robots" content="noindex,nofollow,noarchive">
<meta name="referrer" content="no-referrer">
<title>{escape(title)}</title>
{metadata}
<link rel="icon" href="/assets/favicon.svg">
<style>
body{{margin:0;background:#f6f5ee;color:#173832;font:1rem/1.5 system-ui,sans-serif}}
main{{max-width:56rem;margin:2rem auto;padding:0 1rem}}
h1{{font:700 clamp(1.7rem,5vw,2.6rem)/1.12 Georgia,serif;margin:.6em 0}}
img{{display:block;width:100%;height:auto;box-shadow:0 4px 14px #0002}}
a{{color:#175448;text-underline-offset:.2em}}
nav{{display:flex;align-items:center;flex-wrap:wrap;gap:1rem;margin:1.5rem 0}}
nav a:first-child{{background:#173832;color:white;border-radius:.35rem;padding:.7rem 1rem}}
</style>
</head>
<body><main>
<a href="/">CoolCode.ca</a> · Fact postcards
<h1>{escape(row['title'])}</h1>
<img src="{name}" width="1200" height="630" alt="{escape(alt)}">
<nav aria-label="Postcard">
<a href="{edit}">Add a note, save or send this card</a>
<a href="{escape(row['permalink'])}">Check the evidence</a>
<a href="{BASE}">Make another postcard</a>
</nav>
</main></body></html>
"""
    (target / "index.html").write_text(html, encoding="utf-8")
    return url + name, alt


def render(site, browser):
    folder = site / BASE.strip("/")
    page_path = folder / "index.html"
    html = page_path.read_text(encoding="utf-8")
    if html.count(MARKER) != 1:
        raise ValueError("Start with a fresh python3 scripts/build.py")
    page = browser.new_page()

    def local(route):
        url = urlsplit(route.request.url)
        path = (site / url.path.lstrip("/")).resolve()
        if url.netloc != "coolcode.ca" or not path.is_relative_to(site.resolve()):
            return route.abort()
        if path.is_dir():
            path /= "index.html"
        if not path.is_file():
            return route.abort()
        return route.fulfill(path=path)

    # Resolve every resource against the built files. No public requests.
    page.route("**/*", local)
    page.goto(ORIGIN + BASE)
    page.wait_for_selector("#pc-save")
    data = page.eval_on_selector("#pc-data", "node=>JSON.parse(node.textContent)")
    rows = data["rows"]
    scenes = page.locator("#pc-scene input").evaluate_all(
        "nodes=>nodes.map(node=>[node.value,node.parentElement.textContent.trim(),node.checked])")
    if not rows or not scenes or not all(re.fullmatch("[a-z0-9_-]+", key)
                                        for key in [row["id"] for row in rows] + [s[0] for s in scenes]):
        raise ValueError("Missing or invalid preview identifiers")
    sample = None
    for scene, label, initial in scenes:
        page.locator(f'#pc-scene input[value="{scene}"]').check()
        for offset in range(0, len(rows), 20):
            batch = rows[offset:offset + 20]
            images = page.evaluate(RENDER, batch)
            for row, image in zip(batch, images, strict=True):
                result = publish(folder, row, scene, label, base64.b64decode(image, validate=True))
                if initial and row["id"] == data["start"]:
                    sample = result
    if not sample:
        raise ValueError("Missing default preview")
    meta = tags(ORIGIN + BASE, "Send a little curiosity · CoolCode.ca",
                "Choose a Canadian discovery, illustrate a postcard and send it to a friend.", *sample)
    meta += '\n<meta name="coolcode-postcard-previews" content="ready">'
    page_path.write_text(html.replace(MARKER, meta), encoding="utf-8")
    # These pages and their images are created after the main build.
    for current in folder.rglob('*'):
        if current.is_file():
            keep_bookmark(site / 'v2' / current.relative_to(site), current, site)
    page.close()
    print(f"Rendered {len(rows) * len(scenes)} unsigned postcard previews.")


if __name__ == "__main__":
    from playwright.sync_api import sync_playwright
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--site", type=Path, default=ROOT / "dist")
    parser.add_argument("--chromium", help="Optional local Chromium executable")
    args = parser.parse_args()
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=args.chromium)
        render(args.site.resolve(), browser)
        render_guide_previews(args.site.resolve(), browser)
        browser.close()
