"""Build keeper questions from a reviewed extract. No network required."""
import argparse
import json
from decimal import Decimal
from pathlib import Path

root = Path(__file__).resolve().parents[1]
edition = 'inputs/lightkeepers-2026-12-06.json'
data = json.loads((root / edition).read_text(), parse_float=Decimal)
overview, briefing, news = (data[key] for key in ('overview', 'briefing', 'announcement'))
base = 'https://coolcode.ca/'
cards = []


def add(key, section, title, fact, method, question, choices, answer, source, evidence):
    cards.append(dict(
        id='keepers-' + key, topic='Lighthouse keepers', title=title, fact=fact, method=method,
        question=question, options=choices, answer=answer, record=base+'lightkeeper/keepers/#'+section,
        publisher='Fisheries and Oceans Canada' if source is briefing else 'Canadian Coast Guard',
        source=source['url'], snapshot='Federal sources reviewed '+data['reviewed'],
        input=base+'facts/'+edition,
        evidence=[dict(label=k, value=str(v), **({'url':u[0]} if u else {})) for k,v,*u in evidence]))


add('work', 'work', 'Who watches the weather when the lamp runs itself?',
    'Canadian lightstations have automated lights. At some sites keepers still report marine weather and keep a radio watch when asked.',
    'Read the duties in the federal staffing briefing. Duties vary by site. Technical teams look after the lights themselves.',
    'Which task does the federal staffing briefing list for keepers at some Canadian lightstations?',
    ['Timing each flash by hand', briefing['keeper_example'], 'Setting cruise ship fees', 'Repairing the navigation lamp'],
    briefing['keeper_example'], briefing,
    [('Possible keeper duty', briefing['keeper_example']), ('Other duties', briefing['other_work']),
     ('Light repairs', briefing['light_repairs']), ('Automation', overview['automated'], overview['url'])])

start, end = briefing['automatic_operation_since'], briefing['move_year']
gap = end - start
add('move', 'move', 'The keepers moved years after automation',
    f'Carmanah Point and Pachena Point had automatic lights from {start}. Their keepers moved to other postings in {end}, {gap} calendar years later.',
    'Subtract the two calendar years. Unsafe ground prompted the moves. Both lights could continue operating.',
    'How many calendar years separate automatic operation at Carmanah and Pachena points from the keeper relocations?',
    ['0', '5', str(gap), '50'], str(gap), briefing,
    [('Sites', ' and '.join(briefing['relocations_confirmed'])), ('Automatic since', start),
     ('Move year', end, news['url']), ('Calendar years apart', gap)])

sites = overview['staffed_sites_as_listed_only']
other = news['other_staffed_bc_sites_in_july_2024']
add('sites', 'where', 'Why the staffing numbers need a date',
    f'The Coast Guard overview lists {sum(sites.values())} staffed sites, including 27 in B.C. Its 2024 relocation notice identified {other} other staffed B.C. sites.',
    'Add the three provincial figures to reproduce the overview. The department separately confirmed two relocations. The sources cannot establish a live national total or the number of employees.',
    'What does the Coast Guard overview count when it lists 27 in B.C., 23 in Newfoundland and Labrador and one in New Brunswick?',
    ['Individual employees', 'Staffed sites', 'Heritage designations', 'Lighted buoys'], 'Staffed sites', overview,
    [*sites.items(), ('Other staffed B.C. sites in the 2024 notice', other, news['url']),
     ('Confirmed relocations', ' and '.join(briefing['relocations_confirmed']), briefing['url'])])

n = overview['disused_sites_transferred_more_than']
add('heritage', 'overview', 'What happens to a retired lightstation?',
    f'Canada’s federal government has transferred more than {n} disused lightstations to new owners, including community groups.',
    'The Coast Guard reports a lower bound. A preserved tower alone tells us little about current staffing or whether its light still operates.',
    'What happened to more than 100 disused Canadian lightstations, according to the Coast Guard overview?',
    ['All became hotels', 'All reopened with keepers', 'They changed owners', 'All became weather stations'],
    'They changed owners', overview,
    [('Transferred sites', f'More than {n}'), ('Recipients include', 'Individuals, municipalities and community groups')])

signals = data['signals']
west, east = signals['pac-180'], signals['atl-487']
period = west['lit_seconds'] + west['dark_seconds']
assert period == east['lit_seconds'] + east['dark_seconds'] == 5
ratio = east['lit_seconds'] / west['lit_seconds']
add('flash', 'clock', 'The same five seconds on opposite coasts',
    f'Peggy’s Point and Carmanah Point both repeat every five seconds. The flash at Peggy’s Point lasts {ratio} times as long.',
    f'Divide the two published lit durations in the Coast Guard listings retrieved {signals["retrieved"]}. This compares time, independent of brightness or visibility.',
    'How many times as long is a flash at Peggy’s Point as a flash at Carmanah Point in the December 2026 snapshot?',
    ['2', '5', '10', str(ratio)], str(ratio), west,
    [(r['name'], f'{r["lit_seconds"]} s lit, {r["dark_seconds"]} s dark', r['url']) for r in (west, east)])

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--check', action='store_true')
args = parser.parse_args()
out = root / 'data/lightkeepers.json'
payload = json.dumps(cards, ensure_ascii=False, indent=2) + '\n'
if args.check:
    if out.read_text() != payload:
        raise SystemExit('Keeper facts differ from the reviewed edition')
else:
    out.write_text(payload)
