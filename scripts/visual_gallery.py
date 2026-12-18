"""Build the browsable gallery, structured list and sitemap from one reviewed collection."""
from datetime import date
from hashlib import sha256
from html import escape as h
import connections
from interactive_canada import OBSERVATION_CREDITS
import json
import re
from urllib.parse import urlsplit

ORIGIN = 'https://coolcode.ca'
ROUTE = '/topics/visual-data-tools/'
ASSETS = '/assets/visual-data-tools/'
KINDS = {'time':'Changes over time', 'map':'Maps and places', 'compare':'Side-by-side comparisons', 'model':'Interactive models'}
FULL_NOTICES = {
    'postmark-openings': ('Source · Library and Archives Canada, <a href="https://www.canada.ca/en/library-archives/'
                          'collection/research-help/postal-heritage/post-offices-postmasters.html">Post offices and '
                          'postmasters, 1851 to 1981</a> (RG3-D-3), December 18, 2026 extract. Map from '
                          '<a href="https://www.naturalearthdata.com/">Natural Earth</a>.'),
    'glacierledger': ('WGMS (2026): <a href="https://doi.org/10.5904/wgms-fog-2026-02-10">Fluctuations '
                      'of Glaciers (FoG) Database</a>. World Glacier Monitoring Service (WGMS), Zurich, Switzerland.'),
    'benchmarkwalk': ('Contains information licensed under the <a href="https://pub.data.gov.bc.ca/license/OGL-vbc2.0.pdf">'
                      'Open Government License – British Columbia</a>.'),
    'tidedial': ('<a href="https://tides.gc.ca/en/licence-agreement">Canadian Hydrographic Service licence notice '
                 '(clause 10)</a> · This product is not to be used '
                 'for navigation. This product was made by or for the User Jeffrey Dyer and contains '
                 'intellectual property (Data) of the Canadian Hydrographic Service of the Department of '
                 'Fisheries and Oceans. The copyrights in the Data are and remain the property of His Majesty '
                 'the King in Right of Canada and shall not be sold, licensed, leased, assigned or given to a '
                 'third party. The incorporation of the Data in this product does not constitute an '
                 'endorsement or an approval of this product by the Canadian Hydrographic Service, the '
                 'Department of Fisheries and Oceans or His Majesty the King in Right of Canada. '
                 '<a href="https://tides.gc.ca/en/web-services-offered-canadian-hydrographic-service">Source and limits</a>'),
    'ballparkdiary': 'The information used here was obtained free of charge from and is copyrighted by '
                     'Retrosheet. Interested parties may contact Retrosheet at '
                     '"<a href="https://www.retrosheet.org/">www.retrosheet.org</a>".',
}
PREVIEW_CREDITS = {
    **OBSERVATION_CREDITS, **FULL_NOTICES,
    'explainthelight': 'Fireball record from <a href="https://cneos.jpl.nasa.gov/fireballs/">NASA/JPL CNEOS</a>.',
    'observatoryatlas': 'Map from <a href="https://www.naturalearthdata.com/">Natural Earth</a>.',
    'roadplanhistory': 'Source data © Province of Nova Scotia, Department of Public Works.',
}


def options(items):
    return ''.join(f'<option value="{h(k)}">{h(v)}</option>' for k,v in items.items())


def guided_examples(topics, cards, tools):
    """Resolve an explicitly illustrated task to one public example in the same tool."""
    by_id = {tool['id']: tool for tool in tools if tool['access'] == 'browser'}
    guides = {}
    for slug, topic in topics.items():
        for task in topic['tasks']:
            if 'preview' not in task:
                continue
            key = task['preview']
            tool = by_id.get(task['tool'])
            if not isinstance(key, str) or key not in cards or not tool or key in guides:
                raise ValueError(f'{slug}: choose a distinct gallery preview for {task["tool"]}')
            url = urlsplit(cards[key]['href'])
            allowed = {tool['url'], *(tool['url'] + case['path'] for case in tool.get('use_cases', []))}
            if url.scheme or url.netloc or url.path not in allowed:
                raise ValueError(f'{slug}: preview {key} must open {task["tool"]}')
            guides[key] = f'/topics/{slug}/#try-{key}'
    return guides


def topic_preview(r):
    credit = PREVIEW_CREDITS.get(r['id'])
    note = f'<small>{credit}</small>' if credit else ''
    return (f'<figure class="topic-preview"><a href="{h(r["href"])}">'
            f'<img src="{ASSETS}{h(r["image"])}" width="720" height="450" '
            f'loading="lazy" decoding="async" alt="{h(r["alt"])}">'
            f'<span>Open {h(r["project"])} <span aria-hidden="true">→</span></span></a>{note}</figure>')


def card(r, featured, guide=None):
    key = r['id']
    credit = PREVIEW_CREDITS.get(key)
    # Keep source links outside the clickable card and within its grid row.
    note = f'<small>{credit}</small>' if credit else ''
    if guide:
        note = (f'<a class="guide-link" href="{h(guide)}">Follow the steps'
                f'<span class="sr-only"> for {h(r["project"])}</span></a>') + note
    height = ' style="height:auto"' if note else ''
    loading = '' if featured else ' loading="lazy"'
    return f'''<article data-group="{r['group']}" data-kind="{r['kind']}">
<a class="instrument"{height} href="{h(r['href'])}" aria-labelledby="{key}-title {key}-action">
<img{loading} src="{ASSETS}{r['image']}" alt="{h(r['alt'])}" width="720" height="450">
<span class="project">{h(r['project'])}</span>
<h3 id="{key}-title">{h(r['title'])}</h3>
<p>{h(r['description'])}</p>
<span class="action" id="{key}-action">{h(r['action'])} <span aria-hidden="true">→</span></span>
</a>{note}</article>'''


def build(stage, root, tools):
    data = json.loads((root/'data/visual-gallery.json').read_text())
    date.fromisoformat(data['modified'])
    groups = data['groups']
    known = {t['url'] + suffix for t in tools if t['access']=='browser'
             for suffix in ['', *(case['path'] for case in t.get('use_cases', []))]}
    known.update(guide['href'] for guide in connections.guides(root))
    known.update("/" + page.parent.relative_to(root).as_posix() + "/"
                 for page in (root / "topics/how-canada-works").glob("*/index.html"))
    cards = {}
    destinations = set()
    for r in data['cards']:
        key = r['id']
        path = urlsplit(r['href'])
        image = root/ASSETS.strip('/')/r['image']
        if (not re.fullmatch('[a-z0-9-]+',key) or key in cards or r['href'] in destinations
                or path.netloc or path.scheme or not path.path.startswith('/') or '..' in path.path.split('/')
                or path.path not in known
                or r['group'] not in groups or r['kind'] not in KINDS
                or not all(r[k].strip() for k in ('title','description','project','action','alt'))
                or not re.fullmatch(r'[a-z0-9-]+\.webp',r['image']) or not image.is_file()):
            raise ValueError(f'Check visual example {key}')
        cards[key] = r
        destinations.add(r['href'])
    guides = guided_examples(json.loads((root/'data/topics.json').read_text()), cards, tools)
    featured = data['featured']
    if len(set(featured)) != 3 or not set(featured) <= cards.keys():
        raise ValueError('Choose three different gallery examples')
    sections, jumps, ordered = [], [], []
    for slug, title in [('start','Try these first'), *groups.items()]:
        rows = ([cards[k] for k in featured] if slug=='start' else
                [r for k,r in cards.items() if r['group']==slug and k not in featured])
        if not rows:
            continue
        ordered.extend(rows)
        jumps.append(f'<li><a href="#{slug}">{h(title)}</a></li>')
        sections.append(f'<section class="gallery-group" aria-labelledby="{slug}"><h2 id="{slug}">{h(title)}</h2>'
                        '<div class="instruments">'+''.join(card(r,slug=='start',guides.get(r['id'])) for r in rows)+'</div></section>')
    url = ORIGIN+ROUTE
    title = 'Interactive charts, maps and visual data tools'
    description = f'Explore {len(cards)} interactive examples. Compare earthquake shaking, border waits, public spending and more. Pick a chart to open the records behind it.'
    schema = dict({'@context':'https://schema.org','@type':'CollectionPage'},url=url,name=title,
        description=description,inLanguage='en-CA',dateModified=data['modified'],
        breadcrumb={'@type':'BreadcrumbList','itemListElement':[
            {'@type':'ListItem','position':i,'name':name,'item':ORIGIN+path}
            for i,(name,path) in enumerate([('CoolCode','/'),('Topics','/topics/'),('Visual data tools',ROUTE)],1)]},
        mainEntity={'@type':'ItemList','numberOfItems':len(cards),'itemListElement':[
            {'@type':'ListItem','position':i,'item':{'@type':'WebPage','name':r['title'],
             'description':r['description'],'url':ORIGIN+r['href'],'image':ORIGIN+ASSETS+r['image']}}
            for i,r in enumerate(ordered,1)]})
    page = stage/ROUTE.strip('/')/'index.html'
    content = page.read_text()
    values = dict(TITLE=title,DESCRIPTION=description,COUNT=str(len(cards)),GUIDED=str(len(guides)),IMAGE=ASSETS+ordered[0]['image'],
                  ALT=h(ordered[0]['alt']),GROUPS=options(groups),KINDS=options(KINDS),JUMPS=''.join(jumps),
                  CARDS='\n'.join(sections),SCHEMA=json.dumps(schema,ensure_ascii=False).replace('<',r'\u003c'))
    for ext in ['css','js']:
        asset = stage/ASSETS.strip('/')/('gallery.'+ext)
        values[ext.upper()] = sha256(asset.read_bytes()).hexdigest()[:12]
    for k,v in values.items():
        content = content.replace('{{'+k+'}}',v)
    page.write_text(content)
    return dict(modified=data['modified'],images=[ORIGIN+ASSETS+r['image'] for r in ordered])
