"""Reproduce seven threshold questions from the dated public-source extract."""
import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INPUT = 'inputs/fees-2026-12-06.json'
OUTPUT = ROOT / 'data/fees-and-thresholds.json'
BASE = 'https://coolcode.ca/'
data = json.loads((ROOT / INPUT).read_text())
cards = []


def add(key, title, fact, method, question, options, answer, record, publisher, period, evidence):
    cards.append(dict(
        id='threshold-' + key, topic='Fees and thresholds', title=title, fact=fact,
        method=method, question=question, options=options, answer=answer,
        record=BASE + record, source=data[key]['source'], publisher=publisher,
        snapshot=period + ' · Reviewed ' + data['reviewed'], input=BASE + 'facts/' + INPUT,
        evidence=[dict(label=k, value=v, **({'url':url[0]} if url else {})) for k,v,*url in evidence],
    ))


c = data['care']
reduction = min(c['maximum'], c['example_fee'] - c['floor'])
add('care', 'Why a $900 child care reduction can stop at $750',
    'Under B.C.’s ordinary 2026–27 rules, a $950 monthly full-time infant group care fee can fall by $750 even though the category maximum is $900.',
    'Choose “Try a $950 fee” in Care Compass. Assume approval, monthly billing, five days a week and more than four hours a day. The ordinary $200 parent fee floor limits the reduction. Other benefits and exceptions are outside this example.',
    'How much can the ordinary B.C. fee reduction take off a $950 monthly full-time infant group care fee in 2026–27?',
    ['$200','$750','$900','$950'], f'${reduction:,}', 'carecompass/bc-child-care-funding/',
    'Government of British Columbia', 'Child Care Fee Reduction Initiative, 2026–27',
    [('Example monthly fee',f"${c['example_fee']:,}"),('Category maximum',f"${c['maximum']:,}"),
     ('Ordinary monthly floor',f"${c['floor']:,}"),('Largest reduction here',f'${reduction:,}')])

r = data['rent']
rent, profit = (round(r[k + '_thousands'] * 1000) for k in ('rent','profit'))
extra = rent * r['example_rise_percent'] // 100
loss = extra - profit
add('rent', 'When restaurant rent overtakes profit',
    'A 30% rent rise alone would turn average 2024 profit into an $810 loss for Canadian full-service restaurants in the $30,000–$5 million revenue band.',
    'Use the Canadian means for incorporated and unincorporated businesses. Published profit already includes rent. Subtract only the hypothetical increase, keeping revenue and all other costs fixed. The result cannot tell us how many restaurants would lose money.',
    'In the 2024 Canadian full-service restaurant example, what happens to $22,200 mean profit if $76,700 mean rent rises 30% and nothing else changes?',
    ['$810 profit','$23,010 loss','$810 loss','$6,660 profit'], f'${loss:,} loss',
    'businessbench/rent-and-profit/', 'Innovation, Science and Economic Development Canada',
    '2024 Financial Performance Data, NAICS 722511',
    [('Canadian businesses',f"{r['businesses']:,}"),('Mean annual rent · grade C',f'${rent:,}',r['expenses']),
     ('Mean net profit · grade B',f'${profit:,}'),('Added rent',f'${extra:,}'),('Modelled annual loss',f'${loss:,}')])

w = data['webb']
share = w['approved'] * 100 / w['requested']
add('webb', 'The competition for Webb telescope time',
    'In Cycle 5, the James Webb Space Telescope approved about eight of every 100 primary hours requested in its General Observer program.',
    'Divide approved primary hours by requested primary hours across all subjects. This measures time. Individual proposals request different amounts, so their acceptance rate can differ.',
    'Roughly how many of every 100 requested primary hours did Webb approve in General Observer Cycle 5?',
    ['2','8','25','80'],str(round(share)), 'planetpapers/webb-observing-time/',
    'Space Telescope Science Institute', 'Webb General Observer Cycle 5 selection',
    [('Requested primary hours',f"{w['requested']:,}"),('Approved primary hours',f"{w['approved']:,}"),
     ('Approved share',f'{share:.2f}%')])

n = data['north']
gap = (n['arctic_bay'] - n['iqaluit']) * n['example_kg'] / 100
add('north','Two destinations for the same frozen fruit',
    'At December 2026 Nutrition North air rates, 100 kg of eligible frozen fruit would attract $835 more subsidy in Arctic Bay than in Iqaluit.',
    'Use the high air rate for eligible frozen fruit in each Nunavut community. Multiply the difference per kilogram by shipment weight. This compares potential subsidies. Freight bills, actual claims and shelf prices can vary.',
    'At the December 2026 rates, how much more subsidy would 100 kg of eligible frozen fruit flown to Arctic Bay attract than the same shipment to Iqaluit?',
    ['$83.50','$375','$835','$1,210'],f'${gap:,.0f}', 'priceatlas/nutrition-north/',
    'Nutrition North Canada','Community map and eligible products, December 2026',
    [('Frozen fruit by air','High rate',n['categories']),('Arctic Bay',f"${n['arctic_bay']/100:.2f} per kg"),
     ('Iqaluit',f"${n['iqaluit']/100:.2f} per kg"),('Difference for 100 kg',f'${gap:,.0f}')])

d = data['duty']
base = d['example_stakes'] - d['example_prizes']
tax = base * d['rate_percent'] // 100
add('duty','Why a 40% duty can take 2% of stakes',
    'Under the UK’s April 2026 Remote Gaming Duty rate, £1 million staked and £950,000 paid in eligible prizes can mean £20,000 in duty.',
    'Take cash stakes from UK customers in one accounting period wholly under the new rate. Deduct qualifying cash prizes and apply 40% to the remainder. Assume no earlier losses or other adjustments. The operator still has operating expenses.',
    'What UK Remote Gaming Duty applies at 40% to £1 million of qualifying stakes less £950,000 of deductible prizes, with no other adjustments?',
    ['£20,000','£50,000','£380,000','£400,000'],f'£{tax:,}', 'gamblingregulatorwatch/remote-gaming-duty/',
    'HM Revenue & Customs','Excise Notice 455a, rate from 1 April 2026',
    [('Example stakes',f"£{d['example_stakes']:,}"),('Cash prizes',f"£{d['example_prizes']:,}"),
     ('Taxable amount',f'£{base:,}'),('Duty',f'£{tax:,}'),('Share of stakes',f"{tax/d['example_stakes']:.0%}")])

f = data['foundation']
assert f['example_average'] > f['split'] > f['threshold']
lower = round(f['split'] * f['lower_percent'] / 100)
upper = round((f['example_average'] - f['split']) * f['upper_percent'] / 100)
add('foundation','The first million gets a different rate',
    'Under Canada’s 2026 rules, a foundation averaging $10 million in qualifying property can have a basic annual spending requirement of $485,000.',
    'Use the preceding 24 months’ average value of property outside direct charitable or administrative use. Apply 3.5% to the first million and 5% to the rest for a full year before adjustments or credits. Spending on the foundation’s own charitable activities can count.',
    'What is the ordinary full-year Canadian foundation disbursement quota on a $10 million qualifying property average under 2026 rules, before adjustments?',
    ['$35,000','$350,000','$485,000','$500,000'],f'${lower+upper:,}', 'charityflows/disbursement-quota/',
    'Canada Revenue Agency','Disbursement quota calculation, December 2026',
    [('First $1 million at 3.5%',f'${lower:,}'),('Remaining $9 million at 5%',f'${upper:,}'),
     ('Basic annual quota',f'${lower+upper:,}')])

t = data['torix']
samples = t['example_days'] * 24 * 60 // t['example_minutes']
discard = samples // 20
add('torix','The busiest 36 hours can drop out',
    'In a 30-day model of Toronto Internet Exchange burst pricing, setting aside the top 5% of five-minute readings leaves out 36 hours of traffic.',
    'Sort complete five-minute readings in one direction from highest to lowest. Set aside 5% and take the next reading. Add five busy minutes in IX Ledger to see that reading jump. TorIX looks for sustained exceedance. This teaching model cannot predict an upgrade from one month.',
    'In a 30-day example with complete five-minute readings, how many hours do the busiest 5% of readings represent?',
    ['5 hours','12 hours','24 hours','36 hours'],f"{discard*t['example_minutes']//60} hours",
    'ix-ledger/95th-percentile-billing/?busy=433','Toronto Internet Exchange','TorIX 2026 pricing and a simulated traffic month',
    [('Five-minute readings',f'{samples:,}'),('Readings set aside',f'{discard:,}'),
     ('First remaining rank',str(discard+1)),('10 Gbps burst and full annual prices before extras',
     f"${t['burst_annual']:,} and ${t['full_annual']:,} CAD",t['guide'])])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    args = parser.parse_args()
    text = json.dumps(cards,ensure_ascii=False,indent=2) + '\n'
    if args.check:
        if OUTPUT.read_text(encoding='utf-8') != text:
            raise SystemExit('Review the dated extract and regenerate fees-and-thresholds.json')
    else:
        OUTPUT.write_text(text,encoding='utf-8')
