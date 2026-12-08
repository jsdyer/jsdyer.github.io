"""Keep the dated NASA APOD entry, its image and its creator credit together."""

from datetime import date
from html import escape
from html.parser import HTMLParser
import json, re
from urllib.parse import urlsplit, urlunsplit
from urllib.request import Request, urlopen

FEED = "https://science.nasa.gov/wp-json/wp/v2/apod-basic"
HOME = "https://science.nasa.gov/apod/"


class Words(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts = []

    def handle_data(self, data):
        self.parts.append(data)

    def handle_starttag(self, tag, attrs):
        if tag in ("br", "p", "div"):
            self.parts.append(" ")


def plain(value):
    parser = Words()
    parser.feed(value or "")
    parser.close()
    return " ".join("".join(parser.parts).split())


def nasa(url):
    try:
        u = urlsplit(url or "")
        return (
            u.scheme == "https"
            and u.netloc.lower().endswith(".nasa.gov")
            and not any(c in url for c in "\\ \r\n\t")
            and not u.username
            and not u.password
        )
    except (TypeError, ValueError):
        return False


def edition(row):
    day = date.fromisoformat(row["date"]).isoformat()
    page = row.get("permalink") or row.get("url")
    title = plain(row["title"])
    if (
        not title
        or not nasa(page)
        or not urlsplit(page).path.startswith("/image-article/")
    ):
        raise ValueError("Missing dated NASA page")
    credit = plain(row.get("credit")) or plain(row.get("copyright"))
    video = row.get("media_type") == "video"
    photo = ""
    # basic_html can refer to a different object. Never use its embedded images.
    original = row.get("hdurl")
    if row.get("media_type") == "image" and credit and nasa(original):
        u = urlsplit(original)
        if re.search(r"\.(jpe?g|png|webp|gif)$", u.path, re.I):
            photo = (
                urlunsplit(u._replace(query="w=1050&fit=clip"))
                if u.hostname == "assets.science.nasa.gov"
                and u.path.startswith("/dynamicimage/")
                else original
            )
    return dict(
        date=day, title=title, page=page, credit=credit, video=video, photo=photo
    )


def refresh(previous):
    try:
        with urlopen(
            Request(
                FEED, headers={"User-Agent": "CoolCode.ca Astronomy Picture of the Day"}
            ),
            timeout=25,
        ) as response:
            raw = json.loads(response.read(4000001))
        fresh = [
            edition(x) for x in raw if x.get("date", "") <= date.today().isoformat()
        ]
        if not fresh:
            raise ValueError("No APOD entries")
        by_date = {x["date"]: x for x in [*previous, *fresh]}
        return [by_date[d] for d in sorted(by_date, reverse=True)[:14]]
    except (OSError, ValueError, TypeError, KeyError, AttributeError) as exc:
        print("::warning::Keeping the last dated APOD selection. " + str(exc)[:140])
        return previous


def render(entries):
    e = escape
    rows = [
        x
        for x in entries
        if nasa(x.get("page")) and (not x.get("photo") or nasa(x["photo"]))
    ]
    r = (
        rows[0]
        if rows
        else dict(
            title="Explore the APOD archive",
            date="",
            page=HOME,
            credit="",
            photo="",
            video=False,
        )
    )
    action = "Watch the video at NASA ↗" if r["video"] else "Open this APOD at NASA ↗"
    media = (
        f'<img loading="lazy" referrerpolicy="no-referrer" src="{e(r["photo"])}" alt="{e(r["title"])}">'
        if r["photo"]
        else action
    )
    label = (
        date.fromisoformat(r["date"]).strftime("%B %d, %Y").replace(" 0", " ")
        if r["date"]
        else ""
    )
    return f"""<section id="astronomy" aria-labelledby="astro-heading" data-no-print data-editions="{e(json.dumps(rows,ensure_ascii=False,separators=(',',':')))}">
    <figure><a id="astro-photo" href="{e(r["page"])}">{media}</a>
    <figcaption>{e(r["credit"])}</figcaption></figure>
    <div class="astro-copy">
      <h2 id="astro-heading"><a href="{HOME}">NASA · Astronomy Picture of the Day (APOD)</a></h2>
      <div aria-live="polite" aria-atomic="true"><h3 id="astro-title">{e(r["title"])}</h3>
      <p id="astro-summary">{label}</p><a id="astro-story" href="{e(r["page"])}">{action}</a></div>
      <label hidden>Browse APOD dates <select id="astro-days"></select></label>
      <p class="astro-more"><a href="/nasa/">NASA Overhead →</a> Check Canadian aurora forecasts, asteroid flybys and solar activity.</p>
    </div></section>"""
