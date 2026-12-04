"""Use national shares and separate September rail rates."""
import json
from _bench_snapshot import generate
from _record_cards import collection


def mine(raw):
    data = json.loads(raw)
    sources = data['sources']
    shares = {r['year']:r for r in data['shares']}[2025]
    assert [shares[k] for k in ('pipeline','marine','rail')] == [85,13,2]
    cards, add = collection('oil-exports', 'Canadian crude oil exports', 'Canada Energy Regulator',
                            sources['system']['url'], 'Reviewed December 4, 2026')
    add('modes', 'pipepulse/oil-by-rail/#barrels', 'Where would 100 barrels go?',
        'For every 100 barrels of Canadian crude oil exported in 2025, roughly 85 went by pipeline, 13 by ship and two by rail.',
        'Read the rounded national export shares in Figure 5. A pipeline can also carry oil to a marine terminal before export.',
        'About how many of every 100 barrels of Canadian crude exports went by rail in 2025?',
        2, ['13','15','85'], [('Pipeline','85%'), ('Marine','13%'), ('Rail','2%')])
    rail = {r['year']:r['barrelsPerDay'] for r in data['septemberRail']}
    assert (rail[2019],rail[2026]) == (319594,92018)
    add('september', 'pipepulse/oil-by-rail/#sep-2026', 'Two Septembers on the railway',
        'Canada exported 92,018 barrels of crude oil per day by rail in September 2026, down about 71% from September 2019.',
        'Divide the change in the two September daily averages by the September 2019 average. The two months alone cannot explain the change.',
        'How much lower was the September daily average for Canadian crude exports by rail in 2026 than in 2019?',
        'About 71%', ['About 7%','About 29%','About 90%'],
        [('September 2019','319,594 barrels/day'), ('September 2026','92,018 barrels/day')])
    cards[-1]['source'] = sources['rail']['url']
    return cards


if __name__ == "__main__":
    generate("oil-exports", "pipepulse", "d17c4a9ccc0cab4a4f03cd501c45aac7de54a787",
             "web/export-examples.json", "f83c9c87d4ab805e471514cbae09949b24ebce9cd034edd5d8638b9cffd549ce", mine)
