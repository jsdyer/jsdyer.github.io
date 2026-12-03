import copy
import unittest

from lobby_receipt import ARCHIVE, MANIFEST, REPO, SITE, verify_lobby_receipt
from report_outcomes import observe, PublicDocuments
from test_outcomes import NOW, StepEvidence, TARGET
import watchdog as wd

COMMIT = 'b' * 40
CHECKED = '2026-11-24T11:42:00Z'
FAILED_AT = '2026-11-24T11:35:00Z'


class ReceiptHTTP(StepEvidence):
    def __init__(self):
        super().__init__()
        receipt = {'schema':1, 'method':'independent-https', 'checkedAt':CHECKED, 'sourceUrl':ARCHIVE,
                   'sourceDate':'2026-11-23', 'sourceSha256':'2'*64, 'seedSha256':'a'*64, 'sourceBytes':12345,
                   'reports':3, 'organizations':2}
        self.receipt = dict(receipt, manifestCommit=COMMIT)
        self.index = {'sourceDate':receipt['sourceDate'], 'checkedAt':CHECKED, 'reports':3,
                      'entries':[[1, 'A', 2], [2, 'B', 1]]}
        self.manifest = {'sourceReceipt':receipt.copy(), 'sha256':receipt['seedSha256'], 'sourceSha256':receipt['sourceSha256'],
                         'sourceDate':receipt['sourceDate'], 'checkedAt':CHECKED}

    def request(self, method, path, **kwargs):
        if path == SITE+'source-receipt.json':
            if self.receipt is None:
                raise wd.SafeError('http_error',404)
            return self.receipt
        if path == SITE+'index.json':
            return self.index
        if path == f'https://raw.githubusercontent.com/{REPO}/{COMMIT}/{MANIFEST}':
            return self.manifest
        result = super().request(method,path,**kwargs)
        if '/42/jobs?' in path:
            result['jobs'][0]['steps'][0].update(started_at='2026-11-24T11:31:00Z', completed_at=FAILED_AT)
        return result


class FederalReceiptTests(unittest.TestCase):
    def test_verified_independent_check_keeps_hosted_step_failure(self):
        http = ReceiptHTTP()
        target = copy.deepcopy(TARGET)
        target.update(repo=REPO, collection_steps=['Download source'])
        target['freshness'][0].update(url=SITE+'index.json', json_path=['checkedAt'])
        row = observe(target, [], NOW, http)
        receipt = row['output']['federal_export_receipt']
        self.assertEqual((receipt['status'], receipt['checked_at'], receipt['manifest_commit']), ('verified', CHECKED, COMMIT))
        self.assertEqual((row['status'], row['execution']['collection_result'], row['execution']['collection_failed_at']),
                         ('attention','failure',FAILED_AT))
        self.assertEqual(row['execution']['latest_collection']['id'],42)

    def test_reject_other_source_invalid_count_digest_time_or_unbound_manifest(self):
        for doc, key, value in [
            ('receipt','schema',True), ('receipt','manifestCommit','main'), ('receipt','sourceUrl','https://other.example/archive.zip'), ('receipt','method','build'),
            ('receipt','sourceSha256','bad'), ('receipt','checkedAt','2026-11-24'), ('receipt','checkedAt','2026-11-25T12:00:00Z'),
            ('receipt','sourceDate','2026-11-25'), ('receipt','reports',True), ('index','reports',4),
            ('index','entries',[[1,'Other',1],[2,'Name',1]]), ('index','checkedAt','2026-11-24T11:43:00Z'),
            ('index','sourceDate','2026-11-22'), ('manifest','sourceReceipt',None), ('manifest','sourceSha256','0'*64),
            ('manifest','sha256','0'*64), ('manifest','checkedAt','2026-11-24T11:45:00Z')]:
            with self.subTest(doc=doc,key=key):
                http=ReceiptHTTP()
                getattr(http,doc)[key]=value
                self.assertEqual(verify_lobby_receipt(PublicDocuments(http),NOW), {'status':'invalid'})

    def test_missing_stale_or_different_method_never_upgrades_into_independent_https(self):
        http=ReceiptHTTP()
        http.receipt=None
        self.assertEqual(verify_lobby_receipt(PublicDocuments(http),NOW)['status'],'unavailable')
        for method in ['independent-file-import','github-actions-https','github-actions-file-import']:
            http=ReceiptHTTP()
            http.receipt['method']=http.manifest['sourceReceipt']['method']=method
            self.assertEqual(verify_lobby_receipt(PublicDocuments(http),NOW)['method'],method)
