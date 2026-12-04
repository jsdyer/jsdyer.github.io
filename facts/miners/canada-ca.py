"""Rebuild the November 2026 Canada.ca quiz from the reviewed monthly extract."""
import argparse
import hashlib
import json
from pathlib import Path
from urllib.parse import urlencode

ROOT = Path(__file__).resolve().parents[1]
INPUT = 'inputs/canada-ca-2026-11.json'
BASE = 'https://coolcode.ca/canadaanalytics/'
data = json.loads((ROOT / INPUT).read_text())
months = data['months']
assert months == [f'{2023 + (m+11)//12}-{(m+11)%12+1:02d}' for m in range(36)]
series = {r['label']: r for r in data['series']}
values = {k: list(map(int, r['raw'])) for k, r in series.items()}
assert all(len(v) == len(months) for v in values.values())
rows = []


def chart(keys, start):
    params = {'from': months[start], 'to': months[-1]}
    if len(keys) > 1 and 'Visits' in keys:
        params['index'] = '1'
    for suffix, key in zip(('', '2'), keys):
        params['group'+suffix] = series[key]['group']
        params['label'+suffix] = key
    return BASE + '?' + urlencode(params) + '#chart-title'


def add(slug, title, fact, question, answer, others, method, keys, start=-13):
    evidence = []
    for key in keys:
        v = values[key]
        if start == -24:
            pairs = [('Dec 2024 to Nov 2025', sum(v[-24:-12])), ('Dec 2025 to Nov 2026', sum(v[-12:]))]
        elif start == -36:
            pairs = [(months[i], v[i]) for i in sorted(range(36), key=v.__getitem__, reverse=True)[:2]]
        else:
            pairs = [(months[i], v[i]) for i in (-13, -1)]
        for period, number in pairs:
            evidence.append(dict(label=key+' · '+period, value=f'{number:,} · '+series[key]['group'],
                                 url=chart([key], start)))
    choices = sorted([answer, *others], key=lambda x: hashlib.sha256((slug+x).encode()).digest())
    rows.append(dict(id='canada-ca-'+slug, topic='Canada.ca traffic', title=title, fact=fact,
                     question=question, answer=answer, options=choices,
                     method=method+' The same person can visit repeatedly. Traffic classifications can include automated requests.',
                     evidence=evidence, record=chart(keys, start), source=data['catalog'],
                     publisher='Employment and Social Development Canada',
                     snapshot='Canada.ca monthly report, December 2023 to November 2026. Source updated '+data['sourceUpdated']+
                     '. The saved extract preserves these rows as the live window moves.',
                     input='/facts/'+INPUT))


linux, visits = values['GNU/Linux'], values['Visits']
growth = lambda old, new: 100*(new/old-1)
annual = lambda k: sum(values[k][-12:])
change = growth(linux[-13], linux[-1])
add('linux', 'Linux traffic more than doubled',
    f'Canada.ca visits classified as GNU/Linux rose from {linux[-13]:,} in November 2025 to {linux[-1]:,} in November 2026. All visits rose {growth(visits[-13],visits[-1]):.1f}%.',
    'How much did Canada.ca visits classified as GNU/Linux grow between November 2025 and November 2026?',
    f'{change:.0f}%', ['8%', '22%', '36%'],
    f'Divide each November change by its 2025 count. GNU/Linux accounted for {100*linux[-13]/visits[-13]:.2f}% of visits in the first month and {100*linux[-1]/visits[-1]:.2f}% in the second. This describes traffic to these sites.',
    ['GNU/Linux','Visits'])
year = growth(sum(linux[-24:-12]),sum(linux[-12:]))
add('linux-year', 'Does the increase hold over a whole year?',
    f'Canada.ca recorded {annual("GNU/Linux"):,} GNU/Linux visits in the year ending November 2026, up {year:.1f}% from the preceding 12 months.',
    'How many GNU/Linux visits did Canada.ca record from December 2025 through November 2026?',
    f'{annual("GNU/Linux")/1e6:.1f} million', ['2.7 million','14.9 million','40.6 million'],
    'Sum the twelve monthly counts on each side of December 2025. The annual increase is smaller than the November-to-November increase.',
    ['GNU/Linux'], -24)
gap = annual('mobile')-annual('desktop')
assert gap > 0
add('devices', 'A close finish for mobile and desktop',
    f'Canada.ca logged over 615 million visits each for mobile and desktop in the year ending November 2026. Mobile led by just {gap:,}.',
    'Which device category led Canada.ca visits over the year ending November 2026, and by roughly how much?',
    'Mobile by 357,000', ['Desktop by 357,000','Mobile by 12 million','Desktop by 12 million'],
    'Add the twelve monthly mobile counts and subtract the corresponding desktop total. Other device classifications can fall outside these two rows.',
    ['mobile','desktop'], -24)
assert months[visits.index(max(visits))] == '2025-04'
add('peak', 'The busiest month',
    f'April 2025 brought {max(visits):,} visits to Canada.ca, the most in any month from December 2023 through November 2026.',
    'Which month had the most Canada.ca visits between December 2023 and November 2026?',
    'April 2025', ['November 2026','March 2024','July 2025'],
    'Rank the 36 monthly counts. The two largest are shown here. The report alone cannot explain the peak.',
    ['Visits'], -36)
add('netscape', 'An old browser name still appears',
    f'Canada.ca classified {annual("Netscape")} visits as Netscape in the year ending November 2026. A browser label alone cannot confirm which software made a request.',
    f'Which legacy browser label accounted for {annual("Netscape")} Canada.ca visits in the year ending November 2026?',
    'Netscape', ['Lynx','Mosaic','Camino'],
    'Sum the monthly Netscape row. Browser identifiers can be imitated or misclassified.',
    ['Netscape'], -24)
ratio = values['GNU/Linux'][-1]/values['Chrome OS'][-1]
add('chrome', 'Linux and Chrome OS',
    f'In November 2026, Canada.ca recorded {ratio:.1f} GNU/Linux visits for every Chrome OS visit.',
    'In November 2026, roughly how many GNU/Linux visits did Canada.ca record per Chrome OS visit?',
    f'{ratio:.1f}', ['0.3','1.0','8.2'],
    'Divide the two operating system counts for the same month. The publisher lists these categories separately.',
    ['GNU/Linux','Chrome OS'])
search = values['Site Search (e50)']
add('search', 'More visits, fewer searches',
    f'Canada.ca visits rose between November 2025 and November 2026 while recorded site searches fell by {search[-13]-search[-1]:,}.',
    'As Canada.ca visits grew between November 2025 and November 2026, what happened to recorded site searches?',
    'Fell by about 306,000', ['Rose by about 306,000','Stayed unchanged','Doubled'],
    'Subtract November 2026 search events from November 2025 search events. A single visit can contain several searches.',
    ['Site Search (e50)','Visits'])
reddit = values['reddit.com']
add('reddit', 'Arriving from Reddit',
    f'Canada.ca visits attributed to reddit.com rose from {reddit[-13]:,} in November 2025 to {reddit[-1]:,} in November 2026.',
    'By what factor did Canada.ca visits attributed to reddit.com change from November 2025 to November 2026?',
    f'{reddit[-1]/reddit[-13]:.1f} times as many', ['Half as many','Twice as many','Ten times as many'],
    'Divide the later count by the earlier count in the referring domain table. Referrer information can be missing.',
    ['reddit.com'])

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--check', action='store_true')
out = ROOT / 'data/canada-ca.json'
text = json.dumps(rows, ensure_ascii=False, indent=2)+'\n'
if parser.parse_args().check:
    if out.read_text() != text:
        raise SystemExit('Canada.ca facts differ from the saved inputs')
else:
    out.write_text(text)
