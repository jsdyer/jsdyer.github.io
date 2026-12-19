import io
import json
from datetime import datetime, timezone
from email.message import Message
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import source_editions as se

NOW = datetime(2026, 12, 19, tzinfo=timezone.utc)
PROBES = {p.id: p for p in se.PROBES}
INDEX = (
    f'<a href="{se.PDF}20261216_20261216_ogl_registry.pdf">Online gaming&nbsp;licenses</a>'
    f'<a href="{se.PDF}20261112_20261112_enforcement_register.pdf">Enforcement register</a>'
    '<a href="https://example.org/20261217_20261217_fake.pdf">Certificates</a></html>')
PROFILE = (
    '<p>Snapshot dated 2026-12-05</p><p>Register dated 2026-12-04</p>'
    f'<a href="{se.PDF}20261204_20261204_ogl_registry.pdf">Official register</a>'
    f'<a href="{se.PDF}20261204_20261204_ogl_registry.pdf#page=11">Source</a>'
    f'<a href="{se.PDF}20261112_20261112_enforcement_register.pdf">Official enforcement source</a></html>')


def compare(key, current, published):
    probe = PROBES[key]
    return se.compare(probe, {probe.official:current, probe.live:published}, NOW)


def table(pid, latest, frequency='Monthly'):
    return ('"Product Id",URL,"Archive Status",Frequency,"End Reference Period"\n'
            f'"{pid}","{se.table(pid)}","CURRENT - active","{frequency}","{latest}-01",\n')


def package(key, resources):
    return json.dumps(dict(success=True, result=dict(id=key, resources=resources)))


class SourceEditions(unittest.TestCase):
    @patch.object(se,'observe')
    def test_changed_source_links_and_failed_checks_are_rechecked(self,observe):
        from verification import compare_editions
        from datetime import timedelta
        data = {}
        for probe in se.PROBES:
            url = se.table(probe.id.removeprefix('statcan-')) if probe.frequency else probe.official
            data.setdefault(probe.tool,[]).append(dict(id=probe.id,url=url,checked_at=NOW.isoformat(),state='match'))
        previous = dict(editions=data)
        later = NOW + timedelta(hours=2)
        self.assertIs(compare_editions(previous,later),data)
        row = data['inflation-basket'][0]
        row['state'] = 'behind'
        self.assertIs(compare_editions(previous,later),observe.return_value)
        row.update(state='match',url=PROBES[row['id']].official)
        self.assertIs(compare_editions(previous,NOW),observe.return_value)

    def test_newer_roster_does_not_implicate_unchanged_enforcement_or_certificate_dates(self):
        roster = compare('cga-licences', INDEX, PROFILE)
        self.assertEqual((roster['state'], roster['current'], roster['published']),
                         ('behind', '2026-12-16', '2026-12-04'))
        self.assertEqual(compare('cga-enforcement', INDEX, PROFILE)['state'], 'match')
        fresh = PROFILE.replace('20261204', '20261216').replace('2026-12-04', '2026-12-16')
        self.assertEqual(compare('cga-licences', INDEX, fresh)['state'], 'match')

    def test_a_broken_or_ambiguous_link_never_matches(self):
        for source in [None, '<p>Log in</p></html>', INDEX.replace(se.PDF, 'https://example.org/'),
                       INDEX.replace('20261216_', '20261215_', 1),
                       INDEX.replace('20261216', '20260231'),
                       INDEX + INDEX.replace('20261216', '20261215')]:
            result = compare('cga-licences', source, PROFILE)
            self.assertEqual(result['state'], 'unknown')
            self.assertEqual(result['published'], '2026-12-04')
        self.assertIsNone(compare('cga-licences', INDEX, PROFILE.replace('2026-12-04', '2026-12-16'))['published'])

    def test_reference_period_and_product_overrule_release_and_download_dates(self):
        saved = '{"retrieved":"2026-12-18","end":"2026-10"}'
        key = 'statcan-18100004'
        for date, expected in [('2026-11','behind'), ('2026-10','match'), ('2026-09','review'),
                               ('2027-03','review'), ('2026-15','unknown')]:
            self.assertEqual(compare(key, table('18100004', date), saved)['state'], expected)
        self.assertEqual(compare(key, table('18100001','2026-10'), saved)['state'], 'unknown')
        self.assertEqual(compare(key, table('18100004','2026-10'), '{"end":"2026-09","end":"2026-10"}')['state'],
                         'unknown')

    def test_two_vacancy_frequencies_share_the_index_but_use_different_dates(self):
        saved = '{"groups":{"monthly":{"latest":"2026-09"},"quarterly":{"latest":"2026-07"}}}'
        self.assertEqual(compare('statcan-14100371', table('14100371','2026-09'), saved)['state'], 'match')
        for month, expected in [('2026-07', 'match'), ('2026-08','unknown'), ('2026-10','behind')]:
            got = compare('statcan-14100441', table('14100441',month,'Quarterly'), saved)
            self.assertEqual(got['state'], expected)
        self.assertEqual(compare('statcan-14100441', table('14100441','2026-07'), saved)['state'], 'unknown')

    def test_price_page_and_wage_vectors_are_separate(self):
        source = table('18100245','2026-10')
        page = (f'<a href="{se.table("18100245")}">Source</a>'
                '<p id="snapshot">Published month 2026-10 · Statistics Canada</p></html>')
        self.assertEqual(compare('statcan-18100245', source, page)['state'], 'match')
        self.assertEqual(compare('statcan-18100245', source, page.replace('18100245','18100001'))['state'], 'unknown')
        areas = {area: {stat: {'rates': {'2026-11': 9}} for stat in ('average','median')}
                 for area in 'CA NL PE NS NB QC ON MB SK AB BC'.split()}
        self.assertEqual(se.wages(json.dumps(dict(areas=areas))), '2026-11')
        areas['BC']['median']['rates'] = {'2026-10': 9}
        self.assertIsNone(se.parse(se.wages, json.dumps(dict(areas=areas))))

    def test_archive_uses_latest_quarter_and_ignores_pdf_and_reordered_metadata(self):
        def release(name, stamp):
            path = f'https://open.alberta.ca/dataset/{se.AB}/resource/1/download/child-care-open-data-{stamp}.csv'
            return dict(state='active', format='CSV', name='Child Care Information - '+name, url=path)
        rows = [release('September 2026','202609'), release('March 2025','202503'),
                dict(state='active',format='PDF',name='Usage considerations')]
        saved = '{"editions":[{"month":"2026-09"},{"month":"2025-06"}]}'
        self.assertEqual(compare('alberta-history', package(se.AB, rows), saved)['state'], 'match')
        rows.append(release('December 2026','202612'))
        self.assertEqual(compare('alberta-history', package(se.AB, rows), saved)['state'], 'behind')
        rows[-1]['name'] = 'Child Care Information - March 2026'
        self.assertEqual(compare('alberta-history', package(se.AB, rows), saved)['state'], 'unknown')

    def test_ssc_enforces_the_english_resource_id_and_both_public_files(self):
        url = (f'https://open.canada.ca/data/dataset/{se.SSC}/resource/{se.SSC_CSV}/download/'
               'critical-incident-report-en-october-2026.csv')
        raw = package(se.SSC,[dict(state='active',language=['en'],format='CSV',id=se.SSC_CSV,url=url)])
        page = ('<a href="../editions/ssc-2026-10.csv">CSV</a>'
                '<a href="../editions/ssc-2026-10.json">JSON</a></html>')
        self.assertEqual(compare('ssc-incidents', raw, page)['state'], 'match')
        self.assertEqual(compare('ssc-incidents', raw.replace(se.SSC_CSV, 'other'), page)['state'], 'unknown')
        self.assertEqual(compare('ssc-incidents', raw, page.replace('10.csv','09.csv'))['state'], 'unknown')

    def test_one_get_per_fixed_url_even_when_everything_is_unavailable(self):
        with patch.object(se, 'fetch', return_value=None) as mocked:
            result = se.observe(NOW)
            self.assertCountEqual([c.args[0] for c in mocked.call_args_list], se.URLS)
        ids = set()
        for slug, rows in result.items():
            for item in rows:
                self.assertNotIn(item['id'], ids)
                ids.add(item['id'])
                self.assertEqual(item['state'], 'unknown')
                self.assertEqual(item['checked_at'], NOW.isoformat())
                self.assertTrue(PROBES[item['id']].live.startswith(se.SITE + slug + '/'))
        self.assertEqual(len(ids), len(se.PROBES))
        tools = json.loads((Path(__file__).resolve().parents[1]/'data/tools.json').read_text())
        self.assertTrue(set(result) <= {t['id'] for t in tools})

    def test_network_boundary_rejects_redirects_partial_bodies_and_overruns(self):
        self.assertIsNone(se.DirectOnly().redirect_request(None, None, 302, '', {}, 'https://example.com'))
        with patch.object(se,'build_opener') as opener:
            with self.assertRaises(ValueError):
                se.fetch('https://example.org/', 100)
            self.assertIsNone(se.fetch(se.CGA, 0))
            opener.assert_not_called()
            for body, status, sizes, okay in [(b'ok',200,['2'],True), (b'ok',206,[],False),
                                              (b'ok',200,['2','2'],False), (b'ok',200,['4'],False),
                                              (b'a' * (se.LIMIT+1),200,[],False)]:
                response = io.BytesIO(body)
                response.status = status
                response.headers = Message()
                for size in sizes:
                    response.headers['Content-Length'] = size
                opener.return_value.open.return_value = response
                out = se.fetch(se.CGA, se.monotonic()+5)
                self.assertEqual(out, 'ok' if okay else None)
                request = opener.return_value.open.call_args.args[0]
                self.assertEqual(request.get_method(), 'GET')
                self.assertEqual(set(request.headers), {'User-agent'})

    def test_retry_is_bounded_and_never_retries_a_refusal_or_rate_limit(self):
        with patch.object(se, 'build_opener') as opener:
            read = opener.return_value.open
            for status, attempts in ((403,1),(429,1),(302,1),(503,2)):
                read.reset_mock()
                read.side_effect = [se.HTTPError(se.CGA,status,'test',{},io.BytesIO(b'')) for _ in range(2)]
                self.assertIsNone(se.fetch(se.CGA,se.monotonic()+5))
                self.assertEqual(read.call_count,attempts)
            page=io.BytesIO(b'ok')
            page.status=200
            page.headers=Message()
            read.side_effect=[TimeoutError(),page]
            self.assertEqual(se.fetch(se.CGA,se.monotonic()+5),'ok')

    def test_one_inventory_read_replaces_per_cube_requests(self):
        rows = [dict(productId=int(p.id[8:]), archived='2',
                     frequencyCode=9 if p.frequency == 'Quarterly' else 6,
                     cubeEndDate='2026-07-01T04:00:00Z' if p.frequency == 'Quarterly' else '2026-11-01T04:00:00Z',
                     releaseTime='2026-12-14T13:30:00Z') for p in se.PROBES if p.frequency]
        responses = {se.WDS:json.dumps(rows), PROBES['statcan-18100004'].live:'{"end":"2026-10"}'}
        with patch.object(se, 'fetch', side_effect=lambda url, deadline: responses.get(url)) as mocked:
            result = se.observe(NOW)
        self.assertCountEqual([c.args[0] for c in mocked.call_args_list], set(se.URLS) - se.CSV_URLS)
        row, = result['inflation-basket']
        self.assertEqual((row['state'], row['current'], row['metadata_url'], row['url']),
                         ('behind', '2026-11', se.WDS, se.table('18100004')))
        self.assertEqual(result['vacancywindow'][1]['current'], '2026-07')

    def test_ambiguous_or_changed_table_cannot_turn_green(self):
        probe = PROBES['statcan-18100004']
        row = dict(productId=18100004, archived='2', frequencyCode=6,
                   cubeEndDate='2026-11-01T04:00:00Z', releaseTime='2026-12-14T13:30:00Z')
        responses = {probe.official:table('18100004','2026-11'), probe.live:'{"end":"2026-11"}'}
        for rows in [[row, row], [dict(row, archived='1')], [dict(row, frequencyCode=9)],
                     [dict(row, productId=18100001)], [dict(row, cubeEndDate='2026-11-02')],
                     [dict(row, releaseTime='2027-01-14T13:00:00Z')]]:
            result = se.compare(probe, responses, NOW, {probe.id:rows})
            self.assertEqual(result['state'], 'unknown')
        quarter = PROBES['statcan-14100441']
        with self.assertRaises(ValueError):
            se.wds_period([dict(row, productId=14100441, frequencyCode=9)], probe=quarter, now=NOW)

    def test_missing_wds_inventory_uses_table_metadata_or_reports_unknown(self):
        probe = PROBES['statcan-18100004']
        responses = {probe.official:table('18100004','2026-11'), probe.live:'{"end":"2026-11"}'}
        with patch.object(se, 'fetch', side_effect=lambda url, deadline: responses.get(url)):
            row, = se.observe(NOW)['inflation-basket']
            self.assertEqual((row['state'], row['metadata_url']), ('match', probe.official))
            del responses[probe.official]
            self.assertEqual(se.observe(NOW)['inflation-basket'][0]['state'], 'unknown')
