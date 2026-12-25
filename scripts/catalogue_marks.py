"""Rebuild the optional directory and finder artwork after changing tool favicons.

Run python scripts/catalogue_marks.py with Pillow, Playwright and Chromium installed.
Review assets/catalogue-marks.webp and commit both generated assets. The normal
offline build just copies them. --local accepts a JSON map of tool IDs to local
image paths, useful when previewing a coordinated release before publication.
--append reads only new icons. Omit it to refresh or retire existing artwork.
"""
import argparse
import base64
import hashlib
import io
import json
import math
import re
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.request import urlopen
from mark_registry import sources, GROUPS, group_icon

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "assets"


def grid(length):
    cols = math.ceil(math.sqrt(length))
    return cols, math.ceil(length / cols)


def previous_keys(css, raw, paths):
    # CSS positions also describe the layout after earlier additions.
    entries = re.findall(
        r'^(?:\[data-tool-id="([^"]+)"\]|:where\(\[data-finder-kind(?:="([^"]+)")?\]\))'
        r'.*?--cc-pos:([\d.]+)% ([\d.]+)%', css, re.M)
    entries.sort(key=lambda row: (float(row[3]), float(row[2])))
    keys = [tool or "@" + (kind or "site") for tool, kind, _, _ in entries if kind != "facts"]
    if (not keys or not set(keys) <= set(paths)
            or any("@" + name not in keys for name in (*GROUPS, "site"))
            or stylesheet(keys, raw) != css):
        raise ValueError("Existing icons or sheet changed. Rebuild without --append.")
    return keys


def main():
    from PIL import Image
    from playwright.sync_api import sync_playwright
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--local", type=Path)
    parser.add_argument("--append", action="store_true", help="Reuse existing artwork and fetch only new icons")
    args = parser.parse_args()
    local = json.loads(args.local.read_text()) if args.local else {}
    paths = sources()
    tools = json.loads((ROOT / "data/tools.json").read_text())
    expected = {t["id"] for t in tools if t["access"] == "browser"}
    if expected != set(paths):
        raise ValueError("Check missing or retired icons: " + str(sorted(expected ^ set(paths))))
    paths.update({"@" + kind: group_icon(kind) for kind in (*GROUPS, "site")})

    def image(key):
        path = paths[key]
        if key in local:
            raw = Path(local[key]).read_bytes()
        elif path.startswith("/assets/") or path == "/favicon.svg":
            raw = (ROOT / path.lstrip("/")).read_bytes()
        else:
            with urlopen("https://coolcode.ca" + path, timeout=35) as response:
                raw = response.read()
        kind = path.split("?")[0].split(".")[-1]
        return "data:image/" + ("svg+xml" if kind == "svg" else kind) + ";base64," + base64.b64encode(raw).decode()

    keys = []
    if args.append:
        raw = (ASSETS / "catalogue-marks.webp").read_bytes()
        keys = previous_keys((ASSETS / "catalogue-marks.css").read_text(), raw, paths)
        if len(keys) == len(paths):
            print("No new marks")
            return
        old = Image.open(io.BytesIO(raw)).convert("RGBA")
        old_cols, old_rows = grid(len(keys))
        if old.size != (old_cols * 56, old_rows * 56):
            raise ValueError("Existing sheet dimensions changed. Rebuild without --append.")
    additions = [key for key in paths if key not in keys]
    with ThreadPoolExecutor(6) as pool:
        images = list(pool.map(image, additions))
    icons = [src for src, key in zip(images, additions) if key in expected]
    if len(set(icons)) != len(icons):
        raise ValueError("Two browser tools have identical artwork")
    cols, rows = grid(len(paths))
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page()
        encoded = page.evaluate("""async ([images,cols,rows])=>{
          const canvas=document.createElement('canvas'), size=56;
          canvas.width=cols*size; canvas.height=rows*size;
          const ctx=canvas.getContext('2d');
          await Promise.all(images.map(async (src,i)=>{
            const img=new Image(); img.src=src; await img.decode();
            ctx.drawImage(img,(i%cols)*size+2,Math.floor(i/cols)*size+2,size-4,size-4);
          }));
          return canvas.toDataURL('image/png').split(',')[1];
        }""", [images,cols,rows])
        browser.close()
    # The small flat illustrations compress better with a shared palette.
    sheet = Image.open(io.BytesIO(base64.b64decode(encoded))).convert("RGBA")
    packed = io.BytesIO()
    if args.append:
        # Repack the grid when it grows, preserving existing pixels exactly.
        combined = Image.new("RGBA", sheet.size)
        rendered = set()
        for i, key in enumerate(keys + additions):
            source, stride, j = (old, old_cols, i) if i < len(keys) else (sheet, cols, i - len(keys))
            x, y = j % stride * 56, j // stride * 56
            tile = source.crop((x, y, x + 56, y + 56))
            if key in expected:
                digest = hashlib.sha256(tile.tobytes()).digest()
                if i >= len(keys) and digest in rendered:
                    raise ValueError(f"{key} duplicates an existing icon")
                rendered.add(digest)
            combined.paste(tile, (i % cols * 56, i // cols * 56))
        sheet = combined
    else:
        sheet = sheet.quantize(colors=256, dither=Image.Dither.NONE)
    sheet.save(packed, "WEBP", lossless=True, method=6)
    raw = packed.getvalue()
    (ASSETS / "catalogue-marks.webp").write_bytes(raw)
    (ASSETS / "catalogue-marks.css").write_text(stylesheet(keys + additions, raw))
    print(f"{len(paths)} marks, {len(raw)} bytes")


def stylesheet(keys, raw):
    expected = {key for key in keys if not key.startswith("@")}
    cols, rows = grid(len(keys))
    digest = hashlib.sha256(raw).hexdigest()[:12]
    def position(key):
        i = keys.index(key)
        x = 100*(i%cols)/max(1,cols-1)
        y = 100*(i//cols)/max(1,rows-1)
        return f'--cc-pos:{x:.6f}% {y:.6f}%'

    css = ['/* Generated by scripts/catalogue_marks.py */',
           ':where([data-finder-kind]){' + position('@site') + '}',
           '#matches a[data-finder-kind]{position:relative;padding-left:52px}',
           '#matches a[data-finder-kind]::before{position:absolute;left:10px;top:12px;width:32px;height:32px}',
           '.direct-pages a[data-finder-kind]::before{display:inline-block;width:1.6rem;height:1.6rem;margin-right:.55rem;vertical-align:middle}',
           '.tool-group li[data-tool] .tool-icon::before{width:100%;height:100%}',
           '[data-featured-card] .cover .tool-icon::before{width:3.5rem;height:3.5rem}',
           '.tool-group li[data-tool] .tool-icon::before,[data-featured-card] .tool-icon::before,'
           '#matches a[data-finder-kind]::before,.direct-pages a[data-finder-kind]::before,.dir-mark,.finder-preview'
           f'{{content:"";mask:none;background:url(catalogue-marks.webp?v={digest}) var(--cc-pos,0% 0%)/{cols*100}% {rows*100}% no-repeat}}']
    for kind in GROUPS:
        css.append(f':where([data-finder-kind="{kind}"])' + '{' + position('@'+kind) + '}')
    css.append(':where([data-finder-kind="facts"]){' + position('@fact') + '}')
    for key in sorted(expected):
        css.append(f'[data-tool-id="{key}"],[data-featured-card="{key}"],[data-finder-tool="{key}"]'
                   + '{' + position(key) + '}')
    css.append('[data-tool][data-access="install"],[data-finder-kind="install"]{' + position('@install') + '}')
    return "\n".join(css) + "\n"


if __name__ == "__main__":
    main()
