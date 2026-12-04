"""Compare selected NSERC files across fiscal years, including spelling changes."""
import json
from decimal import Decimal
from _bench_snapshot import generate
from _record_cards import collection


def mine(raw):
    rows = json.loads(raw)
    cards, add = collection("research-awards", "Dalhousie engineering grants", "NSERC",
        "https://open.canada.ca/data/en/dataset/c1b0f627-8c29-427c-ab73-33968ad9176e",
        "Nova Scotia · selected NSERC files · fiscal years 2021–2025")
    projects = [
        ("528099-2019", "jason-gu-marine-engineering", "Jason Gu", 788921, [300000]*4),
        ("RGPIN-2016-05681", "ezz-el-masry-analog-circuits", "Ezz El-Masry", 751583, [31000]*3),
        ("RGPIN-2020-03960", "michael-cada-photonics", "Michael Cada", 751572, [28000]*5),
        ("RGPIN-2018-05364", "zhizhang-chen-modelling", "Zhizhang Chen", 751574, [55000,110000]),
    ]
    findings = [
        ("Four fiscal years under one application", "Jason Gu’s marine engineering training file at Dalhousie shows four $300,000 payments from 2021 through 2024, totalling $1.2 million.",
         "How much appears across the four saved years of Jason Gu’s marine engineering file?", "$1.2 million", ["$300,000","$600,000","$900,000"]),
        ("A competition year can precede payment by years", "Ezz El-Masry’s analog circuits grant at Dalhousie lists a 2016 competition and $31,000 in each of fiscal 2021, 2022 and 2023.",
         "Which competition year appears on the 2023 payment for Ezz El-Masry’s analog circuits project?", "2016", ["2021","2022","2023"]),
        ("Five years at the same amount", "Michael Cada’s Dalhousie photonics project shows $28,000 in each of five fiscal years from 2021 through 2025, totalling $140,000.",
         "What was the annual amount on Michael Cada’s photonics file from 2021 through 2025?", "$28,000", ["$14,000","$31,000","$140,000"]),
        ("Two different payments on one file", "NSERC recorded $55,000 in 2021 and $110,000 in 2022 for Zhizhang Chen’s modelling project at Dalhousie. Both rows share the same application ID.",
         "How did the recorded amount on Zhizhang Chen’s modelling file change from 2021 to 2022?", "It doubled", ["It halved","It stayed the same","It tripled"]),
    ]
    for (file,slug,name,award,amounts), (title,fact,question,answer,other) in zip(projects,findings,strict=True):
        payments = sorted((r for r in rows if r[9]==file and r[10]=='NSERC' and r[3]=='Dalhousie University'),key=lambda r:r[2])
        assert [int(r[2]) for r in payments] == list(range(2021,2021+len(amounts)))
        assert [Decimal(r[7]) for r in payments] == amounts
        assert {r[8] for r in payments} == {file.split('-')[-1] if file.startswith('528') else file.split('-')[1]}
        add(slug, 'researchgrants/results/'+slug+'/', title, fact,
            f"Group {name}’s records by NSERC file {file}, even when the recipient name varies. Read each fiscal amount in Canadian dollars. These rows describe project funding. Personal pay and lifetime funding cannot be inferred.",
            question,answer,other,[(f"Fiscal {r[2]} · competition {r[8]}",f"${Decimal(r[7]):,.0f}") for r in payments])
        year = '2024' if award==788921 else '2022'
        next(e for e in cards[-1]['evidence'] if year in e['label'])['url'] = f'https://nserc-crsng.canada.ca/en/awards-database/{award}'
    return cards


if __name__ == "__main__":
    generate("research-awards", "researchgrants", "ca4bf3316774ec68a41daf39dbb1fe3f70a09199",
             "web/data/group-49.json", "244c4bb3497cf330c233b442d06024efcc54730c55134a346840de7a45325f7a", mine)
