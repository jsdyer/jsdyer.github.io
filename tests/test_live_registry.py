import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from check_live_registry import verify_registry, verify_pages


class LiveRegistryTests(unittest.TestCase):
    def test_manual_list_order_does_not_change_accepted_membership(self):
        verify_registry({'schema': 'coolcode.tool-registry.v1', 'tool_ids': ['beta', 'alpha']},
                        ['alpha', 'beta'])

    def test_duplicates_missing_extra_and_nonstring_ids_are_rejected(self):
        for ids in (['alpha', 'beta', 'beta'], ['alpha'], ['alpha', 'beta', 'gamma'],
                    ['alpha', None], ['alpha', {}]):
            with self.subTest(ids=ids), self.assertRaises(ValueError):
                verify_registry({'schema': 'coolcode.tool-registry.v1', 'tool_ids': ids},
                                ['alpha', 'beta'])

    def test_unexpected_response_schema_is_rejected(self):
        for value in (None, [], {}, {'schema': 'other', 'tool_ids': ['alpha']}):
            with self.subTest(value=value), self.assertRaises(ValueError):
                verify_registry(value, ['alpha'])


    def test_pages_must_be_available_and_match_public_labels(self):
        key = '8a5edab282632443'
        pages = {key: {'path': '/'}}
        response = dict(schema='coolcode.page-registry.v1', state='ready', issue=None, page_ids=[key])
        verify_pages(response, pages)
        for change in [dict(state='unavailable'), dict(state='stale'), dict(issue='http_302'),
                       dict(page_ids=[]), dict(page_ids=[key, key]), dict(page_ids=['ffffffffffffffff'])]:
            with self.assertRaises(ValueError):
                verify_pages({**response, **change}, pages)
        with self.assertRaises(ValueError):
            verify_pages(response, {key: {'path': '/about/'}})
