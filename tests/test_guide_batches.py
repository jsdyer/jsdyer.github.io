import json
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from guide_batches import get_batch, prefetch, text_blob


def tool(name='demo'):
    return dict(id=name, source=f'https://github.com/jsdyer/{name}', url=f'/{name}/',
                hosting='project', access='browser', sync_manifest=True)


def blob(text):
    return dict(isBinary=False, isTruncated=False, byteSize=len(text.encode()), text=text)


def response(name='Demo'):
    return dict(nameWithOwner='jsdyer/' + name, visibility='PUBLIC',
                guide=blob('Québec'), manifest=blob('{"count":5}'))


class GuideBatchTests(unittest.TestCase):
    @patch('guide_batches.subprocess.run')
    def test_public_response_despite_unrelated_graphql_error(self, run):
        run.return_value.stdout = json.dumps(dict(data={'r0':response()}, errors=[{}])).encode()
        read = prefetch([tool(), tool('other')], True)
        fallback = Mock(return_value='download')
        self.assertEqual(read('guide', fallback)(tool()), 'Québec')
        self.assertEqual(read('manifest', fallback)(tool()), {'count':5})
        fallback.assert_not_called()
        self.assertEqual(read('guide', fallback)(tool('other')), 'download')
        query = json.loads(run.call_args.kwargs['input'])['query']
        self.assertIn('HEAD:README.md', query)
        self.assertIn('HEAD:tool.json', query)
        self.assertNotIn('mutation', query)

    @patch('guide_batches.get_batch')
    def test_renamed_or_private_repository_never_published(self, fetch):
        for changes in [{'nameWithOwner':'elsewhere/demo'}, {'nameWithOwner':'jsdyer/another'},
                        {'visibility':'PRIVATE'}, {'visibility':None}]:
            fetch.return_value = {'r0':dict(response(), **changes)}
            fallback = Mock()
            read = prefetch([tool()], True)
            for field in ('guide', 'manifest'):
                with self.assertRaises(ValueError):
                    read(field, fallback)(tool())
            fallback.assert_not_called()

    def test_incomplete_or_binary_input(self):
        for changes in [{'isTruncated':True}, {'isBinary':True}, {'isBinary':None},
                        {'byteSize':1}, {'text':None}, {'byteSize':True, 'text':'x'}]:
            self.assertIsNone(text_blob(dict(blob('Québec'), **changes)))
        self.assertIsNone(text_blob(blob('x' * 1_000_001)))

    @patch('guide_batches.get_batch')
    def test_incomplete_guide_and_invalid_manifest_are_independent(self, fetch):
        fetch.return_value = {'r0':dict(response(), guide=None, manifest=blob('{"a":1,"a":2}'))}
        fallback = Mock(return_value='download')
        read = prefetch([tool()], True)
        self.assertEqual(read('guide', fallback)(tool()), 'download')
        with self.assertRaises(ValueError):
            read('manifest', fallback)(tool())
        fallback.assert_called_once_with(tool())

    @patch('guide_batches.get_batch', return_value={})
    def test_local_guides_excluded_and_manifests_opt_in_only(self, fetch):
        projects = [tool('demo' + str(i)) for i in range(21)]
        projects[0]['sync_manifest'] = False
        local = tool('jsdyer.github.io/tree/main/tools/demo')
        read = prefetch([local] + projects + [projects[1]], True)
        self.assertEqual([len(c.args[0]) for c in fetch.call_args_list], [20, 1])
        self.assertEqual(fetch.call_args.args[1], {p['id'] for p in projects[1:]})
        self.assertEqual(read('guide', lambda t:t['source'])(local), local['source'])
        prefetch([tool()], False)
        fetch.assert_called_with(['demo'], set())

    @patch('guide_batches.time.sleep')
    @patch('guide_batches.get_batch', side_effect=subprocess.TimeoutExpired('gh', 35))
    def test_outage_bounds_wait_and_uses_existing_reader(self, fetch, sleep):
        projects = [tool('demo' + str(i)) for i in range(90)]
        read = prefetch(projects, True)
        self.assertEqual(fetch.call_count, 3)
        self.assertEqual(sleep.call_count, 2)
        self.assertEqual(read('guide', lambda p:p['id'])(projects[-1]), 'demo89')

    @patch('guide_batches.subprocess.run')
    def test_only_repository_names_are_accepted(self, run):
        for name in ['..', 'other/demo', 'demo"']:
            with self.assertRaises(ValueError):
                get_batch([name], set())
        run.assert_not_called()
