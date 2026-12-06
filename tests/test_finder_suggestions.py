import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from tool_finder import suggestions


class FinderSuggestions(unittest.TestCase):
    def test_contexts_rank_real_neighbours_and_never_repeat_the_current_tool(self):
        tools = {key: {"category": "places", "tags": []}
                 for key in ("priceatlas", "a", "b", "c", "d", "e", "f", "g")}
        tools["a"]["tags"] = tools["f"]["tags"] = ["harbour"]
        tools["g"]["category"] = "transport"
        page = "/connections/harbour/"
        picks = suggestions(tools, {page: ["a", "g", "retired"]})
        labels = lambda key: [list(tools)[i] for i in picks[key]]
        self.assertEqual(labels("")[0], "priceatlas")
        self.assertEqual(labels(page)[:2], ["a", "g"])
        self.assertEqual(labels("a")[:2], ["f", "g"])  # Exact subject match, then explicit connection.
        for key in tools:
            self.assertEqual(len(set(labels(key))), 5)
            self.assertNotIn(key, labels(key))

    def test_subject_beats_popularity_and_broad_collections(self):
        ids = ["planetpapers", "skyarchive", "priceatlas", "businessbench", "a", "b", "c", "d"]
        tools = {key: {"category": "mixed", "tags": []} for key in ids}
        tools["a"]["description"] = "Search historic observatory photographs"
        tools["b"]["title"] = "Historic observatory photographs"
        picks = suggestions(tools, {"/topics/interactive-canada/": ids})
        self.assertEqual(ids[picks["planetpapers"][0]], "skyarchive")
        self.assertEqual(ids[picks["a"][0]], "b")
