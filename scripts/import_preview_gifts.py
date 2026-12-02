"""Refresh the V2 gift-ribbon selection from Charity Flows' published dist or live data."""
import argparse
import gzip
from html import escape
import json
from pathlib import Path
import re
from urllib.request import urlopen
from urllib.parse import urljoin

TEMPLATE = Path(__file__).resolve().parents[1] / 'templates/v2-gifts.html'
DONORS = {
    '118950898RR0001': 'Halifax Foundation', '119281640RR0001': 'Vancouver Foundation',
    '870389368RR0001': 'Community Foundation of Nova Scotia', '858635675RR0001': 'Mental Health Foundation of Nova Scotia',
}
COLORS = ['#9ee6c6', '#e8ba83', '#94c7e4', '#c9aadd', '#859c91']


def snapshot(location):
    def read(name):
        raw = (urlopen(urljoin(location.rstrip('/')+'/', name), timeout=35).read() if location.startswith('https://')
               else (Path(location)/name).read_bytes())
        return json.loads(gzip.decompress(raw) if name.endswith('.gz') else raw)
    manifest = read('manifest.json')
    registered = {r[0] for r in read('index.json.gz')}
    output = {}
    for bn, label in DONORS.items():
        source = read('data/' + str(int(bn[:9]) % manifest['buckets']) + '.json')[bn]
        periods = []
        for index, row in enumerate(source):
            if len(row) != 9 or len(row[8]) > manifest['grantLimit'] or sum(g[2] for g in row[8]) > row[7]:
                raise ValueError(f'Review the source filing {bn}, {row[0]}')
            entries = [[person, name or person or 'Unnamed recipient', amount, person in registered] for person,name,amount in row[8]]
            periods.append(dict(day=row[0], source=manifest['sources'][str(row[1])], count=row[6], total=row[7], index=index, entries=entries))
        output[bn] = dict(name=label, periods=periods)
    return output


def money(cents):
    return '$' + f'{cents/100:,.2f}'.removesuffix('.00')


def initial_chart(entries, total):
    groups = [(name, value) for _,name,value,_ in entries[:3]]
    balance = total-sum(value for _,value in groups)
    if balance:
        groups.append(('Other matched gifts',balance))
    height = 46 * len(groups)
    cursor = (height-36)/2
    graphic, buttons = [], []
    for i,(name,value) in enumerate(groups):
        size = 36*value/total
        end = i*46 + 23 - size/2
        path = f'M8 {cursor:.3f} C56 {cursor:.3f},87 {end:.3f},138 {end:.3f} v{size:.3f} C87 {end+size:.3f},56 {cursor+size:.3f},8 {cursor+size:.3f} Z'
        graphic.append(f'<path d="{path}" fill="{COLORS[i]}"/>')
        buttons.append(f'<button type="button" disabled aria-pressed="{str(i==0).lower()}"><span>{escape(name)}</span><b>{money(value)}</b></button>')
        cursor += size
    svg = (f'<svg viewBox="0 0 142 {height}" preserveAspectRatio="none" aria-hidden="true">'
           + ''.join(graphic) + f'<path d="M6 {(height-36)/2}v36" stroke="#e5e4c9" stroke-width="5"/></svg>')
    return svg + '<div class="gf-recipients">' + ''.join(buttons) + '</div>'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', help="Charity Flows dist directory or https://coolcode.ca/charityflows/")
    data = snapshot(parser.parse_args().source)
    bn = next(iter(DONORS))
    period = data[bn]['periods'][0]
    first = period['entries'][0]
    source = 'https://coolcode.ca/charityflows/'
    share = source + '#charity=' + bn + '&amp;period=0'
    values = {
        'donors': ''.join(f'<option value="{key}">{escape(name)}</option>' for key,name in DONORS.items()),
        'periods': ''.join(f'<option value="{i}">{p["day"]}</option>' for i,p in enumerate(data[bn]['periods'])),
        'recipients': ''.join(f'<option value="{i}">{escape(g[1])}</option>' for i,g in enumerate(period['entries'])),
        'chart': initial_chart(period['entries'], period['total']),
        'summary': f'<strong>{money(period["total"])}</strong> across {period["count"]:,} matched gift entries',
        'detail': f'<strong>{escape(first[1])}</strong> · {money(first[2])} CAD · {first[2]/period["total"]:.1%} of matched gifts',
        'links': f'<a id="gf-cra" href="{period["source"]}">CRA annual dataset</a><a id="gf-record" href="{share}">Open donor filing</a>',
    }
    html = TEMPLATE.read_text()
    for key, value in values.items():
        html, count = re.subn(rf'(<!-- gf:{key} -->).*?(<!-- /gf:{key} -->)',lambda m:m[1]+value+m[2],html,flags=re.S)
        assert count == 1
    payload = json.dumps(data, ensure_ascii=False, separators=(',', ':')).replace('<', r'\u003c')
    TEMPLATE.write_text(re.sub(r'(<script type="application/json" id="gf-data">).*?(</script>)',lambda m:m[1]+payload+m[2],html,flags=re.S))


if __name__ == '__main__':
    main()
