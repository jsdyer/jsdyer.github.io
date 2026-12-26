"""A finite collection of HTTP field cards for the passive crawl study."""
from datetime import date, datetime, timedelta, timezone
from email.utils import format_datetime
from html import escape
import json

ROOT = "/crawl-study/"
FIXED = date(2026, 12, 14)
GROUPS = ("links", "map", "both", "forward", "reverse", "changing", "stable",
          "allowed", "excluded", "html", "json")
# In edition 1, card numbers also select hours 00..23 UTC. Keep assignments stable.
# Status, label, section of RFC 9110 (except 429), meaning, example, detail.
CARDS = (
    (200, "OK", "15.3.1", "The request succeeded.",
     "A reader opens a timetable and gets the whole page.",
     "A successful HEAD request can give the size of a page without sending its contents."),
    (201, "Created", "15.3.2", "The request created at least one new resource.",
     "A photo upload creates a new album entry.",
     "The Location header can point to the new entry so the app can open it."),
    (202, "Accepted", "15.3.3", "The server accepted work that is still pending.",
     "A video editor adds your export to its queue.",
     "The export could still fail. Look for a progress link in the reply."),
    (204, "No Content", "15.3.5", "The operation succeeded and the reply ends after its headers.",
     "A map saves your preferred units and leaves the view alone.",
     "An app expecting JSON needs to skip parsing this empty response."),
    (206, "Partial Content", "15.3.7", "The server is sending one or more requested ranges.",
     "A podcast app resumes halfway through a download.",
     "For a single chunk, Content-Range shows exactly where it fits in the original."),
    (301, "Moved Permanently", "15.4.2", "The resource has a permanent new address.",
     "A library changes its catalogue URL and points old bookmarks there.",
     "A client may change POST to GET when following this redirect. A 308 preserves the method."),
    (302, "Found", "15.4.3", "The resource is temporarily available at a different address.",
     "A conference homepage sends readers to the live schedule for the weekend.",
     "Keep the original bookmark. A later visit may lead somewhere else."),
    (303, "See Other", "15.4.4", "A separate resource has a response to the original request.",
     "After a form submission, a browser opens a receipt with GET.",
     "Reloading the receipt repeats the GET, so the browser can avoid resubmitting the form."),
    (304, "Not Modified", "15.4.5", "A conditional request found an existing copy still usable.",
     "A browser checks a cached logo and reuses its own copy.",
     "A request still reached a server, even though the logo bytes did not travel again."),
    (307, "Temporary Redirect", "15.4.8", "A temporary redirect keeps the original request method.",
     "A service moves uploads to a second host during maintenance.",
     "An automatically redirected PUT is still a PUT at the new destination."),
    (308, "Permanent Redirect", "15.4.9", "A permanent redirect keeps the original request method.",
     "An API moves its submission endpoint to a new path for good.",
     "An automatically redirected POST stays a POST. This matters when a form has a body."),
    (400, "Bad Request", "15.5.1", "The server believes the request itself has a problem.",
     "A data importer receives JSON with a missing closing bracket.",
     "The same request may fail again until the sender fixes its formatting."),
    (401, "Unauthorized", "15.5.2", "The request lacks valid authentication credentials.",
     "A calendar app tries to sync after its session expires.",
     "The WWW-Authenticate header tells the client which authentication challenge to answer."),
    (403, "Forbidden", "15.5.4", "The server understood the request and refused it.",
     "A team member with read access tries to edit a shared file.",
     "A successful sign-in can still lead here when an account lacks editing rights."),
    (404, "Not Found", "15.5.5", "The server found no current representation or chose not to disclose one.",
     "A reader follows an old link to a missing event page.",
     "The code alone cannot say whether the page ever existed or will return."),
    (405, "Method Not Allowed", "15.5.6", "The server knows this method but the resource does not support it.",
     "An app tries to POST a comment to a read-only feed.",
     "The Allow header lists methods that the resource currently supports."),
    (410, "Gone", "15.5.11", "The resource is unavailable and the change is likely permanent.",
     "A publisher retires an expired giveaway page.",
     "This is a stronger signal to remove old links than a 404."),
    (416, "Range Not Satisfiable", "15.5.17", "The server cannot serve the requested range.",
     "A download resumes past the end of a file that has since shrunk.",
     "For a byte request, Content-Range can reveal the current file length."),
    (429, "Too Many Requests", "4", "The sender exceeded a request rate limit.",
     "A timetable app polls the departures feed too frequently.",
     "Retry-After can suggest when to try again. The code alone does not identify a bot."),
    (500, "Internal Server Error", "15.6.1", "An unexpected server condition stopped the request.",
     "A report generator encounters an unhandled error while exporting a chart.",
     "The status gives no diagnosis. Operators need more evidence to find the cause."),
    (501, "Not Implemented", "15.6.2", "The server lacks the functionality needed for this request.",
     "A client sends a method the server does not recognize.",
     "Compare 405, where the server knows the method but the selected resource disallows it."),
    (502, "Bad Gateway", "15.6.3", "A gateway received an invalid reply from another server.",
     "A proxy gets a malformed response from the service behind it.",
     "A gateway can be reachable even while the service behind it is having trouble."),
    (503, "Service Unavailable", "15.6.4", "The server is temporarily unable to handle the request.",
     "A museum pauses its ticket store for scheduled maintenance.",
     "Retry-After may indicate a reopening time. Heavy traffic is only one possible cause."),
    (504, "Gateway Timeout", "15.6.5", "A gateway waited too long for an upstream response.",
     "A trip planner times out waiting for a route calculation.",
     "The calculation may still finish after the gateway has given up waiting."),
)


def route(group, number):
    return f"{ROOT}{group}/{number:02d}" + (".json" if group == "json" else "/")


def sitemap_routes():
    return {ROOT} | {route(group, number) for group in ("both", "map")
                     for number in range(1, len(CARDS) + 1)}


def page(title, body, indexed=False):
    policy = '' if indexed else '<meta name="robots" content="noindex">'
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{escape(title)} · CoolCode</title>{policy}
<link rel="icon" href="/favicon.svg"><link rel="stylesheet" href="{ROOT}study.css">
<script defer src="/assets/tool-finder.js" referrerpolicy="no-referrer"></script></head>
<body><main>{body}</main><footer><a href="/">CoolCode</a> · By Jeffrey Dyer</footer></body></html>
"""


def paired(left, right):
    """Counterbalance which member of each pair a crawler encounters first."""
    rows = []
    for number, (code, label, *_) in enumerate(CARDS, 1):
        pair = (left, right) if number % 2 else (right, left)
        links = "".join(f'<a href="{route(group, number)}" aria-label="{name} {code}">{name}</a>'
                        for group, name in pair)
        rows.append(f'<li><strong>{code} <span>{label}</span></strong>{links}</li>')
    return '<ul>' + "".join(rows) + '</ul>'


def ordered(group):
    numbers = range(1, len(CARDS) + 1)
    items = "".join(f'<a href="{route(group, n)}" aria-label="{group} card {n}">{n:02d}</a>'
                    for n in (numbers if group == "forward" else reversed(numbers)))
    return f'<h3>{group.title()}</h3><div class="order">{items}</div>'


def directory(monday):
    return page("Crawl study · HTTP field cards", f"""
<header><small>CoolCode / Crawl study</small><h1>Which pages do robots find?</h1>
<p>Each card explains an HTTP status code. Try <b>304</b> to see how a logo can count as a request without being downloaded again.</p>
<p>We offer the same 24 subjects in different ways and compare requests recorded by Cloudflare. You can open any card. Your visit can appear in the totals, too.</p>
<p><a href="/robotwatch/#experiments">Compare crawlers in Robot Watch</a> · <a href="/observatory/#experiments">See changes over time in Observatory</a></p>
<nav aria-label="Study sections"><a href="#airports">Airports</a><a href="#discovery">Discovery</a><a href="#order">Link order</a><a href="#revisits">Revisits</a><a href="#format">File type</a><a href="#rules">Robots.txt</a></nav></header>
<section id="airports"><small>01 / In the wild</small><h2>What happened at the airports?</h2>
<p>Compare the airport pages crawlers reached with those listed in the sitemap. Links, other sites and older copies of the sitemap can all offer clues. A missing request alone cannot tell us what a crawler knew. <a href="/robotwatch/#experiments">Explore the comparison</a>.</p></section>
<section id="discovery"><small>02 / Discovery</small><h2>Links, sitemap or both?</h2>
<p>Start with the short definition or try a field note. The field notes appear in both this list and the sitemap.
A third set of examples appears only in the <a href="/sitemap-pages.xml">pages sitemap</a>. Search that file for <code>crawl-study/map</code>.</p>
{paired(("links", "Link only"), ("both", "Both"))}</section>
<section id="order"><small>03 / Order</small><h2>Does the first link get a head start?</h2>
<p>Two decks of the same 24 quizzes run in opposite directions in the HTML. A crawler may queue links, fetch several at once or put them in a new order.</p>
{ordered("forward")}{ordered("reverse")}</section>
<section id="revisits"><small>04 / Freshness</small><h2>Does a change earn a return visit?</h2>
<p>Each card converts one hour of Monday into a web date and a Unix timestamp. The fixed deck uses {FIXED}. The weekly deck uses the Monday of the latest site build, {monday} UTC. The address stays the same.</p>
{paired(("stable", "Fixed"), ("changing", "Weekly"))}</section>
<section id="format"><small>05 / Format</small><h2>Page or data file?</h2>
<p>Each pair has the same definition, example, field note and source. The web page is designed for reading. The JSON file holds those fields for software to use.</p>
{paired(("html", "HTML"), ("json", "JSON"))}</section>
<section id="rules"><small>06 / Crawler instructions</small><h2>Does a request follow the rule?</h2>
<p>Both sets are public. Our <a href="/robots.txt">robots.txt</a> asks crawlers to leave the excluded set alone. A person can open it, a bot may have an older rule, and a reported bot name can be misleading.</p>
{paired(("allowed", "Allowed"), ("excluded", "Excluded"))}</section>
<p>Each group has a fixed end. All the status codes are examples. Opening a card does not trigger the error it describes.</p>""", indexed=True)


def card(group, number, monday):
    code, label, section, meaning, example, detail = CARDS[number - 1]
    rfc = 6585 if code == 429 else 9110
    source = f"https://www.rfc-editor.org/rfc/rfc{rfc}.html#section-{section}"
    if group == "json":
        return json.dumps(dict(card=number, code=code, label=label, meaning=meaning, example=example,
                               fieldNote=detail, source=source), indent=2) + "\n"
    title = f"{code} {label}"
    heading = f'<h1><b>{code}</b> {label}</h1>'
    definition = f'<p>{escape(meaning)}</p>'
    scene = f'<h2>For example</h2><p>{escape(example)}</p>'
    note = f'<h2>Field note</h2><p>{escape(detail)}</p>'
    if group in ("forward", "reverse"):
        title = f"HTTP quiz {number:02d}"
        heading = "<h1>Which status fits?</h1>"
        content = (f"<p>{escape(example)}</p><details><summary>Reveal the answer</summary>"
                   f"<h2>{code} {label}</h2>{definition}{note}</details>")
    elif group in ("changing", "stable"):
        start = monday if group == "changing" else FIXED
        stamp = datetime(start.year, start.month, start.day, number - 1, tzinfo=timezone.utc)
        content = (definition + '<h2>Example response time</h2>'
                   f'<code>Date: {format_datetime(stamp, usegmt=True)}</code>'
                   f'<p>Unix time <b>{int(stamp.timestamp())}</b> seconds since 1 January 1970 at midnight UTC.</p>')
    elif group in ("allowed", "excluded"):
        content = (definition + f'<h2>What does robots.txt say?</h2><p>The rule for crawlers on this card is '
                   f'<strong>{group}</strong>. Visitors can read either version.</p><a href="/robots.txt">Read the rule</a>')
    elif group == "html":
        content = definition + scene + note
    else:
        content = definition + {"links": "", "map": scene, "both": note}[group]
    return page(f"{title} · {group.title()} deck", f"""
<article><a href="{ROOT}">← Crawl study</a><small>{group.title()} / Card {number:02d}</small>
{heading}{content}
<p><a href="{source}">RFC {rfc} § {section}</a></p>
<aside>Part of a study of how crawlers find pages. The HTTP status is an example.</aside></article>""",
                indexed=group in ("both", "map"))


def build(stage, today=None):
    today = today or datetime.now(timezone.utc).date()
    monday = today - timedelta(days=today.weekday())
    if len(CARDS) != 24:
        raise ValueError("Crawl study v1 requires exactly one card per UTC hour")
    folder = stage / ROOT.strip("/")
    folder.mkdir()
    (folder / "index.html").write_text(directory(monday), encoding="utf-8")
    (folder / "study.css").write_text(STYLE, encoding="utf-8")
    edition = dict(version=1, changing=monday.isoformat(), stable=FIXED.isoformat(), recordsPerGroup=len(CARDS))
    (folder / "edition.json").write_text(json.dumps(edition) + "\n", encoding="utf-8")
    for group in GROUPS:
        for number in range(1, len(CARDS) + 1):
            target = stage / route(group, number).lstrip("/")
            if group != "json":
                target /= "index.html"
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(card(group, number, monday), encoding="utf-8")


STYLE = """
* {box-sizing:border-box}
body {margin:auto;padding:clamp(.75rem,4vw,2rem);max-width:51rem;background:#101d32;color:#e9f3ff;font:1.09rem/1.55 system-ui,sans-serif}
header,section,article {margin:1rem 0 2rem;padding:clamp(1rem,4vw,2.2rem);background:#192c48;border:1px solid #385475;border-radius:1rem}
header, article {border-top:5px solid #68ebc9;background:radial-gradient(ellipse at top right,#204960,transparent 70%),#192c48}
h1,h2,h3 {line-height:1.1;margin:.65em 0;letter-spacing:-.035em;text-wrap:balance}
h1 {font-size:clamp(2rem,7vw,3.5rem)}
h1 b {font:700 1.45em/1 monospace;color:#ffcb71;display:block}
small {display:block;color:#ffcb71;text-transform:uppercase;font:700 .85rem/1.35 monospace;letter-spacing:.09em}
article small, aside {border-top:1px solid #42607e;padding-top:1em;margin-top:1.4em}
aside, footer {color:#c0d1e5;font-size:.95rem}
nav {display:flex;flex-wrap:wrap;gap:.4em 1em}
nav a {font-size:1rem}
a,summary {color:#8df6de;text-underline-offset:.2em;cursor:pointer}
a:focus-visible,summary:focus-visible {outline:3px solid #ffcb71;outline-offset:2px}
article code {display:block;background:#101d32;padding:.86em;border-radius:.6rem;overflow-wrap:anywhere}
ul {list-style:none;padding:0}
li {display:grid;grid-template-columns:1fr repeat(2,6.2rem);align-items:center;gap:.5rem;border-top:1px solid #385475;padding:.42rem 0}
li span {font-weight:400}
.order {display:grid;grid-template-columns:repeat(8,1fr);gap:.45rem}
li a,.order a {display:block;text-align:center;font:600 1rem/1.5 system-ui,sans-serif;padding:.65rem .2rem;border-radius:.35rem;background:#103c4d;border:1px solid #467882;text-decoration:none}
.order a {font-family:monospace}
li a:hover,.order a:hover {background:#8df6de;color:#101d32}
@media(max-width:37em){.order{grid-template-columns:repeat(4,1fr)}li{grid-template-columns:1fr 1fr}li strong{grid-column:1/-1}}
"""
