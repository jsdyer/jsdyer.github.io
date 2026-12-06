"""Find large changes between comparable provincial road bulletin counts."""
from datetime import timedelta
from latest_data import story, utc

REGIONS = [
    ('ab/', 'alberta/', 'Alberta', 'Alberta 511 via Esri Canada', 'https://www.arcgis.com/home/item.html?id=092290a24e14457fad68ca404f00b477'),
    ('nb/', 'new-brunswick/', 'New Brunswick', 'New Brunswick 511 via Esri Canada', 'https://www.arcgis.com/home/item.html?id=06aee05706894b7cb370628662167e38'),
    ('', '', 'British Columbia', 'DriveBC', 'https://www.drivebc.ca/'),
    ('mb/', 'manitoba/', 'Manitoba', 'Manitoba 511 via Esri Canada', 'https://www.manitoba511.ca/'),
    ('on/', 'ontario/', 'Ontario', 'Ontario 511 via Esri Canada', 'https://511on.ca/'),
]


def roads(fetch):
    for folder, path, province, publisher, source in REGIONS:
        captures = fetch('roadpulse/data/' + folder + 'index.json')['captures']
        best = {}
        for new, old in zip(captures, captures[1:]):
            if not new.get('scope') or new['scope'] != old.get('scope'):
                continue
            start, end = utc(old['capturedAt']), utc(new['capturedAt'])
            if not timedelta(0) < end-start <= timedelta(hours=9):
                continue
            a, b = old['count'], new['count']
            delta = abs(b-a)
            if min(a,b) <= 0 or delta < max(10, a/10):
                continue
            day = end.date()
            if day in best and best[day][0] >= delta:
                continue
            best[day] = delta, story(
                f'{province}-{day}', new['capturedAt'], 'Road reports compared',
                f'{province} road listings {"rose" if b>a else "fell"} from {a:,} to {b:,}',
                f'Compare the {start:%d %b %H:%M} and {end:%d %b %H:%M} UTC snapshots in Road Pulse. '
                'These counts include published road work. Reports can be added, revised or withdrawn. '
                'The difference alone cannot tell us how many roads closed or reopened.',
                '/roadpulse/'+path+'#explorer', source, publisher, 3)
        for _, item in best.values():
            yield item
