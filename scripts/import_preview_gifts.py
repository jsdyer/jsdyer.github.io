"""Refresh the V2 gift-ribbon selection from Charity Flows' published dist or live data."""
import argparse
from datetime import date
import gzip
from hashlib import sha256
from html import escape
import json
from pathlib import Path
import re
from urllib.request import urlopen
from urllib.parse import urljoin, urlsplit

TEMPLATE = Path(__file__).resolve().parents[1] / 'templates/v2-gifts.html'
RECORDS = TEMPLATE.parents[1] / 'v2/assets/records/gifts'
DONORS = {
    '118950898RR0001': 'Halifax Foundation', '119281640RR0001': 'Vancouver Foundation',
    '870389368RR0001': 'Community Foundation of Nova Scotia', '858635675RR0001': 'Mental Health Foundation of Nova Scotia',
    '108074436RR0001': 'Calgary Foundation',
    '896568417RR0001': 'CanadaHelps',
    '817729346RR0001': 'Canadian Olympic Foundation',
    '137929451RR0002': 'Canadian Tire Jumpstart Charities',
    '118837483RR0001': 'Canucks for Kids Fund',
    '853376531RR0001': 'Community Foundation of Newfoundland and Labrador',
    '890011190RR0001': 'Community Foundation of Prince Edward Island',
    '122437072RR0001': 'Edmonton Community Foundation',
    '881979124RR0001': 'Fondation du Grand Montréal',
    '784055915RR0001': 'Gord Downie & Chanie Wenjack Fund',
    '890847189RR0001': 'Jays Care Foundation',
    '817387277RR0001': 'Mastercard Foundation',
    '108099979RR0001': 'Terry Fox Foundation',
    '136491875RR0001': 'Toronto Foundation',
    '119300960RR0001': 'Winnipeg Foundation',
    '889101978RR0001': 'Yellowknife Community Foundation',
}
# Earlier three-year manifests predate the giftSources field.
GIFT_RESOURCES = {
    "2022": "af071c2f-e88d-4d9f-9d1c-173bcb161d3e",
    "2023": "c603fe1f-cc4c-480e-b1cd-7fd949c42487",
    "2024": "8195b2cb-ce2d-4cd2-b829-6d07f4959f49",
}
COLORS = ['#9ee6c6', '#e8ba83', '#94c7e4', '#c9aadd', '#859c91']


def gift_url(manifest, year):
    source = manifest['sources'][year]
    if 'giftSources' in manifest:
        url = manifest['giftSources'][year]
    else:
        resource = GIFT_RESOURCES[year]
        url = f'{source}/resource/{resource}/download/qualified_donees_{year}_updated.csv'
    if not url or urlsplit(url).scheme != 'https' or urlsplit(url).hostname != 'open.canada.ca':
        raise ValueError(f'Review the official gift file for {year}')
    return url


def periods_for(bn, rows, manifest, registered):
    periods = []
    seen = {}
    for row in rows:
        if len(row) != 9:
            raise ValueError(f'Unexpected filing shape for {bn}')
        # Count even omitted returns. The full tool uses each occurrence in its link.
        day, year = row[0], str(row[1])
        date.fromisoformat(day)
        key = f'{day}_{year}'
        occurrence = seen.get(key, 0)
        seen[key] = occurrence + 1
        filing = key if not occurrence else f'{key}_{occurrence}'
        count, total, gifts = row[6:]
        if not count or not total or not gifts:
            continue
        amounts = [g[2] for g in gifts]
        if (len(gifts) != min(count, manifest['grantLimit']) or min(amounts) <= 0
                or amounts != sorted(amounts, reverse=True) or sum(amounts) > total
                or (len(gifts) == count and sum(amounts) != total)):
            raise ValueError(f'Review the source filing {bn}, {day}')
        entries = [[person, name or person or 'Unnamed recipient', amount, person in registered]
                   for person, name, amount in gifts]
        periods.append(dict(day=day, source=manifest['sources'][year], csv=gift_url(manifest, year),
                            count=count, total=total, filing=filing, entries=entries))
    if not periods:
        raise ValueError(f'No matched gifts for selected donor {bn}')
    return periods


def snapshot(location):
    def read(name):
        raw = (urlopen(urljoin(location.rstrip('/')+'/', name), timeout=35).read() if location.startswith('https://')
               else (Path(location)/name).read_bytes())
        return json.loads(gzip.decompress(raw) if name.endswith('.gz') else raw)
    manifest = read('manifest.json')
    registered = {r[0] for r in read('index.json.gz')}
    output = {}
    for bn, label in DONORS.items():
        rows = read('data/' + str(int(bn[:9]) % manifest['buckets']) + '.json')[bn]
        output[bn] = dict(name=label, periods=periods_for(bn, rows, manifest, registered))
    return output, date.fromisoformat(manifest['built'])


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
    data, built = snapshot(parser.parse_args().source)
    bn = next(iter(DONORS))
    period = data[bn]['periods'][0]
    first = period['entries'][0]
    source = 'https://coolcode.ca/charityflows/'
    share = source + '#charity=' + bn + '&amp;period=' + period['filing']
    donee = f' · Donee BN {first[0]}' if first[0] else ' · filed without a recognized donee number'
    values = {
        'built': f'<time datetime="{built.isoformat()}">{built.day} {built:%b %Y}</time>',
        'number': f'· {len(data)} charities',
        'donors': ''.join(f'<option value="{key}">{escape(DONORS[key])}</option>'
                          for key in sorted(DONORS, key=lambda k: (k != bn, DONORS[k]))),
        'periods': ''.join(f'<option value="{i}">{p["day"]}</option>' for i,p in enumerate(data[bn]['periods'])),
        'recipients': ''.join(f'<option value="{i}">{escape(g[1])}</option>' for i,g in enumerate(period['entries'])),
        'chart': initial_chart(period['entries'], period['total']),
        'summary': f'<strong>{money(period["total"])}</strong> across {period["count"]:,} grouped gift entries',
        'detail': f'<strong>{escape(first[1])}</strong> · {money(first[2])} CAD · {first[2]/period["total"]:.1%} of matched gifts',
        'keys': f'Donor BN {bn} · Fiscal period ending {period["day"]}.',
        'equation': f'{escape(first[1])}{donee}. {money(first[2])} ÷ {money(period["total"])} CAD × 100 = {first[2]/period["total"]:.1%} of matched gifts.',
        'links': f'<a id="gf-record" href="{share}">Donor return in Charity Flows</a><a id="gf-cra" href="{escape(period["csv"])}">CRA {period["filing"].split("_")[1]} qualified-donees CSV</a>',
    }
    html = TEMPLATE.read_text()
    for key, value in values.items():
        html, count = re.subn(rf'(<!-- gf:{key} -->).*?(<!-- /gf:{key} -->)',lambda m:m[1]+value+m[2],html,flags=re.S)
        assert count == 1
    # Only the initial donor travels with the panel. Each other history loads
    # when requested, including its exact return keys and CRA source links.
    RECORDS.mkdir(parents=True, exist_ok=True)
    for key, donor in data.items():
        if key == bn:
            continue
        blob = json.dumps(donor.pop('periods'), ensure_ascii=False, separators=(',', ':')).encode()
        (RECORDS / f'{key}.json').write_bytes(blob)
        donor['version'] = sha256(blob).hexdigest()[:12]
    payload = json.dumps(data, ensure_ascii=False, separators=(',', ':')).replace('<', r'\u003c')
    TEMPLATE.write_text(re.sub(r'(<script type="application/json" id="gf-data">).*?(</script>)',lambda m:m[1]+payload+m[2],html,flags=re.S))


if __name__ == '__main__':
    main()
