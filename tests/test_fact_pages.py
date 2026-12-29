from html import escape
import gzip
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from tool_layout import write_layout
import connections
import public_questions
from fact_pages import discovery_feed, read_collections, record_paths, write_fact_pages


class FactPagesTest(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        (self.root / "facts/data").mkdir(parents=True)
        (self.root / "facts/inputs").mkdir()
        (self.root / "facts/inputs/edition.csv").write_text("label,value\nA,8\nB,5\n")
        (self.root / "templates").mkdir()
        template = Path(__file__).resolve().parents[1] / "templates/facts.html"
        (self.root / "templates/facts.html").write_text(template.read_text())
        self.selection = self.root / "facts/discovery-ids.json"
        self.selection.write_text('["first-sample"]')
        self.record = {
            "id": "first-sample", "topic": "Samples", "title": "A exceeds B", "fact": "A reached 8 versus 5 for B.",
            "method": "Compare the two case counts.", "question": "Which case reached 8?", "options": list("ABCD"),
            "answer": "A", "record": "https://coolcode.ca/sample/", "source": "https://example.org/edition",
            "publisher": "Sample archive", "snapshot": "Sample edition", "evidence": [
                {"label": "A", "value": "8"}, {"label": "B", "value": "5"}],
            "input": "https://coolcode.ca/facts/inputs/edition.csv",
        }

    def save(self):
        (self.root / "facts/data/samples.json").write_text(json.dumps([self.record]))

    def test_topic_permalink_static_evidence_and_checked_input_are_published_together(self):
        self.save()
        stage = self.root / "dist"
        stage.mkdir()
        write_fact_pages(stage, self.root)
        bank = json.loads((stage / "facts/bank.json").read_text())
        self.assertEqual(bank[0]["permalink"], "/facts/samples/#first-sample")
        proof = (stage / "facts/samples/index.html").read_text()
        for value in ('id="first-sample"', "Compare the two case counts.", self.record["input"], self.record["source"]):
            self.assertIn(value, proof)
        schema = json.loads(proof.split('<script type="application/ld+json">')[1].split("</script>")[0])
        self.assertEqual(schema["mainEntity"]["itemListElement"][0]["url"],
                         "https://coolcode.ca/facts/samples/#first-sample")
        self.assertEqual(schema["breadcrumb"]["itemListElement"][-1]["item"],
                         "https://coolcode.ca/facts/samples/")
        self.assertEqual((stage / "facts/inputs/edition.csv").read_bytes(),
                         (self.root / "facts/inputs/edition.csv").read_bytes())

    def test_discovery_follows_edits_and_accepts_another_reviewed_id(self):
        second = dict(self.record, id="next-sample", fact="On the two matched dates, Montréal reached 9.")
        (self.root / "facts/data/samples.json").write_text(json.dumps([self.record, second]))
        self.selection.write_text('["next-sample","first-sample"]')
        stage = self.root / "dist"
        stage.mkdir()
        write_fact_pages(stage, self.root)
        self.assertEqual(json.loads((stage / "facts/discovery.json").read_text()), [
            {"topic": "Samples", "fact": second["fact"], "href": "/facts/samples/#next-sample"},
            {"topic": "Samples", "fact": self.record["fact"], "href": "/facts/samples/#first-sample"},
        ])

    def test_discovery_rejects_missing_repeated_or_overlong_selections(self):
        self.record["fact"] = "x" * 161
        self.save()
        bank = read_collections(self.root)["samples"]
        for ids, error in [(["gone"], "Unknown"), (["first-sample"] * 2, "Duplicate"),
                           (["first-sample"], "160 characters")]:
            with self.subTest(ids=ids), self.assertRaisesRegex(ValueError, error):
                self.selection.write_text(json.dumps(ids))
                discovery_feed(self.root, bank)

    def test_ballgame_facts_match_the_reviewed_scorecards(self):
        root = Path(__file__).resolve().parents[1]
        subprocess.run([sys.executable, root / "facts/miners/ballgames.py", "--check"], check=True)
        rows = read_collections(root)["ballgames"]
        self.assertEqual([r["answer"] for r in rows], ["13,006", "13", "Las Vegas"])
        self.assertIn(rows[0]["id"], json.loads((root / "facts/discovery-ids.json").read_text()))
        self.assertTrue(rows[0]["prompt"].endswith("?"))
        for row, code in zip(rows, ("TOR199707010", "TOR199707020", "OAK199604010")):
            self.assertEqual(row["record"], "https://coolcode.ca/ballparkdiary/#game=" + code)
            self.assertTrue(row["source"].endswith(f"/B{code[7:]}{code[:3]}{code[3:7]}.htm"))
            self.assertIn("copyrighted by Retrosheet", row["snapshot"])
            self.assertTrue(all("www.retrosheet.org/" in item["url"] for item in row["evidence"]))

    def test_glacier_facts_reproduce_and_open_the_reviewed_reporting_years(self):
        root = Path(__file__).resolve().parents[1]
        subprocess.run([sys.executable, root / "facts/miners/glaciers.py", "--check"], check=True)
        rows = read_collections(root)["glaciers"]
        self.assertEqual([row["answer"] for row in rows], ["2000", "Place Glacier only", "1,310 litres"])
        self.assertIn(rows[0]["id"], json.loads((root / "facts/discovery-ids.json").read_text()))
        self.assertIn("preliminary", rows[0]["fact"])
        self.assertTrue(rows[0]["prompt"].endswith("?"))
        self.assertIn("site=57&compare=41&from=2010&to=2012&year=2011", rows[1]["record"])
        self.assertIn("site=16&compare=39&year=2011", rows[2]["record"])
        for row in rows:
            self.assertEqual(row["source"], "https://doi.org/10.5904/wgms-fog-2026-02-10")
            self.assertIn(row["source"], row["snapshot"])
            for url in [row["record"], *(item["url"] for item in row["evidence"])]:
                self.assertTrue(url.startswith("https://coolcode.ca/glacierledger/?"))
                self.assertIn("edition=2026-02-10", url)

    def test_december_records_keep_evidence_quiz_and_discovery_together(self):
        root = Path(__file__).resolve().parents[1]
        subprocess.run([sys.executable, root / "facts/miners/december-records.py", "--check"], check=True)
        selected = set(json.loads((root / "facts/discovery-ids.json").read_text()))
        collections = read_collections(root)
        for slug in ("committee-hearings", "heritage-photos", "tender-notices"):
            links = record_paths(slug, collections, json.loads((root / "facts/answers.json").read_text()))
            self.assertIn('/facts/questions/', links)
            self.assertEqual(links.count('/facts/quiz/?topic='), 2)
            self.assertNotIn('?topic=' + slug, links)
            self.assertEqual(len(collections[slug]), 5)
            self.assertGreaterEqual(sum(row["id"] in selected for row in collections[slug]), 2)
            self.assertEqual(sum("prompt" in row for row in collections[slug]), 1)

    def test_processing_comparison_reproduces_from_the_linked_editions(self):
        root = Path(__file__).resolve().parents[1]
        subprocess.run([sys.executable, root / "facts/miners/processing-times.py"], check=True)
        cards = json.loads((root / "facts/data/processing-times.json").read_text())
        self.assertEqual(len(cards), 5)
        for card in cards:
            self.assertTrue(card["input"].endswith("/facts/inputs/processing-times-2026-12-02.json"))
            self.assertTrue(card["evidence"][-1]["url"].endswith("/field-notes/ircc-processing-times-by-country/"))

    def test_threshold_examples_reproduce_from_reviewed_inputs(self):
        root = Path(__file__).resolve().parents[1]
        subprocess.run([sys.executable, root / "facts/miners/fees.py", "--check"], check=True)
        rows = json.loads((root / "facts/data/fees-and-thresholds.json").read_text())
        selected = json.loads((root / "facts/discovery-ids.json").read_text())
        self.assertEqual({row["id"]: row["answer"] for row in rows}, {
            "threshold-care": "$750", "threshold-rent": "$810 loss", "threshold-webb": "8",
            "threshold-north": "$835", "threshold-duty": "£20,000",
            "threshold-foundation": "$485,000", "threshold-torix": "36 hours",
        })
        self.assertTrue(any(row["id"] in selected for row in rows))

    def test_canada_traffic_facts_reproduce_from_dated_extract(self):
        root = Path(__file__).resolve().parents[1]
        subprocess.run([sys.executable, root / "facts/miners/canada-ca.py", "--check"], check=True)
        rows = json.loads((root / "facts/data/canada-ca.json").read_text())
        linux = next(row for row in rows if row["id"] == "canada-ca-linux")
        self.assertEqual(linux["answer"], "122%")
        self.assertIn("label=GNU%2FLinux", linux["record"])
        self.assertIn("from=2025-11", linux["record"])
        self.assertIn("to=2026-11", linux["record"])

    def test_published_discovery_feed_is_small_and_links_to_exact_evidence(self):
        root = Path(__file__).resolve().parents[1]
        stage = self.root / "dist"
        stage.mkdir()
        write_fact_pages(stage, root)
        payload = (stage / "facts/discovery.json").read_bytes()
        self.assertLess(len(payload), 56 * 1024)
        self.assertLess(len(gzip.compress(payload)), 16 * 1024)
        # This stage now includes the reviewed question deck and its controls.
        # The published file, with the finder appended, has a separate budget
        # in tests/discovery-delivery.test.mjs. Verify every link survives.
        assets = stage / "assets"
        assets.mkdir(exist_ok=True)
        script = assets / "tool-metrics.js"
        script.write_bytes((root / "assets/tool-metrics.js").read_bytes())
        catalogue = json.loads((root / "data/tools.json").read_text())
        write_layout(stage, root, catalogue)
        self.assertLess(len(gzip.compress(script.read_bytes())), 32 * 1024)
        embedded = script.read_text().split("const {settings, groups, tools, stories} = ", 1)[1]
        layout = json.JSONDecoder().raw_decode(embedded)[0]
        groups, ids, settings = layout["groups"], layout["tools"], layout["settings"]
        self.assertEqual(ids, sorted(t["id"] for t in catalogue if t["access"] == "browser"))
        # The low-bandwidth layout must still recover both original dates,
        # including the ones outside the most common release month.
        changes = json.loads((root / "data/tool-changes.json").read_text())
        tools_by_id = {row["id"]: row for row in catalogue}

        def expand(day):
            return settings["datePrefix"] + day if len(day) == 2 else day

        # Mirror the toolbar unpacking, including empty first and last slots.
        settings["dates"] = settings["dates"].split(",")
        settings["handoffs"] = [s or None for s in settings["handoffs"].split(",")]
        settings["subjects"] = [[int(i) for i in s.split(".")] if s else [] for s in settings["subjects"].split(",")]
        self.assertEqual(len(ids), len(settings["dates"]))
        for key, entry in zip(ids, settings["dates"]):
            day, _, probe = entry.partition("+")
            self.assertEqual(expand(day), changes.get(key, {}).get("date", ""), key)
            if probe:
                first = tools_by_id[key]["data_info"]["probes"][0]
                self.assertEqual(expand(probe[1:]), first["value"][:10], key)
                self.assertEqual(settings["dateLabels"][int(probe[0])], first["label"], key)
        for field in ("subjects", "handoffs", "flags"):
            self.assertEqual(len(settings[field]), len(ids))
        handoffs = {}
        for row in connections.handoffs(root, catalogue):
            for side in ("from_id", "to_id"):
                handoffs.setdefault(row[side], row["id"])
        owners = {tool for row in public_questions.load(root, catalogue) for tool in row["tools"]}
        owners.update(row["owner"] for row in public_questions.explorations(root, catalogue))
        self.assertEqual(settings["handoffs"], [handoffs.get(key) for key in ids])
        subjects = {}
        for row in json.loads((stage / "facts/bank.json").read_text()):
            key = row["record"].removeprefix("https://coolcode.ca/").split("/")[0]
            if row.get("prompt"):
                owners.add(key)
            if row["topicSlug"] in groups:
                subjects.setdefault(key, set()).add(row["topicSlug"])
        for key, digit in zip(ids, settings["flags"], strict=True):
            self.assertIn(digit, "01234567")
            self.assertEqual(bool(int(digit) & 4), key in owners, key)
            self.assertEqual(bool(int(digit) & 2), (stage / f"assets/examples/{key}.json").is_file(), key)
            self.assertEqual(bool(int(digit) & 1), (root / f"assets/tool-marks/{key}.svg").is_file(), key)
        slugs = list(groups)
        for key, positions in zip(ids, settings["subjects"]):
            self.assertEqual({slugs[i] for i in positions or []}, subjects.get(key, set()), key)
        rebuilt = []
        for slug, (topic, cards) in groups.items():
            for anchor, fact in cards:
                key = anchor[1:] if anchor.startswith("!") else f"{slug}-{anchor}"
                rebuilt.append(dict(topic=topic, fact=fact, href=f"/facts/{slug}/#{key}"))
        feed = json.loads(payload)
        self.assertEqual({r["topic"] for r in rebuilt}, {r["topic"] for r in feed})
        for topic in {r["topic"] for r in feed}:
            self.assertEqual([r for r in rebuilt if r["topic"] == topic],
                             [r for r in feed if r["topic"] == topic][:2])
        self.assertIn("fetch('/facts/discovery.json'", script.read_text())
        rows = {row["permalink"]: row for row in json.loads((stage / "facts/bank.json").read_text())}
        self.assertEqual(len({row["question"] for row in rows.values()}), len(rows))
        for row in rows.values():
            self.assertTrue(row["toolName"] and row["input"])
        feed = json.loads(payload)
        self.assertEqual({item["topic"] for item in feed}, {row["topic"] for row in rows.values()})
        for item in feed:
            route, key = item["href"].split("#")
            row = rows[item["href"]]
            self.assertEqual(item["fact"], row["fact"])
            page = (stage / route.lstrip("/") / "index.html").read_text()
            card = page.split(f'id="{key}" data-fact-card>', 1)[1].split("</article>", 1)[0]
            for value in (row["fact"], row["record"], row["source"], row["method"], row["snapshot"], row["toolName"], row["input"]):
                self.assertIn(escape(value), card)

    def test_reject_ambiguous_answer_and_missing_snapshot(self):
        self.record["options"][-1] = "a"
        self.save()
        with self.assertRaisesRegex(ValueError, "distinct choices"):
            read_collections(self.root)
        self.record["options"] = list("ABCD")
        self.save()
        (self.root / "facts/inputs/edition.csv").unlink()
        with self.assertRaisesRegex(ValueError, "missing input snapshot"):
            read_collections(self.root)
