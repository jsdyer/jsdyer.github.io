"""Compare approved positions and positive assessment counts within a fixed edition."""
import json
from _bench_snapshot import generate
from _record_cards import collection


def mine(raw):
    data = json.loads(raw)
    rows = data['quarters']
    assert [r['quarter'] for r in rows]==['2025Q3','2025Q4','2026Q1','2026Q2']
    assert max(rows,key=lambda r:r['positions'])==rows[1]
    assert max(rows,key=lambda r:r['lmias'])==rows[0]
    assert (rows[1]['positions'],rows[1]['lmias'])==(47487,12230)
    cards,add=collection('lmia','Canadian labour assessments','Employment and Social Development Canada',
                         data['dataset'],'Positive LMIA employer lists · Q3 2025 to Q2 2026')
    path='lmiatrail/places/trends/'
    method=('Compare the published quarterly totals. One positive Labour Market Impact Assessment (LMIA) can cover several positions. These counts cannot tell us how many people were hired.')
    proof=[(r['quarter'],f"{r['lmias']:,} positive assessments · {r['positions']:,} positions") for r in rows]
    add('peaks',path,'Two measures peak in different quarters',
        'Across four Canadian quarters from Q3 2025 to Q2 2026, positive LMIA counts peaked in Q3 2025. Approved positions peaked one quarter later.',
        method,'Which quarter had the most approved positions in the four employer lists ending in Q2 2026?',
        'Q4 2025',['Q3 2025','Q1 2026','Q2 2026'],proof)
    ratio=rows[1]['positions']/rows[1]['lmias']
    add('positions',path,'How many positions can one assessment cover?',
        f'Canada’s Q4 2025 employer list shows 47,487 approved positions and 12,230 positive labour assessments. That averages {ratio:.2f} positions per assessment.',
        method+' Divide positions by positive assessments and round to two decimals.',
        'About how many positions per positive LMIA did Canada’s Q4 2025 employer list report?',
        f'{ratio:.2f}',['1.00','1.88','8.30'],proof)
    return cards


if __name__ == "__main__":
    generate("lmia", "lmiatrail", "78f1f5925cb7c0224cef3c6f7dca6c02612ad18e",
             "web/data/index.json", "71aa772c80944891654b8fa47cebe1146b61df953a64445c27ee09fde12006f0", mine)
