import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from community_directory import check_tools


class DirectoryTools(unittest.TestCase):
    def check(self, *urls):
        check_tools(dict(name='Museum', related=[dict(label='Archive', url=url) for url in urls]), {'/archive/'})

    def test_accepts_specific_records_and_queries(self):
        self.check('/archive/', '/archive/galway/', '/archive/?name=Galway#photos')

    def test_requires_a_real_tool_on_each_listing(self):
        for urls in ((), ('/archive-other/',), ('/archive/%2e%2e/other/',),
                     ('/archive/', '/archive/'), ('/directory/',), ('/archive/', '/unlisted/')):
            with self.subTest(urls=urls), self.assertRaises(ValueError):
                self.check(*urls)
