"""Release invariants for the shared Explore catalogue."""
from copy import deepcopy
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'scripts'))
import experiences


class Experiences(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.entries = experiences.read(ROOT)
        cls.tools = json.loads((ROOT/'data/tools.json').read_text())
        cls.topics = json.loads((ROOT/'data/topics.json').read_text())

    def test_all_published_activities_are_selectable_and_linked_from_a_guide(self):
        experiences.validate(self.entries, self.tools, self.topics)
        public = experiences.public_catalogue(self.entries)
        self.assertTrue(all('markers' not in item for item in public['experiences']))
        self.assertEqual(set(public['kinds']), {item['kind'] for item in self.entries})
        self.assertLessEqual({item['id'] for item in self.entries},
            {key for topic in self.topics.values() for key in topic.get('experiences', [])})

    def test_rejects_duplicate_names_foreign_urls_and_wrong_ownership(self):
        item = self.entries[0]
        for edit in [dict(name=item['name'].upper()), dict(href=item['href']), dict(parent=None),
                     dict(id=item['id']), dict(href='//coolcode.ca/'), dict(href='/admin/'),
                     dict(href=self.entries[1]['href']+'?example=1'), dict(kind='everything'),
                     dict(markers=['same','same']), dict(related=[item['id'],item['id']]),
                     dict(related=['missing',item['id']])]:
            with self.subTest(edit=edit), self.assertRaises(ValueError):
                rows = deepcopy(self.entries)
                rows[1].update(edit)
                experiences.validate(rows, self.tools, self.topics)

    def test_body_links_and_metadata_are_escaped(self):
        rows = deepcopy(self.entries)
        rows[0].update(name='<image>', intro='<script>', aliases=['" onclick="'])
        html = experiences.render_card(rows[0], {x['id']:x for x in rows}, {})
        self.assertNotIn('<script>', html)
        self.assertNotIn('<image>', html)
        self.assertNotIn('" onclick="', html)
        self.assertEqual(html.count('class="more"'), 1)
