"""Exercise public-data reconciliation without remote downloads or real personal details."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from public_imports import CHECKS
from import_checks import check_import


def edition(record):
    payload = json.dumps([record], ensure_ascii=False, sort_keys=True, separators=(',', ':'))
    return dict(records=[record], records_sha256=hashlib.sha256(payload.encode()).hexdigest(),
                captured_at='2026-01-15T00:00:00Z', checked_at='2026-02-01T10:00:00Z',
                changes=dict(initial=True, added=1, removed=0, changed=0,
                             examples=[dict(kind='added', after=deepcopy(record))]))


class PublicChecks(unittest.TestCase):
    def check(self, path, good, *bad):
        url = 'https://coolcode.ca/' + path
        slug = path.split('/')[0]
        label, validate = CHECKS[path]
        self.assertTrue(validate(good))
        self.assertEqual(check_import(slug, url, good), [])
        for i, sample in enumerate(bad):
            with self.subTest(path=path, change=i):
                self.assertEqual(check_import(slug, url, sample), ['Check ' + label])

    def test_access_workbooks_allow_missing_cells_and_unbalanced_source_totals(self):
        keys = ['received', 'previous', 'closed', 'carried', 'overdue', 'onTime']
        source = 'https://open.canada.ca/data/'
        ati = dict(source=source + '2023-24-ati-dataset.xlsx', rows=[['Office', 10, 0, 11, 3, 2, 9]])
        privacy = dict(source=source + 'privacy-dataset-2023-24-1.xlsx', rows=[['Office', 0, 0, 0, 0, 0, None]])

        def doc(a=ati, p=privacy):
            return dict(keys=keys, years={'2023-24': dict(ati=a, privacy=p)})

        self.check('atipmetrics/data.json', doc(), doc(privacy, ati),
                   doc(dict(ati, rows=ati['rows'] * 2)), doc(dict(ati, rows=[['Office', 10, 0, 11, 3, 4, 9]])),
                   doc(p=dict(privacy, rows=[['Office', 0, 0, 0, 0, 0, 1]])),
                   doc(dict(ati, source=source + '2024-25-ati-dataset.xlsx')),
                   dict(doc(), keys=keys[::-1]))

    def test_analytics_keep_first_month_gap_and_source_cell_positions(self):
        series = [dict(id=1, unit='seconds', label='Average Time Spent on Site',
                       raw=['', '0:02:19', '123.50'], values=[None, 139, 123.5]),
                  dict(id=2, unit='number', label='Visits', raw=['0', '1,003', '42'], values=[0, 1003, 42]),
                  dict(id=3, unit='percent', label='Share', raw=['2%', '—', '5%'], values=[2, None, 5])]
        doc = dict(months=['2024-01', '2024-02', '2024-03'], series=series)

        def change(i, **updates):
            rows = list(series)
            rows[i] = dict(rows[i], **updates)
            return dict(doc, series=rows)

        self.check('canadaanalytics/data/pulse.json', doc,
                   change(0, values=[139, 123.5, None]), change(0, raw=series[0]['raw'][1:]),
                   change(1, values=[False, 1003, 42]), change(2, unit='number'),
                   change(1, unit='mixed', values=[None, None, None]),
                   change(2, id=2), dict(doc, months=doc['months'][::-1]))

    def test_grant_counts_and_bulk_download_evidence(self):
        a = dict(id='east', filters=dict(owner_org='one'), records=2)
        b = dict(id='west', filters=dict(owner_org='two'), records=3)
        doc = dict(source_rows=5, method='datastore', collections=[a, b])
        bulk = dict(doc, method='official-csv', file=dict(size=5000, url='https://example.org/g.csv', hash='a' * 32))
        path = 'granttrail/data/manifest.json'
        self.check(path, doc, dict(doc, source_rows=6), dict(doc, collections=[a, dict(b, id=a['id'])]),
                   dict(doc, collections=[a, dict(b, records=True)], source_rows=3),
                   dict(doc, collections=[a, dict(b, records=0)], source_rows=2))
        self.check(path, bulk, dict(bulk, file=dict(bulk['file'], hash='a' * 31)), dict(doc, method='official-csv'))

    def test_hansard_offsets_are_zero_based_and_sittings_restart_each_session(self):
        first = ['2023-01-01', 44, 1, 1, 3, [[0, 2, 45], [1, 2, 45]]]
        second = ['2024-03-03', 44, 2, 1, 4, []]
        doc = dict(phrases=['housing', 'public housing'], rows=[first, second])
        self.check('hansardlines/data/history.json', doc,
                   dict(doc, rows=[first, [second[0], 44, 2, 2, 4, []]]),
                   dict(doc, rows=[second, first]),
                   *(dict(doc, rows=[first[:-1] + [hits], second])
                     for hits in ([[2, 1, 45]], [[0, 4, 45]], [[0, 2, 0]], [[0, 1, 45], [0, 1, 46]])))

    def test_committee_number_is_local_to_session_and_committee(self):
        a = dict(day='2026-01-06', code='FINA', session='45-1', number=1, topics=['Budget'])
        b = dict(a, day='2025-01-06', session='44-1')
        doc = dict(checked='2026-01-07', committees={'FINA': {'45-1': 'Finance', '44-1': 'Finance'}},
                   meetings=[a, b])
        self.check('committeereceipt/meetings.json', doc, dict(doc, meetings=[a, a, b]),
                   dict(doc, meetings=[a, dict(b, session='43-1')]), dict(doc, meetings=[a]),
                   dict(doc, checked='2026-01-05'))

    def test_receipt_anchors_and_document_page_must_refer_to_same_case(self):
        root = 'https://www.ourcommons.ca/'
        base = root + 'DocumentViewer/en/44-1/FINA/meeting-12/evidence#Int-'
        spoken = dict(id='one', meeting=12, hearing='2025-01-05', reviewed='2026-01-01',
                      transcript=base + '123', spoken=base + '127', document=None, page=None)
        reply = dict(spoken, id='two', transcript=base + '124', spoken=None, reply='2025-01-07', page=3,
                     document=root + 'content/Committee/441/FINA/WebDoc/file.pdf#page=3')

        def doc(**changes):
            return dict(cases=[spoken, dict(reply, **changes)])

        self.check('committeereceipt/receipts.json', doc(), doc(meeting=13), doc(page=4),
                   doc(reply='2025-01-04'), doc(document=reply['document'].replace('441', '451')),
                   dict(cases=[dict(spoken, spoken=spoken['spoken'].replace('FINA', 'OGGO'))]))

    def test_order_attachment_and_change_sample_cannot_switch_even_when_hash_matches(self):
        root = 'https://orders-in-council.canada.ca/'
        url = root + 'attachment.php?attach=5&pc-number=2026-0002'
        record = dict(id='2026-0002', order='2026-0002', date='2026-01-11', year='2026',
                      source_url=url, attachments=[url], title='Énergie')
        doc = edition(record)
        stale = deepcopy(doc)
        stale['changes']['examples'][0]['after']['title'] = 'Previous title'
        marked = deepcopy(doc)
        marked['changes']['examples'][0]['kind'] = 'removed'
        path = 'oicdiary/data/current.json'
        self.check(path, doc, stale, marked, edition(dict(record, order='2026-0003')),
                   edition(dict(record, attachments=[url, url.replace('0002', '0003')])),
                   dict(doc, records_sha256='f' * 64))
        no_attachment = edition(dict(record, source_url=root, attachments=[]))
        self.check(path, no_attachment, edition(dict(record, attachments=[])))

    def test_sanctions_key_binds_regime_schedule_and_item_not_name(self):
        record = dict(regime='Example', schedule='1', item='12', kind='entity', entity_or_ship='Sample',
                      name='Sample', listed_year='Not reported', id=hashlib.sha256(b'Example|1|12').hexdigest()[:24])
        self.check('sanctionsledger/data/current.json', edition(record),
                   *(edition(dict(record, **update)) for update in
                     [dict(schedule='2'), dict(item='21'), dict(regime='Other'), dict(imo='12345'),
                      dict(name='Other'), dict(listed_date='2021-09-01')]))

    def test_pair_indices_use_current_edition_and_cannot_exceed_category_counts(self):
        vector = [2, 1, 0, 0, 0]
        first = dict(exported='2026-01-04T00:00:00Z', checksum='1' * 40, rows=5, covered=5,
                     counts={'z': [1, 2, 0, 0, 0], 'b': vector}, shared=[[0, 1, 1, 0, 0, 0, 0]])

        def doc(**changes):
            return dict(categories=['People', 'Organizations', 'Vessels', 'Aircraft', 'Other'],
                        sources={'a': {}, 'b': {}, 'z': {}}, editions=[dict(first, **changes)])

        self.check('sanctionsledger/data/world.json', doc(), doc(shared=[]), doc(rows=6, covered=6),
                   doc(shared=first['shared'] * 2), doc(shared=[[0, 1, 2, 0, 0, 0, 0]]),
                   doc(shared=[[0, 2, 1, 0, 0, 0, 0]]), doc(counts={'b': vector, 'c': vector}),
                   doc(counts={'b': vector, 'z': [1, 2]}), doc(covered=6))

    def test_triple_membership_counts_three_pairs_but_only_two_extra_memberships(self):
        counts = {k: [1, 0, 0, 0, 0] for k in ('alpha', 'bravo', 'charlie')}
        pairs = [[a, b, 1, 0, 0, 0, 0] for a, b in ((0, 1), (0, 2), (1, 2))]
        entry = dict(exported='2025-12-25T01:00:00Z', rows=1, covered=1, counts=counts,
                     checksum='a' * 40, shared=pairs)
        doc = dict(categories=['People', 'Organizations', 'Vessels', 'Aircraft', 'Other'],
                   sources={k: {} for k in counts}, editions=[entry])
        self.check('sanctionsledger/data/world.json', doc, dict(doc, editions=[dict(entry, rows=2, covered=2)]))

    def test_gazette_proposal_must_stay_in_its_own_issue(self):
        base = 'https://gazette.gc.ca/rp-pr/p1/2025/2025-01-11/html/'
        item = dict(url=base + 'reg1-eng.html', kind='Proposed regulation', comment_deadline='2025-02-22')
        first = dict(part=1, date='2025-01-11', url=base + 'index-eng.html', contents=[item])
        extra = dict(part=2, date='2025-01-13', url=base.replace('p1', 'p2') + 'extra1-eng.html')
        doc = dict(issues=[extra, first])
        missing = dict(first)
        del missing['contents']
        self.check('oicdiary/data/gazette.json', doc, dict(issues=[first]), dict(issues=[extra, missing]),
                   dict(issues=[dict(extra, part=1), first]),
                   *(dict(issues=[extra, dict(first, contents=[dict(item, **change)])])
                     for change in [dict(kind='Published instrument'), dict(url=item['url'].replace('01-11', '01-18')),
                                    dict(comment_deadline='2025-02-30')]))

    def test_gazette_direct_extras_match_the_official_instruments(self):
        base = 'https://gazette.gc.ca/rp-pr/p2/2026/2026-12-07-x2/html/'
        a, b = [dict(url=base + f'sor-dors{n}-eng.html', kind='Extra edition') for n in (242, 243)]
        extra = dict(part=2, date='2026-12-07', extra=True, url=a['url'],
                     additional_urls=[b['url']], contents=[a, b])
        first = dict(part=1, date='2026-12-21', extra=True,
                     url='https://gazette.gc.ca/rp-pr/p1/2026/2026-12-21-x10/html/extra10-eng.html')
        first['contents'] = [dict(url=first['url'], kind='Extra edition')]
        other = b['url'].replace('12-07-x2', '12-08-x3')
        changes = [dict(contents=[]), dict(contents=[a]), dict(contents=[a, a]),
                   dict(contents=[a, dict(b, kind='Published instrument')]),
                   dict(contents=[a, dict(b, comment_deadline='2027-01-01')]),
                   dict(additional_urls=[other], contents=[a, dict(b, url=other)]),
                   dict(date='2026-12-08'), dict(extra=False), dict(extra='true')]
        self.check('oicdiary/data/gazette.json', dict(issues=[first, extra]),
                   *(dict(issues=[first, dict(extra, **change)]) for change in changes))

    def test_gazette_indexed_extra_does_not_displace_a_regular_issue(self):
        root = 'https://gazette.gc.ca/rp-pr/'
        extra = dict(part=1, date='2026-12-21', extra=True,
                     url=root + 'p1/2026/2026-12-21-x10/html/index-eng.html')
        second = dict(part=2, date='2026-12-07', extra=True,
                      url=root + 'p2/2026/2026-12-07-x2/html/index-eng.html')
        regular = []
        for day in ('2026-11-28', '2026-12-05', '2026-12-12', '2026-12-19'):
            base = root + f'p1/2026/{day}/html/'
            item = dict(url=base + 'reg1-eng.html', kind='Proposed regulation')
            regular.append(dict(part=1, date=day, url=base + 'index-eng.html', contents=[item]))
        doc = dict(issues=[extra, second, *regular])
        missing = deepcopy(doc)
        del missing['issues'][2]['contents']
        self.check('oicdiary/data/gazette.json', doc, missing)
