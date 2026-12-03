"""Verify Lobby Trail's independent source receipt against its published index and saved seed."""
import datetime as dt
import re

import watchdog as wd

SITE = 'https://coolcode.ca/lobbytrail/'
ARCHIVE = 'https://lobbycanada.gc.ca/media/mqbbmaqk/communications_ocl_cal.zip'
MANIFEST = 'data/seed/manifest.json'
REPO = 'jsdyer/lobbytrail'


def verify_lobby_receipt(documents, now):
    """A check receipt describes the acquisition method. It never changes the workflow result."""
    try:
        receipt = documents.request('GET', SITE + 'source-receipt.json', public=True)
        if not isinstance(receipt, dict) or type(receipt.get('schema')) is not int or receipt['schema'] != 1:
            raise ValueError('Unrecognized receipt')
        method = receipt['method']
        if method not in ('independent-https', 'independent-file-import', 'github-actions-https', 'github-actions-file-import'):
            raise ValueError('Unknown provenance')
        checked_at = wd.timestamp(receipt['checkedAt'])
        source_date = dt.date.fromisoformat(receipt['sourceDate'])
        if (not receipt['checkedAt'].endswith(('Z', '+00:00')) or checked_at > now or source_date > checked_at.date()
                or receipt['sourceUrl'] != ARCHIVE
                or not all(re.fullmatch('[0-9a-f]{64}', receipt[k]) for k in ('sourceSha256', 'seedSha256'))
                or not all(type(receipt[k]) is int and receipt[k] > 0 for k in ('sourceBytes', 'reports', 'organizations'))):
            raise ValueError('Invalid source identity, date, count or digest')
        index = documents.request('GET', SITE + 'index.json', public=True)
        entries = index['entries']
        if (not isinstance(entries, list) or receipt['organizations'] != len(entries)
                or index['sourceDate'] != receipt['sourceDate'] or wd.timestamp(index['checkedAt']) != checked_at
                or type(index['reports']) is not int or receipt['reports'] != index['reports']
                or not all(isinstance(e, list) and len(e) >= 3 and type(e[2]) is int and e[2] > 0 for e in entries)
                or sum(e[2] for e in entries) != receipt['reports']):
            raise ValueError('Receipt does not describe the published edition')
        commit = receipt['manifestCommit']
        if not re.fullmatch('[0-9a-f]{40}', commit):
            raise ValueError('Invalid source manifest revision')
        manifest = documents.request('GET', f'https://raw.githubusercontent.com/{REPO}/{commit}/{MANIFEST}', public=True)
        saved_receipt = {k: v for k, v in receipt.items() if k != 'manifestCommit'}
        if (manifest['sourceReceipt'] != saved_receipt or manifest['sha256'] != receipt['seedSha256']
                or manifest['sourceSha256'] != receipt['sourceSha256'] or manifest['sourceDate'] != receipt['sourceDate']
                or wd.timestamp(manifest['checkedAt']) != checked_at):
            raise ValueError('Receipt does not match the committed seed manifest')
        return {'status': 'verified', 'method': method, 'checked_at': wd.stamp(checked_at),
                'source_date': receipt['sourceDate'], 'reports': receipt['reports'], 'organizations': receipt['organizations'],
                'source_sha256': receipt['sourceSha256'], 'manifest_commit': commit}
    except wd.SafeError as error:
        return {'status': 'unavailable', 'error': error.kind}
    except (KeyError, TypeError, ValueError, IndexError):
        return {'status': 'invalid'}
