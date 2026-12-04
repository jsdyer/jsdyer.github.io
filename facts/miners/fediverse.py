"""Keep FediDB's software totals separate from its domain directory."""
import json
from _bench_snapshot import generate
from _record_cards import collection


def mine(raw):
    f = json.loads(raw)['editions']['2026-11-29']
    cards, add = collection('fediverse', 'Fediverse networks', 'FediDB',
                            'https://fedidb.com/datasets', 'November 29, 2026 weekly exports')
    rows = f['countries']
    pix = [r for r in rows if r[1] == 'pixelfed']
    servers, active = [(sum(r[i] for r in pix), sum(r[i] for r in rows)) for i in (2, 4)]
    assert servers == (459, 22395) and active == (147125, 806400)
    add('photos', 'fedifootprint/?view=software&week=2026-11-29#rankings', 'A small share of servers',
        'Pixelfed accounted for 2.0% of servers and 18.2% of monthly active accounts in FediDB’s November 29, 2026 hosting export.',
        'Sum Pixelfed across hosting countries. Divide each count by the corresponding total across all software. One person can use several accounts.',
        'What share of monthly active accounts used Pixelfed in this hosting export?',
        '18.2%', ['2.0%', '9.1%', '36.4%'],
        [('Pixelfed servers', '459 of 22,395'), ('Monthly active accounts', '147,125 of 806,400')])
    ca = f['servers']['country']['Canada']
    assert (ca['servers'], ca['reporting'], ca['active'], ca['top'][0]) == (375,326,14217,['techhub.social',3509])
    add('canada', 'fedifootprint/?view=domains&scope=country&focus=Canada&week=2026-11-29#rankings',
        'One domain in the Canadian hosting list',
        'On November 29, 2026, techhub.social accounted for nearly a quarter of monthly active accounts reported by Canadian-hosted domains in FediDB.',
        'Divide 3,509 by 14,217 in the separate server directory. Only 326 of 375 domains reported activity. Hosting country cannot identify where account holders live.',
        'Which Canadian-hosted domain reported 3,509 monthly active accounts in this edition?',
        ca['top'][0][0], [r[0] for r in ca['top'][1:4]],
        [('Domain', '3,509'), ('Reporting domains together', '14,217'), ('Share', '24.7%')])
    return cards


if __name__ == "__main__":
    generate("fediverse", "fedifootprint", "b8393dcbdffe534f97ad19be50db8f0fe5b139f4",
             "web/data/archive.json", "ec80443a4ab8e13de07a9f94164fbcf92d7b985f486375ec0ca21f8e25e7b88d", mine)
