"""Validate the read credential before replacing an installed credential."""
import getpass
import json
import os
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
import mirror


def main():
    path = Path('/etc/coolcode-analytics/cloudflare')
    if len(sys.argv)==1 and path.is_file():
        print('Keeping existing D1 credential')
        return
    if len(sys.argv)!=3:
        raise SystemExit('Supply account ID and reporting database UUID to install.sh')
    with open('/dev/tty','w') as tty:
        token=getpass.getpass('Cloudflare D1 Read token (hidden): ',stream=tty)
    data=dict(account=sys.argv[1], database=sys.argv[2], token=token.strip())
    query=mirror.reader(data)
    result=query('SELECT id FROM counter_snapshot WHERE id=1',[])
    if (not result.get('success') or result.get('results')!=[{'id':1}]
            or result.get('meta',{}).get('rows_written')!=0):
        raise SystemExit('Unable to verify reporting database')
    with tempfile.NamedTemporaryFile(mode='w', dir=path.parent, delete=False) as t:
        json.dump(data,t)
        t.flush()
        os.fsync(t.fileno())
    os.replace(t.name,path)
    print('Read access confirmed on the reporting database')


if __name__=='__main__':
    try:
        main()
    except mirror.Failure as exc:
        raise SystemExit(str(exc)) from None
    except Exception as exc:
        raise SystemExit('Credential check failed. Check D1 Read permission and database. '+type(exc).__name__) from None
