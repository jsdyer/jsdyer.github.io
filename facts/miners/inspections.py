"""Rebuild dated inspection questions. The pinned tool commit holds the raw rows and aggregation code."""
import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = 'https://github.com/jsdyer/inspectiontrail/tree/83fa8e19bf9a1e524398b543424cf82842a9adff'
FILE = 'inspections-2026-12-06.json'
data = json.loads((ROOT/'inputs'/FILE).read_text())
t,s,q = (data[k] for k in ('toronto','surrey','quebec'))
publishers = {
    'toronto': ('City of Toronto · DineSafe', 'https://open.toronto.ca/dataset/dinesafe/', 'Open Government Licence – Toronto'),
    'surrey': ('City of Surrey · Fraser Health inspection reports','https://www.arcgis.com/home/item.html?id=320cec8503034bb997d8f6e57690dd5d','Contains information licensed under the Open Government License – City of Surrey'),
    'quebec': ('MAPAQ · Données Québec','https://www.donneesquebec.ca/recherche/dataset/515374ee-ce34-464f-9875-7d1af3fa9b2a','Adapted from Gouvernement du Québec, MAPAQ, CC BY 4.0 (https://creativecommons.org/licenses/by/4.0/)')
}
rows=[]
def add(key,city,title,fact,method,question,answer,others,counts):
    publisher,url,licence=publishers[city]
    rows.append(dict(id='inspections-'+key,topic='Restaurant inspection records',title=title,fact=fact,
        method=method+' The live totals can change. The pinned edition includes the input rows and scripts/questions.py.',
        question=question,answer=answer,options=[others[0],answer,*others[1:]],
        evidence=[dict(label=k,value=f'{v:,}') for k,v in counts]+[dict(label='Reproduce the totals',value='Dated files and calculation',url=SOURCE)],
        record='https://coolcode.ca/inspectiontrail/#questions',source=url,publisher=publisher,
        snapshot='Checked '+data[city]['checked'][:10]+' · '+licence+'. A historical record cannot establish current conditions.',
        input='https://coolcode.ca/facts/inputs/'+FILE))
assert t['conditional']==t['later']+t['no_later']
pct=lambda n,d:f'{100*n/d:.1f}%'
add('pass','toronto','A pass with findings',
    f'In Toronto’s December 2026 DineSafe download, {t["graded_pass"]:,} of {t["pass_groups"]:,} Pass entries included a graded observation.',
    'Group observations by establishment, date and status. Count each Pass group once if any observation was graded minor, significant or crucial.',
    'What share of Toronto Pass entries had a graded observation in this file?',pct(t['graded_pass'],t['pass_groups']),['0%','7.2%','81.4%'],
    [('Pass groups',t['pass_groups']),('With a graded observation',t['graded_pass'])])
add('next','toronto','After a conditional pass',
    f'After a Toronto conditional pass with a later date on file, the next date showed only Pass in {t["only_pass"]:,} of {t["later"]:,} cases in the December 2026 download.',
    'Count each conditional date once per establishment ID. Skip same-day changes and exclude dates with no later entry. The next date may concern different issues.',
    'When another date was available, how often did the next date show only Pass?',pct(t['only_pass'],t['later']),['42.0%','63.2%','100%'],
    [('With later date',t['later']),('Only Pass next',t['only_pass']),('No later date',t['no_later'])])
add('critical','surrey','Two columns worth reading',
    f'In Surrey’s 2022–26 inspection file, {s["other"]:,} of {s["zero"]:,} rows with zero critical findings still listed a non-critical finding.',
    'Keep rows with an explicit zero in the critical column. Count those with a positive non-critical count. Missing critical counts are excluded.',
    'How often did a Surrey row with zero critical findings still list another finding?',pct(s['other'],s['zero']),['0%','4.8%','72.3%'],
    [('Zero critical',s['zero']),('Positive other count',s['other'])])
add('follow','surrey','Return visits in the Surrey file',
    f'Surrey labelled {s["follow"]:,} of {s["rows"]:,} inspection rows as follow-ups in the file spanning July 2022 to April 2026.',
    'Count the Follow-Up label across all rows. A visit type alone cannot tell us whether an earlier issue was resolved.',
    'What share of Surrey inspection rows were marked Follow-Up?',pct(s['follow'],s['rows']),['1.2%','41.0%','83.5%'],
    [('Follow-up rows',s['follow']),('All rows',s['rows'])])
add('delay','quebec','The date behind a new conviction listing',
    f'Québec food conviction rows published from December 2024 to December 2026 had a median gap of {q["median"]:,} days from offence to publication.',
    'Subtract the offence date from the publication date for each row. Keep nonnegative intervals and take their median. This includes time before judgment. Verify the historical operator.',
    'What was the median delay from offence to publication in the Québec file?',f'{q["median"]:,} days',['9 days','61 days','730 days'],
    [('Dated rows',q['dated']),('At least 365 days',q['year']),('Median days',q['median'])])
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--check',action='store_true')
out=ROOT/'data/inspections.json'
text=json.dumps(rows,ensure_ascii=False,indent=2)+'\n'
if parser.parse_args().check:
    if out.read_text()!=text:raise SystemExit('Inspection facts differ from the reviewed input')
else:out.write_text(text)
