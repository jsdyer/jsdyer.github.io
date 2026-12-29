"""Curated public destinations hosted inside existing CoolCode projects and guides."""
import json
import re
from collections import Counter
from html import escape as e
from xml.etree import ElementTree as ET

KINDS = {
    "make": "Make something",
    "play": "Games and challenges",
    "explore": "Interactive explorers",
    "tools": "Practical tools",
    "stories": "Stories and discoveries",
    "maps": "Maps and places",
}


def read(root):
    path = root / 'data/experiences.json'
    return json.loads(path.read_text(encoding='utf-8')) if path.exists() else []


# Each feature uses an existing gallery image with its original source note.
FEATURES = (
    ("birthday-radio", "birthdayradio", "Could a radio call to Vega get a reply in 50 years?"),
    ("route-fold", "routefold", "Can you fold a tree hunt into your pocket?"),
    ("guestbook-game", "guestbook", "Which browser could draw your guestbook button?"),
    ("midnight-rides", "toronto-midnight", "Game 7 or Nuit Blanche? Count the bikes at midnight."),
    ("stamp-shelf", "stampduel", "What would you buy with a dollar in 1892?"),
    ("signal-change", "lightkeeper-history", "When did the green light at Peggy’s Cove Wharf start to flash?"),
    ("modem-pool", "slowweb-pool", "Can you keep Halifax online with 72 phone lines?"),
    ("reward-cap", "card-monthly", "Same $12,000. Where did 8,000 points go?"),
    ("tree-walk", "canopycensus", "Pine or spruce on the Fort to Fort Trail?"),
    ("hum-hunt", "humhunt", "What makes that noise every 54 seconds?"),
    ("pocket-freenet", "pocketfreenet", "How much of Halifax fits in 500 bytes?"),
)


# Every next stop is an actual link in the preceding activity. The sequence
# works both as an ordered collection and when entered halfway through.
TRAILS = {
    'archive': ('From the archives', ('long-distance', 'bc-hydro-history', 'robintrack-replay')),
    'radio': ('A birthday among the stars', ('birthday-radio', 'burst-spectra', 'gravity-clocks', 'planet-years')),
    'lights': ('A shift at the lighthouse', ('light-shift', 'beacon-tap', 'signal-change', 'ship-fees')),
    'arcade': ('From the arcade to the couch', ('pinball-years', 'ticket-pair', 'cord-cut', 'plan-total')),
    'web': ('Growing up online', ('dos-drawer', 'first-online', 'guestbook-game', 'youtube-detour')),
    'seasons': ('From maple season to beach day', ('maple-weather', 'longer-day', 'beach-rain', 'beach-pair')),
    'stack': ('From the library to the cinema', ('poetry-pair', 'hold-shelf', 'borrow-waves', 'showtime-archive')),
    'deals': ('Where did the savings go?', ('gas-detour', 'reward-cap', 'parcel-size', 'parcel-bill')),
    'clippings': ('Clues in the archives', ('shared-names', 'bc-newspapers', 'old-news-oddities')),
    'quiz': ('Canadian quiz night', ('data-quiz', 'five-charts', 'yearbook', 'life-in-minutes')),
    'power': ('A house after dark', ('solar-roofs', 'away-watts', 'hum-hunt')),
    'basket': ('From the store to the bin', ('northern-basket', 'same-plant', 'pizza-sort')),
    'dial-up': ('Halifax on dial-up', ('old-web-explorer', 'modem-pool', 'pocket-freenet', 'one-more-minute')),
    'post': ('A trip to the post office', ('postal-orders', 'stamp-shelf', 'stamp-tray', 'print-proof')),
    'outside': ('From the trail to the night sky', ('tree-walk', 'route-fold', 'mountain-sun', 'camera-window')),
    'signals': ('From earthquakes to starlight', ('quake-choir', 'chirp-room', 'lab-next-door', 'starflight')),
    'groceries': ('The cost of a full fridge', ('fridge-duel', 'grocery-minutes', 'receipt-time-machine', 'meal-receipt', 'maple-label-quiz')),
    'screen': ('What was on TV?', ('tv-dial', 'tapes-vs-games', 'console-cables', 'unreleased-worlds')),
    'toronto': ('Toronto through time', ('midnight-rides', 'lost-rivers', 'toronto-fire-plates', 'stereo-desk')),
}


def collections(by_id, parents):
    trails = []
    assigned = set()
    for slug, (title, stops) in TRAILS.items():
        if (not re.fullmatch('[a-z0-9-]+', slug) or not title or len(stops) < 2
                or assigned.intersection(stops) or len(set(stops)) != len(stops) or not set(stops) <= by_id.keys()
                or any(by_id[a]['related'][:1] != [b] for a, b in zip(stops, stops[1:]))):
            raise ValueError(f'Check the trail and its onward links: {slug}')
        assigned.update(stops)
        trails.append(f'<option value="trail-{slug}" data-stops="{" ".join(stops)}">{e(title)}</option>')
    counts = Counter(row['parent'] for row in by_id.values() if row['parent'])
    projects = [f'<option value="from-{key}">{e(parents[key]["title"])} ({counts[key]})</option>'
                for key in sorted(counts, key=lambda k: parents[k]['title'].casefold()) if counts[key] > 1]
    return ('<optgroup label="Follow a trail">' + ''.join(trails) + '</optgroup>'
            + ('<optgroup label="More from one tool">' + ''.join(projects) + '</optgroup>' if projects else ''))


def validate(entries, tools, topics):
    """Only feature public, stable destinations. Never create a tool or a counter."""
    parents = {t['id']: t for t in tools if t['access'] == 'browser'}
    slugs, names, routes, inbound = set(), set(), set(), set()
    fields = {'id', 'name', 'parent', 'href', 'kind', 'intro', 'markers', 'aliases', 'related'}
    reserved = {"trails", "all-trails", "all", "top", "found", "another", "filter", "surprise",
                "collection", "reset", "experience-list"}
    for item in entries:
        if not isinstance(item, dict) or set(item) != fields:
            raise ValueError('Expected a complete Explore entry')
        key = item['id']
        if (not isinstance(key, str) or not re.fullmatch(r'[a-z0-9]+(?:-[a-z0-9]+)*', key)
                or key in KINDS or key in reserved or key.startswith(("trail-", "from-"))):
            raise ValueError(f'Invalid activity ID {key}')
        def strings(values):
            return isinstance(values, list) and values and all(isinstance(v, str) and v.strip() for v in values)
        if (not strings([item['name'], item['intro'], item['href']]) or item['kind'] not in KINDS
                or not all(strings(item[f]) for f in ('markers', 'aliases', 'related'))
                or len(item['markers']) != 2 or len(set(item['markers'])) != 2
                or len(item['related']) != 2 or len(set(item['related'])) != 2 or key in item['related']):
            raise ValueError(f'Check type, labels, markers and related activities for {key}')
        name, url, owner = item['name'].casefold(), item['href'], item['parent']
        if key in slugs or name in names or url in routes:
            raise ValueError(f'Duplicate Explore identity at {key}')
        if not re.fullmatch(r'/(?:[a-z0-9-]+/)+', url):
            raise ValueError(f'Use a public folder URL for {key}')
        if owner is None:
            if url not in {f'/topics/{slug}/' for slug in topics}:
                raise ValueError(f'Unknown guide for {key}')
        else:
            parent = parents.get(owner)
            if not parent or url not in {parent['url'] + c['path'] for c in parent.get('use_cases', [])}:
                raise ValueError(f'Register {key} as a public example of {owner} first')
        slugs.add(key)
        names.add(name)
        routes.add(url)
        inbound.update(item['related'])
    guided = {k for topic in topics.values() for k in topic.get('experiences', [])}
    if slugs - guided:
        raise ValueError(f'Add the activities to a relevant topic guide: {sorted(slugs - guided)}')
    if slugs != inbound:
        raise ValueError(f'Unknown or unreachable activities: {sorted(slugs ^ inbound)}')


def trail_index(by_id):
    """List every stop as a real link, even when scripting is off."""
    cards = []
    shortcuts = []
    for slug, (title, stops) in TRAILS.items():
        lead = by_id[stops[0]]
        symbol = (f'<svg width="30" height="30" viewBox="0 0 32 32" aria-hidden="true">'
                  f'<use href="/assets/experience-marks.svg#{lead["id"]}"/></svg>')
        jump = f'<a href="#trail-{slug}">{e(title)}</a>'
        if slug in ("lights", "quiz", "dial-up"):
            shortcuts.append(f'<a href="#trail-{slug}" data-kind="{lead["kind"]}">{symbol}{e(title)}</a>')
        items = ''.join(f'<li><a href="{e(by_id[k]["href"])}">{e(by_id[k]["name"])}</a></li>' for k in stops)
        cards.append(f'<article id="trail-{slug}" data-kind="{lead["kind"]}"><h2>{symbol}{jump}</h2>'
                     f'<ol>{items}</ol></article>')
    return (f'<details id="trails"><summary>Browse {len(cards)} trails</summary>'
            '<p>Choose a title to see the trail, or open any stop to start there.</p>'
            f'<div class="itineraries">{"".join(cards)}</div></details>'
            f'<nav class="shortcuts" aria-label="Featured trails">{"".join(shortcuts)}</nav>')


def render_card(item, by_id, parents, trail=None):
    key, owner = item['id'], item['parent']
    label = KINDS[item['kind']]
    more = ''.join(f'<a href="{e(other["href"])}">{e(other["name"])}</a>'
                   for other in (by_id[other_key] for other_key in item['related']))
    parent = parents.get(owner)
    via = (f'<a href="{e(parent["url"])}">{e(parent["title"])}</a>' if parent else
           '<a href="/topics/">Topic guides</a>')
    route = ''
    if trail:
        slug, title = trail
        route = f' · <a class="on-trail" href="#trail-{slug}">{e(title)}</a>'
    terms = e(' '.join(item['aliases']))
    return f'''<li id="{key}" data-kind="{item['kind']}" data-owner="{e(owner or '')}" data-terms="{terms}" tabindex="-1">
<div class="identity"><svg width="40" height="40" viewBox="0 0 32 32" aria-hidden="true"><use href="/assets/experience-marks.svg#{key}"/></svg>
<span><b class="step" hidden></b>{e(label)}</span><a class="permalink" href="#{key}" aria-label="Link to the {e(item['name'])} card">#</a></div>
<h2><a href="{e(item['href'])}">{e(item['name'])}<span aria-hidden="true"> →</span></a></h2>
<p>{e(item['intro'])}</p>
<div class="origin">In {via}{route}</div><div class="more"><span>Try next</span>{more}</div></li>'''


def build(stage, root, tools):
    import visual_gallery
    entries = read(root)
    if not entries:
        raise ValueError('Explore needs a reviewed collection')
    topics = json.loads((root/'data/topics.json').read_text())
    validate(entries, tools, topics)
    by_id = {row['id']: row for row in entries}
    parents = {t['id']: t for t in tools}
    marks = ET.parse(stage / 'assets/experience-marks.svg')
    if set(by_id) != {symbol.get('id') for symbol in marks.getroot()}:
        raise ValueError('Each Explore activity needs a matching symbol')
    gallery = {r['id']: r for r in json.loads((root/'data/visual-gallery.json').read_text())['cards']}
    picks = []
    for i, (key, preview, question) in enumerate(FEATURES):
        row, image = by_id[key], gallery[preview]
        if image['href'].split('#')[0].split('?')[0] != row['href']:
            raise ValueError(f'Preview must illustrate {key}')
        caption = visual_gallery.PREVIEW_CREDITS[preview]
        trail = next((f'<a class="trail" href="#trail-{slug}">Trail · {e(title)}&nbsp;→</a>'
                      for slug, (title, stops) in TRAILS.items() if key in stops), '')
        picks.append(f'''<article class="pick"{' hidden' if i else ''}>
<div><span class="eyebrow">Try this · {i+1} / {len(FEATURES)}</span>
<h2>{e(question)}</h2><div class="buttons"><a class="launch" href="{e(row['href'])}">Open {e(row['name'])} →</a></div>{trail}</div>
<figure><img src="/assets/visual-data-tools/{e(image['image'])}" alt="{e(image['alt'])}" width="720" height="450"{' loading="lazy"' if i else ''}>
<figcaption><details><summary>Image credits</summary>{caption}</details></figcaption></figure></article>''')
    counts = Counter(x['kind'] for x in entries)
    filters = ''.join(f'<button type="button" data-filter="{key}" aria-pressed="false">{e(label)} <span>{counts[key]}</span></button>'
                      for key, label in KINDS.items())
    trails = {key: (slug, title) for slug, (title, stops) in TRAILS.items() for key in stops}
    cards = '\n'.join(render_card(row, by_id, parents, trails.get(row['id'])) for row in entries)
    listing = {'@context':'https://schema.org', '@type':'ItemList', 'name':'Explore CoolCode',
               'numberOfItems':len(entries), 'itemListElement':[
                   dict({'@type':'ListItem'}, position=i, name=row['name'], url='https://coolcode.ca'+row['href'])
                   for i,row in enumerate(entries, 1)]}
    html = (root/'templates/explore.html').read_text()
    for token, value in {'COLLECTIONS':collections(by_id, parents), 'TRAILS':trail_index(by_id), 'PICKS':'\n'.join(picks), 'COUNT':str(len(entries)), 'FILTERS':filters,
                         'CARDS':cards, 'SCHEMA':json.dumps(listing, ensure_ascii=False).replace('<',r'\u003c')}.items():
        html = html.replace('{{'+token+'}}', value)
    folder = stage / 'explore'
    folder.mkdir(exist_ok=True)
    (folder/'index.html').write_text(html, encoding='utf-8')
    (folder/'index.json').write_text(json.dumps(public_catalogue(entries), ensure_ascii=False,
                                               separators=(',',':')), encoding='utf-8')


def public_catalogue(entries):
    """The directory and Admin share the same public labels and stable links."""
    ids = {r["id"] for r in entries}
    return dict(kinds=KINDS,
                trails=[dict(id=slug, name=title, stops=list(stops)) for slug, (title, stops) in TRAILS.items()
                        if set(stops) <= ids],
                experiences=[{k:v for k,v in row.items() if k != 'markers'} for row in entries])


def guide_links(rows):
    if not rows:
        return ''
    links = ''.join(f'<a href="{e(row["href"])}">{e(row["name"])}</a>' for row in rows)
    return (f'<nav class="guide-activities" aria-label="Related experiences">'
            f'<strong>Try it</strong>{links}<a href="/explore/">Explore all →</a></nav>')
