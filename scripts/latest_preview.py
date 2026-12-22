"""Offline V2 highlights, reading page, status and RSS."""
from datetime import datetime,timezone,timedelta
from email.utils import format_datetime
from html import escape as h
import json
from xml.etree import ElementTree as ET

ORIGIN='https://coolcode.ca'
BASE='/latest/'
TOPICS={
 'Public decisions':['voterecord','oicdiary','consultationwatch','pipeda-findings','bidwindow'],
 'Science and nature':['nasa','hotspotledger','buoybench'],
 'Travel and weather':['borderpulse','flightweather','roadpulse','dockdiary'],
 'Technology':['statusledger','patchsignal','exploitgraveyard'],
 'Money and products':['bankrates','recallradar']}
TOPIC={tool:title for title,tools in TOPICS.items() for tool in tools}


def label(stamp):
    d=datetime.fromisoformat(stamp)
    return f'{d.day} {d:%b %Y}'+(f' · {d:%H:%M} UTC' if len(stamp)>10 else '')


def card(r):
    return f"""<article class="ld-card" id="{h(r['id'])}" data-tool="{h(r['tool'])}" data-topic="{h(r['topic'])}" data-when="{h(r['when'])}" data-weight="{r['weight']}">
    <div class="ld-meta"><span>{h(r['kind'])}</span><a href="{BASE}#{r['id']}" title="Link to this highlight in the rolling 30-day collection"><time datetime="{r['when']}">{label(r['when'])}</time></a></div>
    <h3><a href="{h(r['url'])}">{h(r['title'])}</a></h3>
    <p>{h(r['detail'])}</p>
    <footer><a href="{h(r['url'])}">{h(r['name'])} →</a><a href="{h(r['source'])}">{h(r['publisher'])} ↗</a></footer></article>"""


def headline(r):
    return f"""<article class="ld-line" id="{h(r['id'])}" data-topic="{h(r['topic'])}">
    <span>{h(r['kind'])}</span><h3><a href="{BASE}#{h(r['id'])}">{h(r['title'])}</a></h3>
    <time datetime="{h(r['when'])}">{label(r['when'][:10])}</time></article>"""


def picks(items,checked):
    day=datetime.fromisoformat(checked).date()
    recent=[r for r in items if r['when'][:10]>=str(day-timedelta(days=6))]
    recent.sort(key=lambda r:(r['when'][:10],r['weight'],r['when']),reverse=True)
    chosen={}
    for r in recent:chosen.setdefault(r['topic'],r)
    return (list(chosen.values())+[r for r in recent if r not in chosen.values()])[:3]


def controls(full):
    buttons=''.join(f'<button type="button" data-days="{n}" aria-pressed="{str(n==(30 if full else 7)).lower()}">{text}</button>'
                    for n,text in [(1,'24 hours'),(7,'7 days'),(30,'30 days')])
    filters=''
    if full:
        filters='<label>Subject <select id="ld-topic"><option value="">All subjects</option>'+''.join(f'<option>{h(k)}</option>' for k in TOPICS)+'</select></label><label>Search headlines and sources <input id="ld-query" type="search" placeholder="Try Halifax, PHP or Parliament"></label>'
    return f'<div class="ld-controls" hidden><div class="ld-range" role="group" aria-label="Time window">{buttons}</div>{filters}</div>'


def feed(folder,items,checked):
    ns='http://www.w3.org/2005/Atom'
    ET.register_namespace('atom',ns)
    rss=ET.Element('rss',version='2.0')
    channel=ET.SubElement(rss,'channel')
    address=ORIGIN+BASE
    ET.SubElement(channel,'title').text='CoolCode · Latest in the data'
    ET.SubElement(channel,'link').text=address
    ET.SubElement(channel,'description').text='Selected developments in public records and observations. Each item gives the source date.'
    ET.SubElement(channel,'lastBuildDate').text=format_datetime(datetime.fromisoformat(checked))
    ET.SubElement(channel,'{'+ns+'}link',href=address+'feed.xml',rel='self',type='application/rss+xml')
    for r in sorted(items,key=lambda x:x['first'],reverse=True):
        node=ET.SubElement(channel,'item')
        ET.SubElement(node,'title').text=r['title']
        ET.SubElement(node,'link').text=ORIGIN+r['url']
        ET.SubElement(node,'guid',isPermaLink='false').text='coolcode.ca:latest:'+r['id']
        ET.SubElement(node,'pubDate').text=format_datetime(datetime.fromisoformat(r['first']))
        ET.SubElement(node,'category').text=r['topic']
        ET.SubElement(node,'description').text=h(r['kind']+' · '+label(r['when'])+'. '+r['detail'])+f' <a href="{h(r["source"])}">{h(r["publisher"])}</a>'
    ET.indent(rss)
    ET.ElementTree(rss).write(folder/'feed.xml',encoding='utf-8',xml_declaration=True)


def build(root,preview,catalogue):
    data=json.loads((root/'data/latest.json').read_text())
    names={t['id']:t['title'] for t in catalogue}
    checked=data['checked']
    items=[dict(r,topic=TOPIC[r['tool']],name=names[r['tool']]) for r in data['items']]
    folder=preview/'latest'
    folder.mkdir(exist_ok=True)
    feed(folder,items,checked)
    ok=sum(not s['failed'] for s in data['sources'].values())
    status=dict(checked=checked,successful=ok,total=len(data['sources']),stories=len(items))
    (folder/'status.json').write_text(json.dumps(status)+'\n')
    # The homepage downloads one compact file. The standalone page also works without JS.
    (folder/'items.json').write_text(json.dumps(dict(checked=checked,items=items),ensure_ascii=False,separators=(',',':')))
    stamp=f'<p class="ld-stamp">Checked <time datetime="{checked}">{label(checked)}</time> · {ok} of {len(data["sources"])} feeds read</p>'
    health=''.join(f'<li><a href="/{tool}/">{h(names[tool])}</a> · '+('Last successful read '+label(s['ok']) if s['ok'] else 'No successful read')+(' · latest check failed' if s['failed'] else '')+'</li>' for tool,s in sorted(data['sources'].items()))
    page=(root/'templates/latest.html').read_text()
    for k,v in dict(STAMP=stamp,CONTROLS=controls(True),CARDS=''.join(map(card,items)),HEALTH=health,CHECKED=checked).items():
        page=page.replace('{{'+k+'}}',v)
    (folder/'index.html').write_text(page)
    return f"""<section class="ld" id="latest" aria-labelledby="ld-title" data-checked="{checked}" data-no-print>
    <div class="ld-head"><h2 id="ld-title">Latest in the data</h2>{controls(False)}</div>
    <p class="ld-status" role="status">Selected highlights from the seven days ending {label(checked[:10])}.</p>
    <div class="ld-grid">{''.join(map(headline,picks(items,checked)))}</div>
    <div class="ld-actions"><button type="button" class="ld-more" hidden>Three more</button><a class="ld-all" href="{BASE}">Browse all updates →</a><a href="{BASE}feed.xml">RSS</a><a href="{BASE}#how">How we choose stories</a></div></section>"""
