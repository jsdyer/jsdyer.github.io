"""Reconcile the first, server-rendered evidence with the records used by the charts."""
from decimal import Decimal
from html import unescape
import json
from pathlib import Path
import re
import unittest
from urllib.parse import parse_qs, urlsplit
from xml.etree.ElementTree import fromstring


ROOT = Path(__file__).resolve().parents[1]
RECORDS = ROOT / 'v2' / 'assets' / 'records'


def template(slug):
    return (ROOT / 'templates' / f'v2-{slug}.html').read_text()


def money(cents):
    return ('$' + f'{Decimal(cents) / 100:,.2f}').removesuffix('.00')


class PreviewRecordEvidenceTests(unittest.TestCase):
    def test_grain_source_table_preserves_unrounded_kilotonne_inputs(self):
        page = template('grain')
        url = urlsplit(unescape(re.search(r'id="gr-link" href="([^"]+)"', page)[1]))
        self.assertEqual(url.fragment, 'province-ledger')
        query = parse_qs(url.query)
        province, selected = query['a'][0].split('/', 1)
        data = json.loads((RECORDS / 'grain.json').read_text())
        year = data['years'].index(query['year'][0])
        crop = data['crops'].index(query['crop'][0])
        expected = {}
        for station in data['stations']:
            values = station['years'][year] or []
            if station['province'] == province and crop in values[::2]:
                expected[station['name']] = dict(zip(values[::2], values[1::2]))[crop]
        table = fromstring(re.search(r'<tbody id="gr-rows">.*?</tbody>', page, re.S)[0])
        self.assertEqual(len(table), len(expected))
        displayed = {}
        for row in table:
            name, kt, tonnes = [cell.text for cell in row]
            kg = Decimal(kt.replace(',', '')) * 1_000_000
            self.assertEqual(kg, Decimal(tonnes.replace(',', '')) * 1000)
            displayed[name] = kg
        self.assertEqual(displayed, expected)
        share = 100 * expected[selected] / sum(expected.values())
        equation = re.search(r'<p id="gr-equation">(.*?)</p>', page)[1]
        self.assertIn(f'{share:.2f}%', equation)
        self.assertIn(f'across {len(expected)} shipping points', equation)

    def test_charity_evidence_uses_selected_donor_period_and_matched_total(self):
        page = template('gifts')
        data = json.loads(re.search(r'<script type="application/json" id="gf-data">(.*?)</script>', page)[1])
        donor = re.search(r'<select id="gf-donor"[^>]*>.*?<option value="([^"]+)"', page)[1]
        filing = data[donor]['periods'][0]
        _, _, amount, _ = filing['entries'][0]
        self.assertIn(f'Donor BN {donor} · Fiscal period ending {filing["day"]}', page)
        self.assertIn(f'{money(amount)} ÷ {money(filing["total"])} CAD', page)
        self.assertIn(f'id="gf-cra" href="{filing["csv"]}"', page)
        for donor in data.values():
            for period in donor['periods']:
                self.assertLessEqual(sum(row[2] for row in period['entries']), period['total'])
                self.assertTrue(period['csv'].startswith(period['source'] + '/resource/'))

    def test_wikimedia_source_rank_and_upper_bound_match_first_pin(self):
        page = template('wikipedia')
        week = json.loads((RECORDS / 'wikipedia.json').read_text())['windows'][0]
        date = week['dates'][week['pivot']]
        en = week['languages']['en']
        identifier, rank, upper = en['rows'][week['pivot']][0]
        self.assertIn(f'{date} UTC · en.wikipedia · {en["titles"][identifier]}', unescape(page))
        self.assertIn(f'Source rank #{rank} · Pageviews upper bound {upper:,}.', page)
        self.assertIn('/CA/all-access/' + date.replace('-', '/'), page)
        tool = urlsplit(unescape(re.search(r'id="wk-link" href="([^"]+)"', page)[1]))
        self.assertEqual(parse_qs(tool.query), dict(date=[date],view=['country'],language=['en'],q=[en['titles'][identifier]]))
