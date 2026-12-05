"""Rebuild the broadband quiz and modem panel from Archive Shelf's indexed PDFs."""
import argparse
import hashlib
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[2]
BASE = 'https://coolcode.ca/archive-shelf/'


def reports(root):
    shelf = root / 'archive-shelf'
    raw = (shelf / 'archive-pages.js').read_text()
    index = json.loads(raw.split('=', 1)[1].strip().rstrip(';'))
    result = {}
    for date, page in [('2003-09-23', 5), ('2006-08-15', 7), ('2008-06-12', 4), ('2010-05-10', 3)]:
        issue = next(row for row in index if row['date'] == date)
        if hashlib.sha256((shelf / issue['file']).read_bytes()).hexdigest() != issue['sha256']:
            raise ValueError(f'Reindex {date} before reviewing the findings')
        fragment = f'#page={page}'
        result[date[:4]] = dict(text=issue['pages'][page-1], label=f"{issue['label']}, page {page}",
                               pdf=BASE + issue['file'] + fragment, source=issue['original'] + fragment,
                               key=f'{date}.{page}')
    return result


def read(report, pattern):
    match = re.search(pattern, report['text'])
    if not match:
        raise ValueError(f"Review the wording on {report['label']}")
    return tuple(map(int, match.groups()))


def mine(root=ROOT):
    reports_by_year = reports(root)
    early, phone, middle, late = reports_by_year.values()
    bc, east = read(early, r'households \((\d+)%\) in British Columbia regularly using the Internet at home .*?only (\d+)% of households in the Atlantic provinces')
    large, medium, small = read(early, r'About (\d+)% of large firms .*?compared with (\d+)% of medium-size firms and (\d+)% of small firms')
    people, unserved = read(early, r'As of July 2003, (\d+)% of the Canadian population .*?However, (\d+)% of Canadian communities')
    telephone, fast = read(phone, r'while (\d+)% used a telephone line .*?about (\d+)% reported it was a high-speed connection')
    y07, y05 = read(middle, r'An estimated (\d+)% of people who accessed .*?high-speed connection in 2007, up from (\d+)% two years earlier')
    y09, crosscheck = read(late, r'home in 2009, (\d+)% did so with a high-speed connection, up from (\d+)% two years earlier')
    urban, rural, unavailable = read(late, r'majority \((\d+)%\) of home users living in communities with a population of 10,000 or more .*?compares with (\d+)% .*?one-half \((\d+)%\) reported')
    if crosscheck != y07 or (bc, east, large, medium, small, people, unserved, telephone, fast, y05, y07, y09, urban, rural, unavailable) != (
            61, 39, 84, 71, 56, 86, 72, 44, 59, 80, 88, 92, 94, 84, 50):
        raise ValueError('Review the questions, distractors and interpretation against the new estimates')

    cards = []
    def card(key, report, other, title, fact, method, question, answer, options, evidence):
        cards.append(dict(id='broadband-' + key, topic='Dial-up and broadband in Canada', title=title,
                          fact=fact, method=method, question=question, answer=answer, options=options,
                          evidence=[dict(label=k, value=v, url=r['pdf']) for k, v, r in evidence],
                          record=BASE + '?pair=' + report['key'] + ',' + other['key'] + '#reader',
                          source=report['source'], publisher='Statistics Canada',
                          snapshot='The Daily, ' + report['label'], input=report['pdf']))

    card('phone', phone, early, 'A phone line could carry broadband',
         f'In 2005, about {fast}% of Canadian home internet users who connected by telephone line said they had a high-speed connection.',
         'The two percentages have different bases. The second covers only telephone-line users. DSL could deliver broadband over a telephone line, so counting every phone line as dial-up would overstate dial-up use.',
         'In 2005, roughly what share of Canadian home internet users on a telephone line reported high-speed access?',
         f'{fast}%', ['4%', '24%', '59%', '94%'],
         [('Home users connecting by telephone line', f'{telephone}%', phone),
          ('Telephone-line users reporting high speed', f'About {fast}%', phone)])
    card('coverage', early, late, 'Count people, then count communities',
         f'In July 2003, {people}% of Canadians lived in communities with cable or DSL broadband, yet {unserved}% of Canadian communities lacked broadband service.',
         'A community counts once in the second figure regardless of its size. The first figure counts residents of served communities. It does not measure subscriptions or service at every address.',
         'In July 2003, what share of Canadian communities still lacked broadband according to Statistics Canada?',
         f'{unserved}%', ['14%', '28%', '50%', '72%'],
         [('Population in communities with cable or DSL broadband', f'{people}%', early),
          ('Communities without broadband', f'{unserved}%', early)])
    card('coasts', early, phone, 'Broadband on two coasts',
         f'In a 2003 Statistics Canada report, {bc}% of regular home internet households in BC used broadband, compared with {east}% in Atlantic Canada.',
         f'Subtract {east} from {bc}. Both rates cover households that regularly used the internet at home. Atlantic Canada combines provinces. The year in the finding is the publication year.',
         'How wide was the BC–Atlantic broadband gap among regular home internet households in the September 2003 report?',
         f'{bc-east} percentage points', [f'{n} percentage points' for n in (8, 12, 22, 39)],
         [('British Columbia', f'{bc}%', early), ('Atlantic provinces', f'{east}%', early)])
    card('firms', early, middle, 'High-speed access by firm size',
         f'In 2002, about {large}% of large Canadian firms using the internet had high-speed access. Among small firms using the internet, the share was {small}%.',
         'Compare the three firm sizes in the private-sector results. Each share uses internet-connected firms in that size group as its base.',
         'What share of medium-sized Canadian firms using the internet had high-speed access in 2002?',
         f'{medium}%', ['34%', '56%', '71%', '84%'],
         [('Large firms', f'About {large}%', early), ('Medium-sized firms', f'{medium}%', early),
          ('Small firms', f'{small}%', early)])
    card('home', late, middle, 'Nine in ten by 2009',
         f'Among Canadian home internet users, the share using high speed reached {y09}% in 2009, up from {y07}% in 2007.',
         'The 2008 and 2010 reports both give the same 2007 figure. Both surveys covered people aged 16 or older. The 2005 comparison in the 2008 report covered ages 18 and up.',
         'In 2009, what share of Canadian home internet users had a high-speed connection?',
         f'{y09}%', ['72%', '80%', '88%', '92%'],
         [('2005, ages 18 and up', f'{y05}%', middle), ('2007, ages 16 and up', f'{y07}%', middle),
          ('2009, ages 16 and up', f'{y09}%', late)])
    card('towns', late, early, 'Where high speed was still out of reach',
         f'In 2009, {urban}% of Canadian home internet users in communities of at least 10,000 people used high speed, compared with {rural}% in smaller communities.',
         'Compare users in the two population groups. The availability question covers only home users in smaller communities who lacked high speed. It asks about cable or telephone service.',
         'In 2009, what share of home internet users without high speed in smaller Canadian communities said high-speed cable or telephone service was unavailable?',
         f'{unavailable}%', ['8%', '16%', '50%', '84%'],
         [('At least 10,000 residents', f'{urban}% used high speed', late),
          ('Fewer than 10,000 residents', f'{rural}% used high speed', late),
          ('Smaller communities, home users without high speed', f'{unavailable}% reported neither service available', late)])

    series = [dict(year=y, share=v, age=a, page=r['label'], pdf=r['pdf'], original=r['source'])
              for y, v, a, r in [(2005, y05, 18, middle), (2007, y07, 16, middle), (2009, y09, 16, late)]]
    return {'facts/data/broadband.json': cards, 'facts/experiences/broadband.json': series}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    for name, rows in mine().items():
        path = ROOT / name
        data = json.dumps(rows, ensure_ascii=False, indent=2) + '\n'
        if args.check:
            if path.read_text() != data:
                raise SystemExit(f'Review {name}')
        else:
            path.write_text(data)
