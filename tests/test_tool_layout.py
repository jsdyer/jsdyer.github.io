import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from tool_layout import NO_COUNTER, compact_script, pack_prompts, prompt_columns, related_questions, write_layout
import connections
import tool_paths


class SharedLayout(unittest.TestCase):
    def test_compaction_preserves_literals_operators_and_line_breaks(self):
        code = r"""
            const title = 'One = two? A : B';
            const path = /a = b | c/;
            const quote = "a \"x = y\"";
            const sum = a + +b;
            return
              (sum);
        """
        result = compact_script(code)
        for literal in ["'One = two? A : B'", "/a = b | c/", r'"a \"x = y\""', 'a + +b', 'return\n(sum)']:
            self.assertIn(literal, result)
        self.assertLess(len(result), len(code))
        template = 'const label = `two  words`;'
        self.assertEqual(compact_script(template), template)

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        for folder in ("templates", "data", "assets", "facts", "directory", "v2"):
            (self.root / folder).mkdir()
        shutil.copy(ROOT / "assets/fact-deck.mjs", self.root / "assets")
        shutil.copy(ROOT / "templates/tool-layout.js", self.root / "templates")
        shutil.copy(ROOT / "assets/tool-metrics.js", self.root / "assets")
        (self.root / "facts/discovery.json").write_text("[]")
        self.settings = json.loads((ROOT / "data/tool-layout.json").read_text())
        self.settings["excludeTools"] = []
        for folder in ("directory", "v2", "facts"):
            (self.root / folder / "index.html").write_text("<head></head><main></main>")

    def build(self):
        (self.root / "data/tool-layout.json").write_text(json.dumps(self.settings))
        write_layout(self.root, self.root, [{"access": "browser", "id": "sample"},
                                            {"access": "install", "id": "install-only"}])

    def test_one_edit_reaches_both_includes_without_adding_measurement(self):
        self.settings["announcement"] = {"label": "New records", "href": "/directory/"}
        self.settings["footer"].append({"label": "More data", "href": "/datasets/"})
        self.build()
        ui = (self.root / "assets/tool-layout.js").read_text()
        self.assertIn("New records", ui)
        self.assertIn("More data", ui)
        self.assertIn('"tools":["sample"]', ui)
        counter = (self.root / "assets/page-views.js").read_text()
        self.assertIn('"tools":["sample"]', counter)
        combined = (self.root / "assets/tool-metrics.js").read_text()
        self.assertEqual(combined.count('"tools":["sample"]'), 1)
        self.assertIn("New records", combined)
        self.assertIn('tools.filter(id=>!["noticeguide","pwncheck-kanon"].includes(id))', combined)
        self.assertIn("countToolEvent", combined)
        self.assertIn("measureFeatured", counter)
        self.assertNotIn("measureFeatured", combined)
        self.assertIn("coolcodeOldWebChoice", counter)
        self.assertNotIn("coolcodeOldWebChoice", combined)
        self.assertIn("monitorPublicErrors", combined)
        self.assertNotIn("countToolEvent", ui)
        for folder in ("directory", "facts"):
            self.assertEqual((self.root / folder / "index.html").read_text().count("/assets/page-views.js"), 1)
        self.assertNotIn("page-views", (self.root / "v2/index.html").read_text())
        self.assertIn("/assets/tool-layout.js", (self.root / "directory/index.html").read_text())
        for folder in ("v2", "facts"):
            self.assertNotIn("tool-layout", (self.root / folder / "index.html").read_text())

    def test_marks_follow_the_tool_and_use_the_svg_palette(self):
        marks = self.root / "assets/tool-marks"
        marks.mkdir()
        (self.root / "assets/tool-layout.css").write_text("")
        icon = marks / "sample.svg"
        icon.write_text('<svg viewBox="0 0 64 64"><rect fill="#142639"/><path fill="#FFBC48"/></svg>')
        self.build()
        ui = (self.root / "assets/tool-layout.js").read_text()
        self.assertIn('"flags":"1"', ui)
        self.assertIn('--cc-accent: #FFBC48', (self.root / "assets/tool-layout.css").read_text())
        icon.rename(marks / "unknown.svg")
        with self.assertRaisesRegex(ValueError, "tool and palette"):
            self.build()

    def test_examples_are_scoped_to_one_tool_and_keep_catalogue_order(self):
        (self.root / "data/tool-layout.json").write_text(json.dumps(self.settings))
        tool = dict(id="sample", access="browser", url="/sample/",
                    use_cases=[dict(title="A record", path="records/one/")],
                    result_directory=dict(title="All records", path="records/"))
        write_layout(self.root, self.root, [tool])
        choices = json.loads((self.root / "assets/examples/sample.json").read_text())
        self.assertEqual(choices, [["/sample/records/one/", "A record"], ["/sample/records/", "All records"]])
        self.assertNotIn("A record", (self.root / "assets/tool-layout.js").read_text())

    def test_refuse_external_announcement(self):
        self.settings["announcement"] = {"label": "Example", "href": "//example.com"}
        with self.assertRaisesRegex(ValueError, "CoolCode path"):
            self.build()

    def test_public_questions_are_reviewed_and_private_catalogue_tools_are_excluded(self):
        tools = json.loads((ROOT / "data/tools.json").read_text())
        ids = sorted(t["id"] for t in tools if t["access"] == "browser")
        cfg = json.loads((ROOT / "data/tool-questions.json").read_text())
        featured = cfg["featured"]
        owners = {r["id"]: r["parent"] for r in json.loads((ROOT / "data/unlisted-tools.json").read_text()) if r.get("parent")}
        transfers = connections.handoffs(ROOT, tools)
        links = tool_paths.links(ROOT, tools, transfers)
        features = {}
        indices, cards = related_questions(ROOT, tools, ids, transfers, [], feature_slots=features)
        for original, packed in zip(cards, pack_prompts(ids, cards), strict=True):
            name, text, *extra = packed
            path = extra[0] if extra else ""
            target = ids[extra[1]] if len(extra) == 2 else name.lower().replace(" ", "")
            self.assertEqual([ids.index(target), path, name, text], original)
        columns = prompt_columns(ids, cards)
        for original, row in zip(cards, zip(*(column.split("|") for column in columns), strict=True), strict=True):
            label, question, path, index = row
            slug = ids[int(index)] if index else label.lower().replace(" ", "")
            self.assertEqual([ids.index(slug), path, label, question], original)
        with self.assertRaisesRegex(ValueError, "pipe"):
            prompt_columns(ids, [[0, "", "Tool", "First | second?"]])
        destinations = {}
        for key, slot in zip(ids, indices, strict=True):
            if key in NO_COUNTER:
                self.assertIsNone(slot)
                continue
            self.assertIsNotNone(slot, key)
            index, path, label, text = cards[slot]
            target = ids[index]
            self.assertNotIn(target, NO_COUNTER | {key})
            if key in featured:
                self.assertEqual(target, owners.get(featured[key], featured[key].split("/")[0]))
            else:
                self.assertIn(target, links[key])
            self.assertTrue(label.strip() and text.endswith("?"))
            destinations[key] = "/" + target + "/" + path
        self.assertEqual(destinations["otherworldnames"], "/nasa/?region=eye&first=2022-01-20&second=2022-08-16#canada")
        self.assertEqual(destinations["buoybench"], "/oceanobservatory/?layers=scotia&below=100&months=3-8&period=B5C2#layers")
        self.assertEqual(destinations["airpair"], "/pollutantledger/?pair=mint&from=2024&to=2025#compare")
        self.assertEqual(destinations["lightkeeper"], "/tide-and-dark/?falls=saint-john,halifax&high=2026-12-28#falls")
        self.assertEqual(destinations["drawledger"], "/processinghistory/?program=supervisa&country=PH&start=2026-09-09&end=2026-12-02#between")
        self.assertEqual(destinations["mainstreetcensus"], "/businessbench/rent-and-profit/")
        self.assertEqual(destinations["contractpatterns"], "/bidwindow/long-deadlines/")
        self.assertEqual(destinations["inflation-basket"], "/pantryprices/history/")
        self.assertEqual(destinations["campusshift"], "/tuitiontrail/")
        # The store is a section with its own question and its own onward link.
        for child, route in (
                ("dotcomledger", "/mergerdiary/brandtrail/#answer=telecom"),
                ("brandtrail", "/corporateghosts/provinces.html"),
                ("bricktimeline", "/cardchronicle/"),
                ("canadian78s", "/cancon-atlas/mixed-decisions/"),
                ("manualshelf", "/mediaechoes/"),
                ("observatoryatlas", "/satpasses/same-sky/"),
                ("cameracabinet", "/fireballledger/#shutter=2026-01-30&view=play"),
                ("wordtimeline", "/bookgraveyard/#race=anne&view=play"),
                ("consolechronicle", "/decadebox/retrocomputerstore/#dilemma=1983&view=play"),
                ("retrocomputerstore", "/sharewareshelf/skinparade/"),
                ("mintmarks", "/fraudpulse/#notes=race&view=play")):
            index, path, _, _ = cards[features[child]]
            self.assertEqual("/" + ids[index] + "/" + path, route)
        self.assertEqual(destinations["gateclock"], "/terminalpulse/")
        self.assertEqual(destinations["schoolcompass"], "/carecompass/")
        self.assertEqual(destinations["businessbench"], "/mainstreetcensus/")
        self.assertEqual(destinations["collectorcatalogue"], "/postmarkplaces/postal-directory-1874/money-orders/")
        self.assertEqual(destinations["waitatlas"], "/respiratoryseasons/results/peak-calendar/")
        self.assertEqual(destinations["radarscope"], "/observatory/")
        self.assertEqual(destinations["spectrumatlas"], "/spectrum-explorer/3500-mhz-auction/")
        self.assertEqual(destinations["pantryprices"], "/priceatlas/work-time/")
        self.assertEqual(destinations["snowcourses"], "/weatherarchive/climate/matches/")
        self.assertEqual(destinations["tide-and-dark"], "/sunledger/")
        self.assertEqual(destinations["highwayframe"], "/borderpulse/")
        self.assertEqual(cfg["features"]["directorydays"], "domainalmanac")
        self.assertEqual(destinations["measurebench"], "/torrentlens/")
        self.assertEqual(destinations["spectrum-explorer"], "/spectrumatlas/examples/langley/")
        self.assertIn("/importtrail/records/hs-090111/?from=2023&to=2024&origin=Brazil#compare", destinations.values())
        self.assertEqual(destinations["postmarkplaces"], "/collectorcatalogue/stampshelf/#post=100&view=play")
        self.assertEqual(destinations["domainalmanac"], "/webhistory/directorydays/#place=Ontario/Brantford")
        self.assertEqual(destinations["licencestreets"], "/businessbench/businesssurvival/starting-employees/")
        self.assertEqual(destinations["robotwatch"], "/radarscope/")
        self.assertEqual(destinations["planetpapers"], "/eclipseatlas/#race=canada&view=play")
        self.assertEqual(destinations["priceatlas"], "/pantryprices/#till=bread&view=play")
        self.assertEqual(destinations["cancon-atlas"], "/charttimemachine/#comeback=harrison&view=play")
        self.assertEqual(destinations["crownlosses"], "/paperchequetrail/#piles=july&view=play")
        self.assertEqual(destinations["campcalendar"], "/parkvisits/#photo=atlantic&view=play")
        self.assertEqual(destinations["decadebox"], "/ballparkdiary/#seriesgame=jays&view=play")
        self.assertEqual(destinations["eclipseatlas"], "/cityglow/#lights=toronto&view=play")
        self.assertEqual(destinations["recallradar"], "/foodlabledger/#shelf=olive&view=play")
        for source in ("hardwarebench", "lostcode", "householdrewind"):
            self.assertEqual(destinations[source], "/decadebox/retrocomputerstore/#dilemma=1983&view=play")
        self.assertEqual(destinations["libraryworkbench"], "/bookgraveyard/#race=anne&view=play")
        self.assertEqual(destinations["parcelbench"], "/postmarkplaces/#stamp=halifax&view=play")
        self.assertEqual(destinations["dockdiary"], "/bikecounts/#sprint=toronto&view=play")
        self.assertEqual(destinations["carbench"], "/maplegarage/#dash=regent&view=play")
        self.assertEqual(destinations["tuitiontrail"], "/schoolhouseledger/#desks=1895&view=play")
        self.assertEqual(destinations["citycheques"], "/expensereceipt/#nights=invermere&view=play")
        self.assertEqual(destinations["hiddenwater"], "/lakeprofiles/#rainbow=ontario&view=play")
        self.assertEqual(destinations["bidwindow"], "/citycheques/#tie=suppliers&view=play")
        self.assertEqual(destinations["trawldeck"], "/clamground/#cannery=1931&view=play")
        self.assertEqual(destinations["parkvisits"], "/crossingcam/#gap=buffalo&view=play")
        self.assertEqual(destinations["ferrycountss"], "/shipwrecks/#calendar=1873&view=play")
        self.assertEqual(destinations["basketmath"], "/priceatlas/cart-flip/#basket=BC-NS-2026-10&view=play")
        self.assertEqual(destinations["cratershelf"], "/otherworldnames/#rings=canada&view=play")
        self.assertEqual(destinations["petnamewaves"], "/namewaves/#race=iceland&view=play")
        self.assertEqual(destinations["transitreceipt"], "/ferrycountss/#boats=woodside&view=play")
        self.assertEqual(destinations["streetnamesakes"], "/publicartatlas/#pins=ottawa&view=play")
        self.assertEqual(destinations["skygeometry"], "/sciencearcade/sparecycles/#spin=j1913,j2039&view=play")

    def test_featured_activity_requires_a_registered_parent_path(self):
        tools = [dict(id=key, title=key, access="browser") for key in ("source", "target")]
        question = {"question":"How much?"}
        cfg = dict(featured={"source":"target/unlisted"}, questions={"target/unlisted":question})
        (self.root / "data/tool-questions.json").write_text(json.dumps(cfg))
        with self.assertRaisesRegex(ValueError, "Unreviewed discovery activity"):
            related_questions(self.root, tools, ["source", "target"], [], [])

    def test_unreviewed_questions_cannot_send_visitors_to_new_paths(self):
        tools = [dict(id=key, title=key, access="browser") for key in ("source", "target")]
        card = dict(question="How much?", path="other/")
        cfg = dict(featured={"source": "target"}, questions={"target": card})
        src = self.root / "data/tool-questions.json"
        src.write_text(json.dumps(cfg))
        with self.assertRaisesRegex(ValueError, "Unreviewed discovery path"):
            related_questions(self.root, tools, ["source", "target"], [], [])
        card.pop("path")
        src.write_text(json.dumps(cfg))
        self.assertEqual(related_questions(self.root, tools, ["source", "target"], [], ["target"]),
                         ([None, None], []))
        cfg["featured"] = {"target": "target"}
        src.write_text(json.dumps(cfg))
        with self.assertRaisesRegex(ValueError, "Invalid featured tool"):
            related_questions(self.root, tools, ["source", "target"], [], [])
