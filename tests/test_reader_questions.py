import json
from pathlib import Path
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
from fact_pages import read_collections
from measurement import record_owner

class ReaderQuestions(unittest.TestCase):
    def test_inspection_extract(self):
        subprocess.run([sys.executable,ROOT/'facts/miners/inspections.py','--check'],check=True)

    def test_prompts_have_an_answer_and_one_opening_per_tool(self):
        rows=[r for group in read_collections(ROOT).values() for r in group if r.get('prompt')]
        self.assertEqual(len(rows),len(json.loads((ROOT/'facts/prompts.json').read_text())))
        tools=json.loads((ROOT/'data/tools.json').read_text())
        owners=[record_owner(ROOT, tools, r['record']) for r in rows if '/connections/' not in r['record']]
        self.assertEqual(len(set(owners)),len(owners))
        self.assertTrue(all(r['fact'] and r['permalink'].endswith('#'+r['id']) for r in rows))
