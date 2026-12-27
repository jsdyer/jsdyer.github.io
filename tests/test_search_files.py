from pathlib import Path
import json
import sys
import tempfile
import unittest
from xml.etree import ElementTree

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from build import section_datasets, render_datasets, source_check_time, write_search_files, write_topics
from render_guide_previews import card_for, with_card


class SearchFilesTests(unittest.TestCase):
    def test_topic_lists_match_public_tasks_and_keep_presets_out_of_page_urls(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "data").mkdir()
            (root / "templates").mkdir()
            (root / "templates/topic.html").write_text("{{TOPIC_SCHEMA}}")
            label = 'Try "east" & </script>'
            selection = "?place=ns&time=12:30#history~1999"
            task = {"tool": "sample", "label": label, "help": "Select a year.", "selection": selection}
            (root / "data/topics.json").write_text(json.dumps({"local": {
                "title": "Local", "intro": "Explore.", "tasks": [task]}}))
            write_topics(root, [{"id": "sample", "url": "/sample/", "access": "browser"}], root)
            source = (root / "topics/local/index.html").read_text()
            self.assertNotIn("</script>", source)
            schema = json.loads(source)
            self.assertEqual(schema["url"], "https://coolcode.ca/topics/local/")
            self.assertEqual([entry["name"] for entry in schema["breadcrumb"]["itemListElement"]],
                             ["CoolCode", "Topics", "Local"])
            self.assertEqual(schema["mainEntity"]["itemListElement"], [
                {"@type": "ListItem", "position": 1, "name": label,
                 "url": "https://coolcode.ca/sample/" + selection}])
            index = json.loads((root / "topics/index.html").read_text())
            self.assertEqual(index["mainEntity"]["itemListElement"][-1]["url"], schema["url"])
            self.assertEqual(len(index["breadcrumb"]["itemListElement"]), 2)

    def test_discovery_previews_keep_curated_images_and_existing_summaries(self):
        row = {"title": "Fish & birds", "group": "Topics", "path": "/topics/nature/"}
        base = ('<meta name="description" content="Nature">'
                '<meta property="og:description" content="A walk outside">'
                '<meta name="twitter:card" content="summary">')
        self.assertIsNone(card_for(base + '<meta name="robots" content="noindex">', "", row))
        self.assertIsNone(card_for(base + '<meta property="og:image" content="/custom.png">', "", row))
        self.assertIsNone(card_for(base + '<meta\n property="og:image"\n content="/custom.png">', "", row))
        head = base + '<meta property="og:image" content="https://coolcode.ca/assets/coolcode-share.png">'
        card = card_for(head, '<h2><a href="/fish/">Catch &amp; release</a></h2>', row)
        self.assertIn("Catch & release", card["detail"])
        result = with_card(head, row, card, "https://coolcode.ca/assets/card.jpg")
        self.assertNotIn("coolcode-share.png", result)
        self.assertIn("Fish &amp; birds", result)
        self.assertIn("Catch &amp; release", result)
        self.assertIn("A walk outside", result)
        for name in ("og:image", "twitter:card", "og:description", "og:image:alt"):
            self.assertEqual(result.count(f'"{name}"'), 1)
        self.assertIsNone(card_for(result, "", row))

    def test_topic_guide_must_resolve_to_a_real_article(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "data").mkdir()
            (root / "templates").mkdir()
            (root / "templates/topic.html").write_text("{{TASKS}}")
            link = {"slug": "rent", "label": "Rent & tuition"}
            task = {"tool": "fees", "label": "Compare fees", "help": "Select a year.", "field_note": link}
            (root / "data/topics.json").write_text(json.dumps({"study": {
                "title": "Study", "intro": "Cost comparisons.", "tasks": [task]}}))
            tool = {"id": "fees", "url": "/fees/", "access": "browser"}
            with self.assertRaisesRegex(ValueError, "field note rent is missing"):
                write_topics(root / "dist", [tool], root)
            note = root / "field-notes/rent/index.html"
            note.parent.mkdir(parents=True)
            note.write_text("<h1>Rent and tuition</h1>")
            write_topics(root / "dist", [tool], root)
            page = (root / "dist/topics/study/index.html").read_text()
            self.assertIn('<a href="/field-notes/rent/">Rent &amp; tuition</a>', page)

    def test_topic_links_a_named_record_inside_its_collection(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "data").mkdir()
            (root / "templates").mkdir()
            (root / "templates/topic.html").write_text("{{TASKS}}")
            item = {"tool": "example", "label": "Read the record", "help": "Compare observations.", "record": "sample"}
            topics = {"local": {"title": "Local", "intro": "Local observations.", "tasks": [item]}}
            config = root / "data/topics.json"
            config.write_text(json.dumps(topics))
            tool = {"id": "example", "access": "browser", "url": "/example/",
                    "result_directory": {"path": "records/", "title": "All records"}}
            write_topics(root, [tool], root)
            page = (root / "topics/local/index.html").read_text()
            self.assertIn('<a href="/example/records/sample/">Read the record</a>', page)
            self.assertIn('<a href="/example/records/">All records</a>', page)
            item["selection"] = "?place=ns-19&time=12:30#history"
            config.write_text(json.dumps(topics))
            write_topics(root / "preset", [tool], root)
            self.assertIn('/records/sample/?place=ns-19&amp;time=12:30#history"',
                          (root / "preset/topics/local/index.html").read_text())
            for bad in ('//another.example/', '../escape', '#x" onclick="alert(1)', None):
                item["selection"] = bad
                config.write_text(json.dumps(topics))
                with self.subTest(selection=bad), self.assertRaises(ValueError):
                    write_topics(root, [tool], root)
            del item["selection"]
            item["record"] = "offices/dartmouth"
            config.write_text(json.dumps(topics))
            write_topics(root / "nested", [tool], root)
            self.assertIn('href="/example/records/offices/dartmouth/"', (root / "nested/topics/local/index.html").read_text())
            for invalid in ("../another-tool", "/another-tool", "offices//dartmouth", "offices/x?q=record"):
                item["record"] = invalid
                config.write_text(json.dumps(topics))
                with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                    write_topics(root, [tool], root)

    def test_scheduled_source_checks(self):
        self.assertEqual(source_check_time("23 10 * * *"), "Daily at 10:23 UTC")
        self.assertEqual(source_check_time("38 9 * * 3"), "Each Wednesday at 09:38 UTC")
        self.assertEqual(source_check_time("24 14 6 * *"), "Day 6 of each month at 14:24 UTC")
        self.assertEqual(source_check_time("31 9 5,20 * *"), "Days 5 and 20 of each month at 09:31 UTC")
        self.assertEqual(source_check_time("17 * * * *"), "Hourly at :17 UTC")
        self.assertEqual(source_check_time("29 */6 * * *"), "Daily at 00:29, 06:29, 12:29, 18:29 UTC")
        for unsupported in ("0 36 * * *", "9 8 5 * 3", "0 */0 * * *", "60 * * * *", "31 9 5,32 * *"):
            self.assertIsNone(source_check_time(unsupported))

    def test_retained_dataset_uses_section_directory_and_only_public_aliases(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "data").mkdir()
            source = root / "data/merged-datasets.json"
            records = [{"id": "old", "parent": "new", "title": "Old · New"}]
            entry = {"detail": "One edition.", "dataset": {"title": "Edition", "file": "data/all.json", "format": "JSON"}}
            source.write_text(json.dumps({"old": entry}))
            page = render_datasets("{{DATASET_ENTRIES}}", section_datasets(root, records))
            self.assertIn('href="/new/old/data/all.json"', page)
            self.assertIn('href="/new/old/"', page)
            with self.assertRaises(ValueError):
                section_datasets(root, [{"id": "old", "title": "Private"}])
            entry["dataset"]["file"] = "../private.json"
            source.write_text(json.dumps({"old": entry}))
            with self.assertRaises(ValueError):
                section_datasets(root, records)

    def test_multi_file_dataset_links_to_explanatory_download_section(self):
        tools = [{"id": "example", "url": "/example/", "title": "Example",
                  "data_info": {"detail": "A group of source files."},
                  "dataset": {"title": "Research snapshot", "section": "dataset"}}]
        page = render_datasets("{{DATASET_ENTRIES}}", tools)
        self.assertIn('href="/example/#dataset"', page)
        self.assertIn("Source files and download formats", page)
        self.assertNotIn("manifest.json", page)

    def test_sitemap_uses_public_routes_and_published_articles(self):
        tools = [
            {"access": "browser", "hosting": "project", "url": "/from-another-repo/",
             "result_directory": {"title": "Records", "path": "records/"},
             "use_cases": [{"title": "Ready example", "path": "common/"}]},
            {"access": "browser", "hosting": "project", "url": "/guide/", "project_sitemap": True},
            {"access": "browser", "hosting": "local", "url": "/shared/", "install_url": "https://github.com/example"},
            {"access": "install", "hosting": "external", "url": "https://github.com/example/install"},
            {"access": "browser", "hosting": "external", "url": "https://example.org/widget"},
        ]
        with tempfile.TemporaryDirectory() as temp:
            stage = Path(temp)
            for path in ["ask", "datasets", "directory", "topics/money", "field-notes", "field-notes/reading", "admin", "tools/example"]:
                (stage / path).mkdir(parents=True)
                (stage / path / "index.html").write_text("<!doctype html>")
            (stage / "field-notes/reading/index.html").write_text(
                '<head><meta content="2026-12-01T11:23:00-05:00" property="article:modified_time"></head>'
            )
            write_search_files(stage, tools)
            ns = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9"}
            index = ElementTree.parse(stage / "sitemap.xml")
            self.assertEqual([node.text for node in index.findall("s:sitemap/s:loc", ns)],
                             ["https://coolcode.ca/sitemap-pages.xml", "https://coolcode.ca/from-another-repo/sitemap.xml",
                              "https://coolcode.ca/guide/sitemap.xml"])
            sitemap = ElementTree.parse(stage / "sitemap-pages.xml")
            self.assertEqual(
                [el.text for el in sitemap.findall("s:url/s:loc", ns)],
                ["https://coolcode.ca" + path for path in
                 ["/", "/ask/", "/datasets/", "/directory/", "/field-notes/", "/field-notes/reading/", "/from-another-repo/", "/from-another-repo/common/", "/guide/", "/shared/", "/topics/money/"]],
            )
            self.assertEqual((stage / "robots.txt").read_text().splitlines(),
                             ["User-agent: *", "Allow: /", "Disallow: /crawl-study/excluded/",
                              "Sitemap: https://coolcode.ca/sitemap.xml"])
            dated_pages = {node.findtext("s:loc", namespaces=ns): node.findtext("s:lastmod", namespaces=ns)
                           for node in sitemap.findall("s:url[s:lastmod]", ns)}
            self.assertEqual(dated_pages, {
                "https://coolcode.ca/field-notes/reading/": "2026-12-01T11:23:00-05:00"
            })

    def test_collection_links_separate_tool_section_and_direct_download(self):
        tools = [{"id": "example", "url": "/example/", "title": "Example", "data_info": {"detail": "Published rates."},
                  "dataset": {"title": "Rate series", "file": "data/rates.csv", "format": "CSV", "section": "rates"}},
                 {"id": "calculator"}]
        page = render_datasets("{{DATASET_ENTRIES}}", tools)
        self.assertIn('href="/example/#rates"', page)
        self.assertIn('href="/example/data/rates.csv"', page)
        self.assertNotIn("calculator", page)

    def test_project_result_sitemap_rejects_other_origins_and_input_permutations(self):
        from audit_result_maps import result_urls
        prefix = "https://coolcode.ca/parks/places/"
        def document(child):
            return ('<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"><url><loc>'
                    + prefix + '</loc></url><url><loc>' + child + '</loc></url></urlset>')
        hostname = prefix + "www.wikipedia.org/"
        self.assertEqual(result_urls(document(hostname), prefix), [prefix, hostname])
        self.assertEqual(result_urls(document(prefix + "jasper/"), prefix), [prefix, prefix + "jasper/"])
        self.assertEqual(result_urls(document(prefix + "truncated--abcd/"), prefix), [prefix, prefix + "truncated--abcd/"])
        home = "https://coolcode.ca/parks/"
        with_home = document(prefix + "jasper/").replace("</urlset>", f"<url><loc>{home}</loc></url></urlset>")
        self.assertEqual(result_urls(with_home, prefix), [home, prefix, prefix + "jasper/"])
        with self.assertRaises(ValueError):
            result_urls(document(home), prefix)
        fee = home + "fees.html"
        with_fee = document(prefix + "jasper/").replace("</urlset>", f"<url><loc>{fee}</loc></url></urlset>")
        self.assertEqual(result_urls(with_fee, prefix, use_cases=["fees.html"]), sorted([prefix, prefix + "jasper/", fee]))
        for case in ([], ["other.html"], ["../fees.html"], ["https://example.org/fees.html"]):
            with self.subTest(case=case), self.assertRaises(ValueError):
                result_urls(with_fee, prefix, use_cases=case)
        with self.assertRaises(ValueError):
            result_urls(document(fee), prefix, use_cases=["fees.html"])
        for invalid in ("https://other.example/parks/", prefix + "?q=me", prefix + "../private/", prefix):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                result_urls(document(invalid), prefix)

        jurisdiction = "https://coolcode.ca/parks/jurisdictions/malta/"
        self.assertEqual(result_urls(document(jurisdiction), prefix, ["jurisdictions/"]), sorted([prefix, jurisdiction]))
        with self.assertRaisesRegex(ValueError, r"Verify jurisdictions/.*additional_paths"):
            result_urls(document(jurisdiction), prefix)
        landing = jurisdiction.removesuffix("malta/")
        with_landing = document(jurisdiction).replace("</urlset>", f"<url><loc>{landing}</loc></url></urlset>")
        self.assertEqual(result_urls(with_landing, prefix, ["jurisdictions/"]), sorted([prefix, jurisdiction, landing]))
        for paths, child in (([], jurisdiction), (["jurisdictions/"], jurisdiction + "?input=x"),
                             (["jurisdictions/"], jurisdiction.replace("/parks/", "/other/")),
                             (["jurisdictions/"], jurisdiction.replace("/malta/", "/../private/")),
                             (["jurisdictions/"], jurisdiction.replace("/malta/", "/")),
                             (["https://other.example/"], "https://other.example/malta/")):
            with self.subTest(paths=paths, child=child), self.assertRaises(ValueError):
                result_urls(document(child), prefix, paths)
