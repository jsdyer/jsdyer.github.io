"""Populate the Halifax street exhibit from Shopfront Diary's reviewed web/data/edition.json."""
import argparse
from html import escape
import json
from pathlib import Path
import re

TEMPLATE = Path(__file__).resolve().parents[1] / 'templates/v2-shopfronts.html'
YEARS = ['1890–91', '1899–1900']


def sign(entries):
    if not entries:
        return 'No listing', 'unknown'
    if entries[0]['trade'] == 'Explicit vacancy':
        return 'Shop unoccupied', 'vacant'
    return entries[0]['name'].split(' · ')[0] + (' + more' if len(entries) > 1 else ''), 'occupied'


def window_display(entries):
    displays = {'Hats, caps and furs': 'hats', 'Hats and caps': 'hats', 'Boots and shoes': 'boots', 'Warehouse': 'crates', 'Goods entrance': 'crates'}
    return displays.get(entries[0]['trade'], '') if entries else ''


def storefront(number, entries):
    label, state = sign(entries)
    display = window_display(entries)
    return (f'<button type="button" class="sf-shop" disabled data-state="{state}" data-display="{display}" aria-pressed="{str(number == "80").lower()}">'
            '<svg viewBox="0 0 150 177" aria-hidden="true"><use href="#sf-facade"/></svg>'
            f'<span class="sf-sign">{escape(label)}</span><span class="sf-number">{number}</span></button>')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('edition', type=Path)
    source = json.loads(parser.parse_args().edition.read_text())
    by_number = {}
    for record in source['rows']:
        address = record['address']
        if record['city'] != 'Halifax' or record['edition'] not in YEARS or not address.endswith(' Upper Water'):
            continue
        number = address.removesuffix(' Upper Water')
        if not re.fullmatch(r'\d+(?:–\d+)?', number):
            raise ValueError(f'Review unexpected street address {number}')
        by_number.setdefault(number, {}).setdefault(record['edition'], []).append(
            {k: record[k] for k in ('name', 'trade', 'page', 'source')})
    numbers = sorted(by_number, key=lambda n: tuple(int(v) for v in n.split('–')))
    rows = [dict(number=n, editions=by_number[n]) for n in numbers]
    year = YEARS[0]
    i = numbers.index('80')
    start = numbers.index('70')
    if numbers[start:start + 3] != ['70', '72', '80']:
        raise ValueError('Review the opening street view after this address change')
    entries = rows[i]['editions'][year]
    values = {
        'options': ''.join(f'<option value="{j}"' + (' selected' if j == i else '') + f'>{n} Upper Water</option>' for j,n in enumerate(numbers)),
        'shops': ''.join(storefront(row['number'], row['editions'].get(year)) for row in rows[start:start + 3]),
        'detail': ''.join(f'<p><strong>{escape(x["name"])}</strong> · {escape(x["trade"])} · <a href="{escape(x["source"], quote=True)}">{escape(x["page"])}</a></p>' for x in entries),
    }
    html = TEMPLATE.read_text()
    first = entries[0]
    html = re.sub(r'(<a id="sf-official" href=")[^"]*">[^<]*', lambda m: m[1] +
                  escape(first['source'], quote=True) + '">' + year + ' directory scan · ' + escape(first['page']), html)
    for key, value in values.items():
        html, count = re.subn(rf'(<!-- sf:{key} -->).*?(<!-- /sf:{key} -->)',lambda m:m[1]+value+m[2],html,flags=re.S)
        assert count == 1
    data = json.dumps(rows, ensure_ascii=False, separators=(',', ':')).replace('<',r'\u003c')
    html = re.sub(r'(<script type="application/json" id="sf-data">).*?(</script>)', lambda m:m[1]+data+m[2],html,flags=re.S)
    TEMPLATE.write_text(html)


if __name__ == '__main__':
    main()
