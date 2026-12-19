"""Page-specific share cards from the built, public CoolCode discovery pages."""
import base64
from hashlib import sha256
from html import escape, unescape
import json
import re

ORIGIN = "https://coolcode.ca"
GENERIC = ORIGIN + "/assets/coolcode-share.png"
SECTIONS = {
    "Facts": ("Facts & sources", "#89e1bd"),
    "Questions": ("Questions", "#ffd675"),
    "Quiz": ("Quiz", "#ffd675"),
    "Feed": ("The Feed", "#ffb198"),
    "Topics": ("Topic guide", "#a4d6ff"),
    "Connections": ("Connections", "#cebcff"),
}

# A single offline canvas. Keep the whole question at every size and show
# the first worked example on a guide, without rasterizing the page itself.
RENDER = r"""rows => {
  const canvas = document.createElement("canvas");
  canvas.width = 1200; canvas.height = 630;
  const ctx = canvas.getContext("2d");
  ctx.textBaseline = "middle";
  function fit(text, largest, maxHeight, weight) {
    for (let size=largest; size>=24; size-=2) {
      ctx.font = weight+" "+size+"px Arial, sans-serif";
      const lines = [];
      let line = "";
      for (const word of text.split(/\s+/)) {
        const next = line ? line+" "+word : word;
        if (line && ctx.measureText(next).width>1056) {lines.push(line);line=word;}
        else line=next;
      }
      lines.push(line);
      if (lines.length*size*1.16 <= maxHeight) return {font:ctx.font, step:size*1.16, lines};
    }
    throw Error("Preview text too long for "+text);
  }
  function draw(block, top, colour) {
    ctx.fillStyle=colour; ctx.font=block.font;
    for (const line of block.lines) {
      ctx.fillText(line,72,top+block.step/2,1056);
      top+=block.step;
    }
    return top;
  }
  return rows.map(({title, detail, colour, label}) => {
    ctx.fillStyle="#112f31";ctx.fillRect(0,0,1200,630);
    ctx.fillStyle=colour;ctx.fillRect(0,0,1200,12);
    // A folded page in the section colour.
    ctx.beginPath();ctx.moveTo(1088,12);ctx.lineTo(1200,12);ctx.lineTo(1200,124);ctx.fill();
    ctx.fillStyle="#fff8e7";ctx.beginPath();ctx.moveTo(1088,12);ctx.lineTo(1088,124);ctx.lineTo(1200,124);ctx.fill();
    ctx.font="bold 31px Arial, sans-serif";ctx.fillStyle=colour;
    ctx.fillText("COOLCODE.CA    /    "+label.toUpperCase(),72,85);
    const heading=fit(title,86,293,"bold"), summary=fit(detail,38,146,"normal");
    const height=heading.lines.length*heading.step+summary.lines.length*summary.step+30;
    const bottom=draw(heading,365-height/2,"#fff8e7");
    draw(summary,bottom+30,colour);
    return canvas.toDataURL("image/jpeg",.80).split(",")[1];
  });
}"""


def card_for(head, body, row):
    """Only replace generic previews. Keep custom art and all private routes out."""
    if row["group"] not in SECTIONS or "noindex" in head:
        return None
    images = re.findall(r'<meta\b[^>]*(?:property="og:image"|name="twitter:image")[^>]*>', head)
    if any(f'content="{GENERIC}"' not in tag for tag in images):
        return None
    title = row["title"].removesuffix(" facts and source records")
    description = re.search(r'<meta\s+name="description"\s+content="([^"]+)"', head)
    if not description:
        raise ValueError("Missing public description for " + row["path"])
    detail = unescape(description[1])
    if row["path"].startswith("/facts/questions/") and row["path"] != "/facts/questions/":
        detail = "Read the answer and check the sources."
    elif row["group"] == "Topics" and row["path"] != "/topics/":
        example = re.search(r'<h2><a href="[^"]+">([^<]+)</a>', body)
        if example:
            detail = "Try it  ·  " + unescape(example[1])
    label, colour = SECTIONS[row["group"]]
    return dict(title=title, detail=detail, label=label, colour=colour)


def with_card(head, row, card, image):
    alt = f'{card["label"]} · {card["title"]} · {card["detail"]}'
    # Leave custom Open Graph summaries and every canonical URL intact.
    head = re.sub(r'<meta\b[^>]*(?:property="og:image(?::[^"]+)?"|name="twitter:(?:card|image(?::[^"]+)?)")[^>]*>',
                  "", head)
    fields = {"image": image, "image:type": "image/jpeg", "image:width": "1200",
              "image:height": "630", "image:alt": alt}
    for key, value in (("type", "website"), ("site_name", "CoolCode"),
                       ("title", row["title"]), ("url", ORIGIN + row["path"]),
                       ("description", card["detail"])):
        if f'property="og:{key}"' not in head:
            fields[key] = value
    tags = [f'<meta property="og:{key}" content="{escape(value)}">' for key, value in fields.items()]
    tags += ['<meta name="twitter:card" content="summary_large_image">',
             f'<meta name="twitter:image" content="{image}">',
             f'<meta name="twitter:image:alt" content="{escape(alt)}">']
    return head.rstrip() + "\n" + "\n".join(tags) + "\n"


def render_guide_previews(site, browser):
    pages = json.loads((site / "assets/site-pages.json").read_text(encoding="utf-8"))
    pending = []
    for row in pages.values():
        if row["group"] not in SECTIONS:
            continue
        path = site / row["path"].strip("/") / "index.html"
        head, _, body = path.read_text(encoding="utf-8").partition("</head>")
        card = card_for(head, body, row)
        if card:
            pending.append((path, head, body, row, card))
    folder = site / "assets/guide-previews"
    folder.mkdir(exist_ok=True)
    page = browser.new_page()
    for start in range(0, len(pending), 20):
        batch = pending[start:start + 20]
        images = page.evaluate(RENDER, [item[-1] for item in batch])
        for (path, head, body, row, card), encoded in zip(batch, images, strict=True):
            jpeg = base64.b64decode(encoded, validate=True)
            if not jpeg.startswith(b"\xff\xd8") or not jpeg.endswith(b"\xff\xd9"):
                raise ValueError("Invalid preview for " + row["path"])
            asset = folder / (sha256(jpeg).hexdigest()[:16] + ".jpg")
            asset.write_bytes(jpeg)
            image = ORIGIN + "/" + asset.relative_to(site).as_posix()
            path.write_text(with_card(head, row, card, image) + "</head>" + body, encoding="utf-8")
    page.close()
    print(f"Rendered {len(pending)} discovery page previews.")
