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


def options(items):
    return ''.join(f'<option value="{h(k)}">{h(v)}</option>' for k,v in items.items())


def card(r, featured):
    key = r['id']
    credit = OBSERVATION_CREDITS.get(key)
    # Keep source links outside the clickable card and within its grid row.
    note = f'<small>{credit}</small>' if credit else ''
    height = ' style="height:auto"' if credit else ''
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
                        '<div class="instruments">'+''.join(card(r,slug=='start') for r in rows)+'</div></section>')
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
    values = dict(TITLE=title,DESCRIPTION=description,COUNT=str(len(cards)),IMAGE=ASSETS+ordered[0]['image'],
                  ALT=h(ordered[0]['alt']),GROUPS=options(groups),KINDS=options(KINDS),JUMPS=''.join(jumps),
                  CARDS='\n'.join(sections),SCHEMA=json.dumps(schema,ensure_ascii=False).replace('<',r'\u003c'))
    for ext in ['css','js']:
        asset = stage/ASSETS.strip('/')/('gallery.'+ext)
        values[ext.upper()] = sha256(asset.read_bytes()).hexdigest()[:12]
    for k,v in values.items():
        content = content.replace('{{'+k+'}}',v)
    page.write_text(content)
    return dict(modified=data['modified'],images=[ORIGIN+ASSETS+r['image'] for r in ordered])
