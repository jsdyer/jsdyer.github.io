"""Refresh V2 exchange and 2003 survey exhibits from IX Ledger and Archive Shelf."""
import argparse
from html import escape
from html.parser import HTMLParser
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
SHELF = ROOT / 'archive-shelf/records/internet-activities-2003/index.html'
EXCHANGES = {906: 'Halifax', 703: 'Winnipeg', 863: 'Vancouver'}
ACTIVITIES = {'weather': 'Checking the weather', 'mail': 'Email', 'bank': 'Banking',
              'shop': 'Shopping or browsing products and services', 'music': 'Getting or saving music',
              'games': 'Playing games with others'}


def section(name, template, key, text):
    """Write and retain named boundaries so future editions refresh cleanly."""
    marker = f'<!--{key}-->'
    end = f'<!--/{key}-->'
    result, count = re.subn(re.escape(marker) + r'.*?' + re.escape(end),
                            lambda _: marker + text + end, template, flags=re.S)
    if count != 1:
        raise ValueError(f'Missing {key} block in {name}')
    return result


def embed(template, key, data):
    content = json.dumps(data, ensure_ascii=False, separators=(',', ':')).replace('<', r'\u003c')
    pattern = rf'(<script type="application/json" id="{key}">).*?(</script>)'
    result, count = re.subn(pattern, lambda m: m[1] + content + m[2], template, flags=re.S)
    if count != 1:
        raise ValueError(f'Missing {key} data')
    return result


def patchbay(ledger):
    folder = ledger / 'web/data'
    newest = json.loads((folder / 'status.json').read_text())['end']
    dates = sorted(set(['2018-11-01', '2020-11-01', '2023-11-01', newest]))
    snapshots = []
    for day in dates:
        snapshot = json.loads((folder / f'{day}.json').read_text())
        snapshots.append({r['id']: r for r in snapshot})
    exchanges = {}
    for key, city in EXCHANGES.items():
        editions = [snap[key] for snap in snapshots]
        asns = {}
        for i, edition in enumerate(editions):
            for asn, name, *_ in edition['members']:
                record = asns.setdefault(asn, [asn, '', 0])
                record[1] = name
                record[2] |= 1 << i
        exchanges[str(key)] = {'city': city, 'names': [e['name'] for e in editions],
                               'ports': [asns[k] for k in sorted(asns)]}
    data = {'dates': dates, 'exchanges': exchanges}
    template = ROOT / 'templates/v2-patchbay.html'
    html = template.read_text()
    rack = exchanges['906']['ports']
    first, last = 1, 1 << (len(dates) - 1)
    both = lambda mask: bool(mask & first) and bool(mask & last)
    num = lambda flag: sum(bool(mask & flag) for _, _, mask in rack)
    counts = {'both': sum(both(mask) for _, _, mask in rack),
              'new': sum(not mask & first and bool(mask & last) for _, _, mask in rack),
              'gone': sum(bool(mask & first) and not mask & last for _, _, mask in rack)}
    status = {'both':'Both dates', 'new':'Selected only', 'gone':'2018 only', 'off':'Neither date'}
    items = []
    for i, (asn, name, mask) in enumerate(rack[:8]):
        state = 'both' if both(mask) else 'new' if mask & last else 'gone' if mask & first else 'off'
        items.append(f'<button type="button" class="pb-port" data-state="{state}" data-asn="{asn}" '
                     f'aria-label="AS{asn} · {escape(name,quote=True)} · {status[state]}" aria-pressed="{str(i==0).lower()}" disabled>'
                     f'<i aria-hidden="true"></i><span>{escape(name)}</span><small>{status[state]}</small></button>')
    asn, name, mask = rack[0]
    state = 'both' if both(mask) else 'new' if mask & last else 'gone' if mask & first else 'off'
    snapshot = {'ports': ''.join(items), 'title': escape(exchanges['906']['names'][-1]),
                'dates': dates[-1], 'total': str(num(last)), 'initial': str(num(first)),
                'join': str(counts['new']), 'leave':str(counts['gone']),
                'range': f'Panel 1 of {(len(rack) + 7) // 8}',
                'detail': f'{escape(name)} · AS{asn} · {status[state]}'}
    days = [day for i, day in enumerate(dates) if mask & (1 << i)]
    pair = [d for d in (dates[0], dates[-1]) if d in days]
    snapshot['proof'] = (f'AS{asn} is listed on ' + ' and '.join(pair) + '.' if pair else
                         f'AS{asn} is absent from the selected snapshots. Its network row is from {days[-1]}.')
    def href(key, url):
        nonlocal html
        html = re.sub(r'(<a id="pb-'+key+r'" href=")[^"]*', lambda m: m[1]+escape(url, quote=True), html)
    def archive(day):
        return f"https://data.caida.org/datasets/peeringdb-v2/{day[:7].replace('-', '/')}/peeringdb_2_dump_{day.replace('-', '_')}.json"
    href('earlier',archive(dates[0]))
    href('later',archive(dates[-1]))
    start, end = (dates[0],dates[-1]) if pair else (days[-1],days[-1])
    href('asn-record', f'https://coolcode.ca/ix-ledger/?exchange=906&from={start}&to={end}&query=AS{asn}#records')
    attr = 'hidden' if pair else f'href="{archive(days[-1])}"'
    html = re.sub(r'<a id="pb-other"[^>]*>', f'<a id="pb-other" {attr}>', html)
    for key, text in snapshot.items():
        html = section(template.name, html, key, text)
    html = re.sub(r'(id="pb-date" type="range" min="0" )max="\d+" value="\d+"',
                  rf'\g<1>max="{len(dates)-1}" value="{len(dates)-1}"', html)
    html = re.sub(r'(id="pb-record" href=")[^"]+"', lambda m: m[1] +
                  f'https://coolcode.ca/ix-ledger/?exchange=906&amp;from={dates[0]}&amp;to={dates[-1]}"', html)
    template.write_text(embed(html,'pb-data',data))


class ActivityTable(HTMLParser):
    def __init__(self):
        super().__init__()
        self.inside = False
        self.cell = None
        self.row = []
        self.row_attrs = {}
        self.rows = []

    def handle_starttag(self, tag, attrs):
        if tag == 'table':
            self.inside = dict(attrs).get('id') == 'survey-activities'
        if self.inside and tag == 'tr':
            self.row = []
            self.row_attrs = dict(attrs)
        if self.inside and tag in ('th','td'):
            self.cell = [{**self.row_attrs, **dict(attrs)}, '']

    def handle_data(self, text):
        if self.cell is not None:
            self.cell[1] += text

    def handle_endtag(self, tag):
        if self.inside and tag in ('td','th'):
            self.row.append(self.cell)
            self.cell = None
        if self.inside and tag == 'tr':
            self.rows.append(self.row)
        if tag == 'table':
            self.inside = False


def grid_path(percentage):
    filled = round(percentage * 10)
    whole, tenths = divmod(filled, 10)
    rows, remainder = divmod(whole, 10)
    edge = remainder * 10 + (1 + .8 * tenths if tenths else 0)
    return f'M0 0h100v{rows*10}H0z M0 {rows*10}h{edge:g}v10H0z'


def desktop():
    table = ActivityTable()
    table.feed(SHELF.read_text())
    regions = {attrs['data-area']: text for attrs, text in table.rows[0][1:]}
    lookup = {r[0][1]:[v[1] for v in r[1:]] for r in table.rows[1:]}
    data = {}
    for key, label in ACTIVITIES.items():
        values = {}
        for region, text in zip(regions, lookup[label], strict=True):
            match = re.fullmatch(r'(\d+(?:\.\d+)?)%(\*?)',text)
            if not match:
                raise ValueError(f'Unrecognized survey cell: {text}')
            values[region] = [float(match[1]), bool(match[2])]
        attrs = next(r[0][0] for r in table.rows[1:] if r[0][1] == label)
        data[key] = {'label':label, 'sourceRow':attrs['data-statcan-row'], 'values':values}
    template = ROOT / 'templates/v2-desktop.html'
    html = template.read_text()
    readings = []
    for side, region in [('left','nt'),('right','ca')]:
        value, flag = data['weather']['values'][region]
        readings.append(f'{regions[region]} {value:.1f}%' + ('*' if flag else ''))
        options = ''.join(f'<option value="{k}"{" selected" if k==region else ""}>{escape(v)}</option>'
                          for k,v in regions.items())
        html = section(template.name,html,side+'-options',options)
        html = section(template.name,html,side+'-value',f'{value:.1f}%'+('*' if flag else ''))
        html = re.sub(r'(<path id="pc-'+side+'-mask" d=")[^"]*"',lambda m:m[1]+grid_path(value)+'"',html)
    reading = (ACTIVITIES['weather'] + ' in a typical month among internet users aged 16–65. '
               + ' · '.join(readings) + '. Each square represents one percentage point.')
    html = section(template.name, html, 'reading', escape(reading))
    html = re.sub(r'(<a id="pc-original" href="[^"#]+#)[^"]*', lambda m: m[1] + data['weather']['sourceRow'], html)
    template.write_text(embed(html,'pc-data',data))


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('ix_ledger',type=Path,help='IX Ledger repository checkout')
    patchbay(cli.parse_args().ix_ledger)
    desktop()
