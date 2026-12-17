"""A successful download alone does not prove these six editions agree."""
import hashlib
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import edition_imports as e
from import_checks import check_import, import_rule
import index_checks


class EditionChecks(unittest.TestCase):
    def test_rules_are_reachable_only_under_the_right_id(self):
        for path in e.CHECKS:
            slug = path.split('/')[0]
            url = 'https://coolcode.ca/' + path
            self.assertTrue(import_rule(slug, url))
            self.assertFalse(import_rule('another', url))
            self.assertTrue(check_import(slug, url, {}))
        for path in e.COMPANIONS:
            slug = path.split('/')[0]
            url = 'https://coolcode.ca/' + path
            self.assertEqual(index_checks.rule(slug, url)[0], 'https://coolcode.ca/' + e.COMPANIONS[path][0])
            self.assertFalse(index_checks.rule('another', url))

    def test_signed_adjustment_and_undated_commitment(self):
        projects = [dict(id='A', areas=[['EG',10000]], sectors=[['100',10000]], partner=None,
                         tx=[['1900-01-01',2,100],['2024-10-15',3,-5]])]
        names = ['gac-amc-4a', 'gac-amc-4b', 'gac-amc-act_2', 'gac-amc-act_3', 'gac-amc-act_4', 'gac-amc-act_4c']
        report = dict(sources=[dict(name=k,count=int(i==0),transactions=2*int(i==0)) for i,k in enumerate(names)],
                      sha256=e.checksum(projects), project_count=1, transaction_count=2,
                      commitments=dict(count=1,cents=100,negative=0), disbursements=dict(count=1,cents=-5,negative=1),
                      missing_partner=1, undated=1)
        self.assertTrue(e.aid(report, projects))
        projects[0]['tx'][1][-1] = 5
        report.update(sha256=e.checksum(projects))
        self.assertFalse(e.aid(report, projects))

    def test_assessment_can_have_two_notices_and_inventory_can_lag(self):
        projects = [dict(id=str(i), status=s, start='2020-01-01', updated='2025-01-01', place='City')
                    for i,s in enumerate(['In progress','Terminated','Completed'])]
        report = dict(count=3, notice_count=2, sha256=e.checksum(projects, True), missing_place=0,
                      counts={p['status']:1 for p in projects}, latest_update='2025-01-01',
                      notices=[dict(document=x,id='99',end='2026-01-01') for x in ['15','17']])
        self.assertTrue(e.assessments(report, projects))
        report['notices'][0]['document']='17'
        with self.assertRaises(ValueError):
            e.assessments(report, projects)

    def test_disaster_dates_and_workbook_continuation(self):
        events = [dict(id=i, provinces=['NS'], start='1900-09-11', end='1900-09-12') for i in range(400,1448)]
        events[0].update(start='2022-12-22',end='2022-12-22')
        events[984]['end']=None
        report = dict(firstStart='1900-09-11',lastStart='2022-12-22',withheldEnds=[1384],count=1048,
                      outputHash=e.checksum(events,True),excluded=dict(other=441),sourceRows=1490,continuations=[1038])
        self.assertTrue(e.disasters(report, events))
        events[1]['end']='1900-09-10'
        report['outputHash']=e.checksum(events,True)
        self.assertFalse(e.disasters(report, events))

    def test_food_reordered_dictionary_is_not_equivalent(self):
        sources = []
        for i,name in enumerate(['dairy','eggs','seafood','meat','processed','fresh']):
            n = 20481 if i==0 else 1
            digest = hashlib.sha256(e.compact([['one'] * 19]*n).encode()).hexdigest()
            sources.append(dict(id=name,rowCount=n,distinctRows=1,contentSha256=digest))
        report = dict(fields=list(range(19)),sources=sources,rowCount=20486)
        ledger = dict(report, values=[['one','two'] for i in range(19)],rows=[[0]*19]*20486)
        self.assertTrue(e.laboratory(report, ledger))
        ledger['values'][3].reverse()
        self.assertFalse(e.laboratory(report, ledger))

    def test_survey_suppressed_cells_cannot_turn_into_zeros(self):
        keys = ['%02d-0'%i for i in range(94)]
        questions = ['Q%02d'%i for i in range(112)]
        groups = {k:{q:[None]*4 for q in questions} for k in keys}
        d = dict(years=['2019','2020','2022','2024'],questions=dict.fromkeys(questions),
                 departments=dict.fromkeys(keys,'Group'),series=groups)
        d['departments']['00-0']='Public Service'
        for index,series in enumerate(cell for group in groups.values() for cell in group.values()):
            for year,n in enumerate((5100,6016,7132,10383)):
                series[year]=[69,100] if index<n else 'X'
        groups['01-0']['Q07'][3]=[70,100]
        self.assertTrue(e.survey(d))
        groups[keys[-1]]['Q07'][0]=[0,100]
        self.assertFalse(e.survey(d))

    def test_hourly_and_monthly_counts_must_match_each_year(self):
        years = []
        for i,n in enumerate(e.TICKETS):
            missing=27631 if i==0 else 0
            g = dict(code='1',label='Meter',hours=[n-missing]+[0]*23+[missing],months=[{'30':n}]+[{}]*11)
            years.append(dict(year=2008+i,sha256=str(i),groups=[g],files={'a.csv':n},rows=n,
                              unknownHour=missing,addressQuotes=6 if i==0 else 0))
        d = dict(years=years,count=sum(e.TICKETS))
        self.assertTrue(e.parking(d))
        years[0]['groups'][0]['months'][0]['30']-=1
        years[1]['groups'][0]['months'][0]['30']+=1
        self.assertFalse(e.parking(d))
