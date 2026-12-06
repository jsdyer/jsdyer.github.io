"""Reproduce the federal access request quiz from a reviewed bilingual extract.

Run with --check to verify the saved output. With --csv PATH also re-extract
the selected rows from the exact Treasury Board ati-all.csv edition. The CSV
changes in place. The checked-in extract is sufficient to reproduce the quiz.
"""
import argparse
import csv
from hashlib import sha256
import json
from pathlib import Path
import random
from urllib.parse import urlencode

ROOT = Path(__file__).resolve().parents[1]
INPUT = ROOT / 'inputs/atip-requests-2026-12-06.json'
OUTPUT = ROOT / 'data/atip-requests.json'
DATASET = 'https://open.canada.ca/data/en/dataset/0797e893-751e-4695-8229-a5066e4fe43c/resource/19383ca2-b01a-487d-88f7-e1ffbc7d39c2'
CSV_SHA = '8818d636a059d7dbe51164345ab8f7225823a8ed76e9467a93d4e95144a16838'
INPUT_SHA = 'f0b35285d1fa613ad7f138e6310517ad9529cb6b42540646942998a328f13bea'
OUTCOME = {'DA': 'Full disclosure', 'DP': 'Partial disclosure', 'EX': 'All exempted', 'NE': 'No records'}
# Some official record URLs return HTTP 200 with an empty result. Only use
# individual pages where the portal returned the matching summary on review.
PORTAL = {'stamps', 'oak-tv', 'oak', 'payphones', 'contact', 'zombie', 'gifts', 'pipes', 'toonie'}
QUESTIONS = [
  {
    "records": [
      "emoji"
    ],
    "title": "An emoji with a paper trail",
    "fact": "Canadian Heritage listed 180 pages for a 2017 request about the Canada 150 Twitter emoji.",
    "question": "What tiny piece of Canada 150 artwork prompted a request about its development and rollout?",
    "answer": "A Twitter emoji",
    "alternatives": [
      "A postage stamp",
      "A coin inscription",
      "A passport watermark"
    ],
    "method": "The count applies to the request about making and launching the emoji. It tells us nothing about the cost of the design."
  },
  {
    "records": [
      "contact"
    ],
    "title": "Who answers if someone calls Earth?",
    "fact": "In 2025 the Canadian Space Agency reported no records for a request about a policy for contacting intelligent extraterrestrial life.",
    "question": "What did the Canadian Space Agency report when asked in 2025 for a document setting out how to contact intelligent extraterrestrial life?",
    "answer": "No records existed for the request",
    "alternatives": [
      "It disclosed four pages in full",
      "It disclosed part of a 90-page file",
      "It withheld all responsive records under exemptions"
    ],
    "method": "The agency recorded NE and zero pages. That answer applies to this search. It cannot establish what every department or country has on file."
  },
  {
    "records": [
      "stamps"
    ],
    "title": "Star Trek goes through the mail",
    "fact": "Canada Post listed 131 pages in August 2023 for a request about its Star Trek anniversary stamps. The requester wanted mockups, invoices and correspondence among other records.",
    "question": "Which anniversary prompted a request for Canada Post stamp mockups and invoices?",
    "answer": "Star Trek’s 50th",
    "alternatives": [
      "The moon landing’s 50th",
      "The NHL’s 100th",
      "Confederation’s 150th"
    ],
    "method": "The request covered January 2014 through December 2017. Canada Post recorded partial disclosure, so the summary alone cannot establish which mockups were released."
  },
  {
    "records": [
      "geese"
    ],
    "title": "The geese at a federal farm",
    "fact": "A request about Canada geese at Ottawa’s Central Experimental Farm has 354 pages in the July 2013 access summaries.",
    "question": "Where were the Canada geese in a 354-page Agriculture and Agri-Food Canada request?",
    "answer": "Central Experimental Farm",
    "alternatives": [
      "Parliament Hill",
      "Rideau Hall",
      "Gatineau Park"
    ],
    "method": "The requester sought documents including emails from February 2012 to May 2013. The department recorded partial disclosure."
  },
  {
    "records": [
      "tweet"
    ],
    "title": "May the Fourth at Justice Canada",
    "fact": "Justice Canada listed 40 pages for a request about its Star Wars tweet on May 4, 2017. The request included emails about the post.",
    "question": "What was the subject of the Justice Canada social media post behind a June 2017 request summary?",
    "answer": "Star Wars",
    "alternatives": [
      "Star Trek",
      "Doctor Who",
      "The X-Files"
    ],
    "method": "The post went out on May 4. The requested records span March 1 to May 15. The 40 pages refer to the response."
  },
  {
    "records": [
      "pokemon"
    ],
    "title": "A mobile game in briefing notes",
    "fact": "The Communications Security Establishment listed two pages for a 2016 request seeking memos, reports or briefing notes mentioning Pokémon Go.",
    "question": "Which mobile game did a 2016 requester ask the Communications Security Establishment to look up?",
    "answer": "Pokémon Go",
    "alternatives": [
      "Angry Birds",
      "Candy Crush Saga",
      "Clash of Clans"
    ],
    "method": "The request covered June 15 to August 31, 2016. The summary gives the topic and partial disclosure outcome without describing the contents."
  },
  {
    "records": [
      "payphones"
    ],
    "title": "A national payphone request lists one page",
    "fact": "In April 2026 the CRTC listed one page and full disclosure for a request seeking the addresses and phone numbers of public payphones across Canada.",
    "question": "How many pages did the CRTC list for the national payphone request it completed in April 2026?",
    "answer": "1",
    "alternatives": [
      "13",
      "131",
      "1,301"
    ],
    "method": "The request refers to the annual telecommunications survey. A page count cannot tell us how many payphones or electronic attachments the response covered."
  },
  {
    "records": [
      "toonie"
    ],
    "title": "A two-dollar coin in 85 pages",
    "fact": "The Royal Canadian Mint listed 85 pages for a June 2022 request for briefing notes on counterfeit toonies.",
    "question": "Which counterfeit coin was the subject of an 85-page Royal Canadian Mint entry?",
    "answer": "The toonie",
    "alternatives": [
      "The loonie",
      "The quarter",
      "The dime"
    ],
    "method": "The summary names the coin and records partial disclosure. It gives no count of counterfeit coins."
  },
  {
    "records": [
      "pipes"
    ],
    "title": "Bagpipes and haircuts in one request",
    "fact": "One September 2026 Library and Archives Canada summary pairs a 1942 file on bagpipes for Canadian prisoners of war with a 1944 file on prisoners’ haircuts.",
    "question": "What instrument appears alongside a file on prisoners’ haircuts in one wartime records request?",
    "answer": "Bagpipes",
    "alternatives": [
      "A bugle",
      "A violin",
      "An accordion"
    ],
    "method": "The summary gives two archival item numbers, 1852919 and 1852933. Its 14 pages apply to the combined request. The archive also supplies a separate package link in its comment."
  },
  {
    "records": [
      "oak",
      "oak-tv"
    ],
    "title": "Two Oak Island requests, two different answers",
    "fact": "In September 2021 Canadian Heritage listed 16 pages for an Oak Island artefacts request. It marked a separate request about documentary funding as entirely exempt.",
    "question": "Which Oak Island request received partial disclosure from Canadian Heritage in September 2021?",
    "answer": "Records about artefacts",
    "alternatives": [
      "Funding or tax credits for the documentary series",
      "A list of filming permits",
      "An inventory of nearby lighthouses"
    ],
    "method": "Compare consecutive request numbers. DP means partial disclosure. EX means all exempted. The funding response therefore cannot tell us whether anyone received funding."
  },
  {
    "records": [
      "pandas",
      "panda-role"
    ],
    "title": "Two ways to ask about a panda loan",
    "fact": "In 2013 a request about two giant pandas on loan from China listed 262 pages. A separate request for one Environment Canada docket about the loan listed two.",
    "question": "How many more pages did the broader panda loan request list than the request for one Environment Canada docket?",
    "answer": "260",
    "alternatives": [
      "264",
      "131",
      "2"
    ],
    "method": "Subtract the two pages for docket 154377 from the 262 listed for the broader request. The requests went to different institutions and had different scopes. Their contents could overlap."
  },
  {
    "records": [
      "shag",
      "shag-dnd"
    ],
    "title": "Two searches for the same Nova Scotia incident",
    "fact": "Library and Archives Canada listed 959 pages for a Shag Harbour request in 2017. National Defence listed 95 for a separate request in 2026 about the same October 1967 incident.",
    "question": "Which Nova Scotia incident appears in both a 959-page archive entry and a 95-page National Defence entry?",
    "answer": "Shag Harbour",
    "alternatives": [
      "The Halifax Explosion",
      "The Springhill mine disaster",
      "The Atlantic shipwreck"
    ],
    "method": "The archive reported partial disclosure. National Defence reported full disclosure on its own request. The summaries do not establish what happened or whether the releases overlap."
  },
  {
    "records": [
      "ketchup"
    ],
    "title": "What goes into ketchup?",
    "fact": "A Canadian Food Inspection Agency request about compliance of ketchup ingredients listed 47 pages in April 2016.",
    "question": "Which condiment was the subject of a 47-page ingredient compliance entry in April 2016?",
    "answer": "Ketchup",
    "alternatives": [
      "Mustard",
      "Relish",
      "Mayonnaise"
    ],
    "method": "The request covered August 2014 through March 2016. The response was partial. The topic alone says nothing about whether an ingredient complied."
  },
  {
    "records": [
      "ice-cream"
    ],
    "title": "The claim on the ice cream",
    "fact": "In June 2014 the Canadian Food Inspection Agency listed seven pages for a request about a complaint over a non-fat claim on ice cream.",
    "question": "What claim prompted the ice cream complaint in Canadian Food Inspection Agency report 60023?",
    "answer": "Non-fat",
    "alternatives": [
      "Sugar-free",
      "Lactose-free",
      "Made in Canada"
    ],
    "method": "The requester asked for a copy of the complaint report. Full disclosure describes the response. The summary does not say whether the complaint was upheld."
  },
  {
    "records": [
      "wine"
    ],
    "title": "Who runs the wine cellar?",
    "fact": "A September 2013 foreign affairs request asked about staffing, operations and costs for a wine cellar. The summary lists 108 pages.",
    "question": "What facility was the subject of a 2013 foreign affairs request about staffing and several years of costs?",
    "answer": "A wine cellar",
    "alternatives": [
      "A diplomatic skating rink",
      "An embassy cinema",
      "A rooftop greenhouse"
    ],
    "method": "The request included projected costs for 2013–14. The entry records partial disclosure but gives no spending figure."
  },
  {
    "records": [
      "gifts"
    ],
    "title": "Chocolates, cards and one more gift",
    "fact": "A request about Canadian gifts to the UN Security Council named greeting cards, chocolates and Canada-branded face masks. The January 2025 entry lists four pages.",
    "question": "Alongside cards and chocolates, which Canadian gift did the request about the UN Security Council name?",
    "answer": "Branded face masks",
    "alternatives": [
      "Maple syrup tins",
      "Wool mittens",
      "Commemorative coins"
    ],
    "method": "The requester wanted a cost breakdown. The department reported full disclosure. The summary does not give the amounts."
  },
  {
    "records": [
      "clock"
    ],
    "title": "Keeping the Parliament Hill rink open",
    "fact": "Canadian Heritage listed 12 pages for a request about keeping the Canada 150 rink on Parliament Hill open through February 2018. The requester wanted just three days of communications.",
    "question": "Which Parliament Hill attraction was the subject of a request covering November 21 through 23, 2017?",
    "answer": "The skating rink",
    "alternatives": [
      "The carillon",
      "The Centennial Flame",
      "The summer sound and light show"
    ],
    "method": "Count November 21, 22 and 23 inclusively. The December completion date and the proposed end of skating in February are separate dates."
  },
  {
    "records": [
      "lights"
    ],
    "title": "A bill for the Christmas lights?",
    "fact": "A Canadian Heritage request sought planned costs for the 33rd Christmas Lights Across Canada. The January 2018 entry lists nine pages and full disclosure.",
    "question": "What kind of cost information did the request about the 33rd Christmas Lights Across Canada seek?",
    "answer": "Planned costs",
    "alternatives": [
      "Final electricity charges only",
      "Volunteer travel expenses only",
      "A single replacement bulb price"
    ],
    "method": "The event ran from December 7, 2017 through January 7, 2018 according to the request. The summary gives no amount actually spent."
  },
  {
    "records": [
      "coffee"
    ],
    "title": "The tax agency’s coffee purchases",
    "fact": "The Canada Revenue Agency listed 11 pages for a request about purchases of coffee and coffee machines over four fiscal years.",
    "question": "Which two purchases did a July 2012 Canada Revenue Agency entry group together?",
    "answer": "Coffee and coffee machines",
    "alternatives": [
      "Tea and kettles",
      "Paper and shredders",
      "Stamps and envelopes"
    ],
    "method": "The requester used November 12, 2010 as the reference date for the four preceding fiscal years. July 2012 is when the agency completed the request."
  },
  {
    "records": [
      "catalogue"
    ],
    "title": "A souvenir catalogue for an Arctic expedition",
    "fact": "A 2017 Parks Canada request sought a briefing note about a Franklin Expedition souvenir catalogue. The summary lists four pages and full disclosure.",
    "question": "Which expedition appeared in the souvenir catalogue named in a Parks Canada briefing note request?",
    "answer": "The Franklin Expedition",
    "alternatives": [
      "The British Arctic Expedition",
      "The Canadian Arctic Expedition",
      "The Discovery Expedition"
    ],
    "method": "The request identifies briefing note PK2017-00877. The four pages relate to the request for that note, so they tell us nothing about the length of the catalogue."
  },
  {
    "records": [
      "zombie"
    ],
    "title": "Zombies in the law books",
    "fact": "Justice Canada listed 83 pages in October 2025 for a request about bills to repeal what the requester called “zombie laws.”",
    "question": "Which federal department handled an 83-page request about repealing “zombie laws”?",
    "answer": "Justice Canada",
    "alternatives": [
      "Canadian Heritage",
      "Health Canada",
      "Public Safety Canada"
    ],
    "method": "The request names bills C-39, C-51 and C-75. The phrase comes from the request summary. The department reported partial disclosure."
  },
  {
    "records": [
      "santa"
    ],
    "title": "Santa gets a briefing note",
    "fact": "Transport Canada’s May 2012 entry for a humorous briefing note about Santa Claus lists four pages and full disclosure.",
    "question": "Which department listed a humorous briefing note about Santa Claus in May 2012?",
    "answer": "Transport Canada",
    "alternatives": [
      "Canada Post",
      "Canadian Heritage",
      "National Defence"
    ],
    "method": "The summary describes the tone of the note. To read the joke itself, request the released package using the reference number."
  },
  {
    "records": [
      "sasquatch"
    ],
    "title": "Someone asked the Mounties about Bigfoot",
    "fact": "In December 2016 the RCMP listed 30 pages for a request about Bigfoot in British Columbia. The entry records partial disclosure.",
    "question": "Which province did the RCMP request about Sasquatch specify?",
    "answer": "British Columbia",
    "alternatives": [
      "Alberta",
      "Manitoba",
      "Ontario"
    ],
    "method": "The summary uses both Bigfoot and Sasquatch. The page count describes the response and provides no evidence about the creature."
  },
  {
    "records": [
      "dam"
    ],
    "title": "One dam, hundreds of pages",
    "fact": "Parks Canada listed 583 pages for a request about changes to a beaver dam in Cave and Basin Marsh in May 2022.",
    "question": "What structure in Cave and Basin Marsh prompted a request with 583 listed pages?",
    "answer": "A beaver dam",
    "alternatives": [
      "A footbridge",
      "A bird blind",
      "A boardwalk"
    ],
    "method": "The requester sought documents about alteration or removal. The entry dates completion to December 2022 and records partial disclosure."
  },
  {
    "records": [
      "snow"
    ],
    "title": "Who clears the community mailboxes?",
    "fact": "Canada Post listed three pages in April 2018 for a request about snow removal and ice control at community mailboxes.",
    "question": "Where did a Canada Post request ask about snow removal and ice control procedures?",
    "answer": "Community mailboxes",
    "alternatives": [
      "Airport sorting depots",
      "Post office roofs",
      "Rural delivery vans"
    ],
    "method": "The summary concerns procedures, guidance and maintenance. Read the released material to learn what the procedures required."
  },
  {
    "records": [
      "wiki"
    ],
    "title": "Wikipedia edits and government IP addresses",
    "fact": "National Defence listed 27 pages in March 2015 for a request about online comments and Wikipedia edits from IP addresses registered to the department.",
    "question": "Which online reference site was named in a 2015 request about National Defence IP addresses?",
    "answer": "Wikipedia",
    "alternatives": [
      "The Canadian Encyclopedia",
      "Britannica",
      "Wiktionary"
    ],
    "method": "The request also sought correspondence about an investigation. An IP address registration alone cannot identify an editor."
  },
  {
    "records": [
      "wild-pigs"
    ],
    "title": "A four-digit page count for wild pigs",
    "fact": "Parks Canada listed 1,136 pages and partial disclosure in March 2022 for a request about wild pigs.",
    "question": "Which animal was the subject of a Parks Canada request with 1,136 listed pages in March 2022?",
    "answer": "Wild pigs",
    "alternatives": [
      "Canada geese",
      "Giant pandas",
      "Beavers"
    ],
    "method": "The English summary uses boars, hogs and pigs. The page count applies to the response and cannot tell us how many animals were involved."
  }
]


def identity(row):
    return ','.join(row[k] for k in ('owner_org', 'year', 'month', 'request_number'))


def extract(path, rows):
    if sha256(path.read_bytes()).hexdigest() != CSV_SHA:
        raise ValueError('The supplied CSV is a different edition')
    wanted = {identity(row): key for key, row in rows.items()}
    recovered = {}
    with path.open(encoding='utf-8-sig', newline='') as stream:
        for row in csv.DictReader(stream):
            key = wanted.get(identity(row))
            if key is not None:
                if key in recovered:
                    raise ValueError('Duplicate source row for ' + key)
                recovered[key] = row
    if recovered != rows:
        raise ValueError('Extract differs from the original bilingual records')


def explorer(row):
    return 'https://coolcode.ca/atip/#' + urlencode(dict(
        q=row['request_number'], institution=row['owner_org'], year=row['year'], record=identity(row)))


def generate(rows):
    if {key for item in QUESTIONS for key in item['records']} != set(rows):
        raise ValueError('The reviewed questions and extract cover different records')
    for item in QUESTIONS:
        first = item['records'][0]
        key = 'atip-requests-' + first
        options = [item['answer'], *item['alternatives']]
        random.Random(key).shuffle(options)
        evidence = []
        for name in item['records']:
            row = rows[name]
            month = f"{row['year']}-{int(row['month']):02d}"
            org = row['owner_org_title'].partition('|')[0].strip()
            pages = int(row['pages'])
            outcome = OUTCOME[row['disposition']]
            evidence.extend([
                dict(label=org, value=row['request_number'], url=explorer(row)),
                dict(label=f'Completed {month}', value=f'{outcome} · {pages:,} page' + ('s' if pages != 1 else '')),
            ])
        source = ('https://search.open.canada.ca/ati/record/' + identity(rows[first])
                  if first in PORTAL else DATASET)
        yield dict(id=key, topic='Federal access requests', title=item['title'], fact=item['fact'],
                   method=item['method'], question=item['question'], answer=item['answer'],
                   options=options, evidence=evidence, record=explorer(rows[first]), source=source,
                   publisher='Federal request summary' if first in PORTAL else 'Federal summaries dataset',
                   snapshot='Treasury Board of Canada Secretariat · December 6, 2026 CSV · Request summaries and reported outcomes only',
                   input='https://coolcode.ca/facts/inputs/' + INPUT.name)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    parser.add_argument('--csv', type=Path)
    args = parser.parse_args()
    if sha256(INPUT.read_bytes()).hexdigest() != INPUT_SHA:
        raise ValueError('The reviewed extract changed')
    rows = json.loads(INPUT.read_text(encoding='utf-8'))
    if args.csv:
        extract(args.csv, rows)
    cards = list(generate(rows))
    result = json.dumps(cards, ensure_ascii=False, indent=2) + '\n'
    if args.check:
        if OUTPUT.read_text(encoding='utf-8') != result:
            raise ValueError('Regenerated facts differ')
    else:
        OUTPUT.write_text(result, encoding='utf-8')
    print(f'{len(cards)} questions from {len(rows)} completed federal requests')


if __name__ == '__main__':
    main()
