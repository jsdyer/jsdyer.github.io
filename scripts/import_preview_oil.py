"""Update the embedded oil exhibit table from Pipe Pulse's reviewed examples."""
import argparse
from datetime import date
from html import escape
import json
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
BEGIN, END = '<!-- oil:data -->', '<!-- /oil:data -->'
MODES = ('pipeline', 'marine', 'rail')


def table(data):
    rows = []
    seen = set()
    for row in sorted(data['shares'], key=lambda r: r['year']):
        year = row['year']
        shares = [row[k] for k in MODES]
        source = data['sources'][row['source']]
        target = urlsplit(source['url'])
        if type(year) != int or not 1900 <= year <= 9999 or year in seen:
            raise ValueError('Expected distinct export years')
        if any(type(v) != int or v < 0 for v in shares) or sum(shares) != 100:
            raise ValueError('Review rounding before drawing 100 barrels')
        if target.scheme != 'https' or target.netloc not in ('cer-rec.gc.ca', 'www.cer-rec.gc.ca'):
            raise ValueError('Check the original Regulator figure')
        seen.add(year)
        link = f'<a href="{escape(source["url"])}" aria-label="{year} · {escape(source["label"])}">{year}</a>'
        cells = ''.join(f'<td>{n}%</td>' for n in shares)
        rows.append(f'        <tr><th scope="row">{link}</th>{cells}</tr>')
    if len(rows) < 2:
        raise ValueError('Keep at least two years to compare')
    checked = date.fromisoformat(data['reviewed']).isoformat()
    return '\n'.join([
        '<table><caption>Canadian crude oil exports · rounded shares</caption>',
        '      <thead><tr><th scope="col">CER report</th><th scope="col">Pipeline</th>'
        '<th scope="col">Ship</th><th scope="col">Rail</th></tr></thead>',
        '      <tbody>', *rows, '      </tbody></table>',
        f'      <p>Selected years reviewed <time datetime="{checked}">{checked}</time>. '
        'Choose a year in the table for the original Canada Energy Regulator report.</p>',
    ])


def render(template, data):
    if template.count(BEGIN) != 1 or template.count(END) != 1:
        raise ValueError('Missing oil data markers')
    before, rest = template.split(BEGIN)
    return before + BEGIN + '\n      ' + table(data) + '\n      ' + END + rest.split(END)[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('examples', type=Path, help='Pipe Pulse web/export-examples.json')
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    path = ROOT / 'templates/v2-oil.html'
    old = path.read_text()
    new = render(old, json.loads(args.examples.read_text()))
    if args.check:
        if old != new:
            raise SystemExit('The oil exhibit needs a reviewed refresh')
    else:
        path.write_text(new)


if __name__ == '__main__':
    main()
