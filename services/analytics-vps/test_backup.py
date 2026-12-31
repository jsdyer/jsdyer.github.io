import contextlib
import io
import json
from pathlib import Path
import sqlite3
import sys
import tempfile
import unittest
from unittest.mock import patch

import backup

ACCOUNT = 'b'*32
DATABASE = '00000000-0000-0000-0000-000000000000'
SQL = b"""
PRAGMA defer_foreign_keys=TRUE;
CREATE TABLE counts(day TEXT,type TEXT,total INTEGER);
INSERT INTO counts VALUES('2026-12-24','pageview',30);
CREATE TABLE counter_snapshot(id INTEGER,eligible INTEGER,toolShort INTEGER,toolDistributed INTEGER,siteShort INTEGER,siteDistributed INTEGER,kept INTEGER);
INSERT INTO counter_snapshot VALUES(1,24,1,2,3,4,14);
""" + b''.join(f'CREATE TABLE t{i}(x);\n'.encode() for i in range(108))
NAMES = ['counts', 'counter_snapshot'] + ['t'+str(i) for i in range(108)]


class BackupTest(unittest.TestCase):
    def setUp(self):
        self.calls=[]
        self.stdout=io.StringIO()
        self.stack=contextlib.ExitStack()
        self.addCleanup(self.stack.close)
        self.stack.enter_context(contextlib.redirect_stdout(self.stdout))
        self.stack.enter_context(patch('backup.time.sleep'))

    def fake(self,base,token,path='',payload=None):
        self.assertEqual(base,backup.endpoint(ACCOUNT,DATABASE))
        self.calls.append((path,dict(payload or {})))
        if path=='':
            return {'name':'coolcode-reports'}
        if path=='/query':
            self.assertEqual(payload,{'sql':backup.table_names()})
            return [{'success':True,'meta':{'rows_written':0},'results':[{'name':x, 'is_virtual':0} for x in NAMES]}]
        self.assertEqual(path,'/export')
        if payload=={'output_format':'polling','current_bookmark':'testmark'}:
            return {'status':'complete','result':{'signed_url':'https://example.org/private?download=redacted'}}
        self.assertEqual(payload,{'output_format':'polling'})
        return {'status':'active','at_bookmark':'testmark'}

    def test_target_guard(self):
        with self.assertRaises(RuntimeError):
            backup.endpoint('a/../b', DATABASE)
        with self.assertRaises(RuntimeError):
            backup.endpoint(ACCOUNT, 'other?host=')
        with patch.object(backup,'api',return_value={'name':'elsewhere'}) as fetch:
            with self.assertRaisesRegex(RuntimeError,'Unexpected database'):
                backup.obtain('fake', 'fake')
            self.assertEqual(fetch.call_count,1)

    def test_virtual_tables_stop_before_export(self):
        def with_virtual(*args):
            data=self.fake(*args)
            if isinstance(data,list):
                data[0]['results'][-1]['is_virtual']=1
            return data
        with patch.object(backup,'api',with_virtual), self.assertRaisesRegex(RuntimeError,'Virtual table'):
            backup.obtain(backup.endpoint(ACCOUNT,DATABASE),'token')
        self.assertEqual([path for path,_ in self.calls],['','/query'])

    def test_export_error_wins_over_complete(self):
        def failed(*args):
            data=self.fake(*args)
            if isinstance(data,dict) and data.get('status')=='complete':
                data['success']=False
            return data
        with patch.object(backup,'api',failed),patch.object(backup,'get_bytes') as download:
            with self.assertRaisesRegex(RuntimeError,'unsuccessful'):
                backup.obtain(backup.endpoint(ACCOUNT,DATABASE),'token')
            download.assert_not_called()

    def test_integrity_and_archive_boundaries(self):
        backup.trial_restore(SQL,NAMES)
        for change in (b"ATTACH DATABASE ':memory:' AS other;", b'DROP TABLE t2;',
                       b'UPDATE counter_snapshot SET kept=1;'):
            with self.assertRaises((RuntimeError,sqlite3.Error)):
                backup.trial_restore(SQL+change,NAMES)

    def test_polling(self):
        with patch.object(backup,'api',self.fake),patch.object(backup,'get_bytes',return_value=SQL) as download:
            data,info=backup.obtain(backup.endpoint(ACCOUNT,DATABASE),'token')
            self.assertEqual(data,SQL)
            self.assertEqual(info['bookmark'],'testmark')
            self.assertIsNone(download.call_args.args[0].get_header('Authorization'))
            self.assertEqual([path for path,_ in self.calls],['','/query','/export','/export'])

    @unittest.skipUnless(Path('/usr/bin/gpg').is_file(),'GnuPG required for offline round trip')
    def test_backup_receipt_and_offline_check(self):
        home=Path(self.stack.enter_context(tempfile.TemporaryDirectory()))
        for p in (patch('backup.api',self.fake),patch('backup.get_bytes',return_value=SQL),
                  patch.object(Path,'home',return_value=home),patch('sys.stdin.isatty',return_value=True),
                  patch('getpass.getpass',side_effect=['fixture-passphrase']*2+['fixture-key']+['fixture-passphrase']*2)):
            self.stack.enter_context(p)
        with patch.object(sys,'argv',['backup.py','--export','--account',ACCOUNT,'--database',DATABASE]):
            backup.main()
        archive=next(home.glob('*/*.sql.gpg'))
        self.assertEqual(archive.stat().st_mode&0o777,0o600)
        self.assertNotIn(b'CREATE TABLE',archive.read_bytes())
        receipt=Path(str(archive)+'.json')
        self.assertEqual(json.loads(receipt.read_text())['tables'],NAMES)
        with patch.object(sys,'argv',['backup.py','--verify',str(archive)]):
            backup.main()
            archive.write_bytes(archive.read_bytes()[:-1])
            with self.assertRaisesRegex(RuntimeError,'Archive differs'):
                backup.main()
        self.assertEqual(len(self.calls),4)
        for text in ('fixture-passphrase','fixture-key','example.org/private'):
            self.assertNotIn(text,self.stdout.getvalue()+receipt.read_text())
