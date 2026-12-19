import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import build
import visual_gallery as gallery
import interactive_canada as play
import preview_shelves


class GalleryTests(unittest.TestCase):
    def test_compact_homepage_picks_can_appear_without_full_notices(self):
        # The three initial choices bypass the filter for the rest of the rotation.
        assets = {}

        def save(name, data):
            assets[name] = data
            return name

        preview_shelves.gallery_picks(ROOT, save)
        picks = json.loads(assets['gallery-picks.json'])
        data = json.loads((ROOT / 'data/visual-gallery.json').read_text())
        ids = {card['href']: card['id'] for card in data['cards']}
        keys = [ids[pick['href']] for pick in picks]
        self.assertEqual(keys[:3], data['featured'])
        self.assertFalse(set(keys).intersection(gallery.FULL_NOTICES))

    def test_a_guide_cannot_claim_another_tools_picture(self):
        tools = [{"access": "browser", "id": "desk", "url": "/desk/",
                  "use_cases": [{"path": "archive/"}]}]
        task = {"tool": "desk", "preview": "record"}
        topics = {"read": {"tasks": [task]}}
        cards = {"record": {"href": "/desk/archive/?date=1995#song"}}
        self.assertEqual(gallery.guided_examples(topics, cards, tools), {"record": "/topics/read/#try-record"})
        for url in ("/other/", "/desk/unregistered/", "//example.com/desk/", "https://example.com/desk/"):
            with self.subTest(url=url), self.assertRaises(ValueError):
                gallery.guided_examples(topics, {"record": {"href": url}}, tools)
        with self.assertRaises(ValueError):
            gallery.guided_examples(topics, {}, tools)
        topics["read"]["tasks"].append(task)
        with self.assertRaises(ValueError):
            gallery.guided_examples(topics, cards, tools)

    def test_playable_collection(self):
        tools = json.loads((ROOT/'data/tools.json').read_text())
        gallery_data = json.loads((ROOT/'data/visual-gallery.json').read_text())
        with tempfile.TemporaryDirectory() as tmp:
            stage = Path(tmp)
            shutil.copytree(ROOT/'assets/visual-data-tools', stage/'assets/visual-data-tools')
            play.build(stage, ROOT, tools)
            html = (stage/play.ROUTE.strip('/')/'index.html').read_text()
            self.assertNotIn('/v2/', html)
            self.assertNotIn('{{', html)
            self.assertIn('id="pb-ports"', html)
            cards = {item['href']:item for item in gallery_data['cards']}
            items = json.loads(html.split('application/ld+json">')[1].split('</script>')[0])['mainEntity']
            expected = [f'{play.ORIGIN}/{tool}/#play' for _, tool, *_ in play.PLAYS]
            self.assertEqual(items['numberOfItems'], len(expected))
            self.assertEqual([row['url'] for row in items['itemListElement']], expected)
            panels = play.panels()
            for related in ('skyarchive', 'nightfinder'):
                link = f'href="{play.ORIGIN}/{related}/"'
                self.assertIn(link, html)
                self.assertIn(link, panels)
            lesson = '/anycastcompass/?example=manitoba#map-panel'
            self.assertIn(play.ORIGIN+lesson, html)
            self.assertIn(play.ORIGIN+lesson, panels)
            self.assertEqual(cards[lesson]['image'], 'play-manitoba.webp')
            self.assertTrue({'imaging', 'timing'} <= {key for key, _ in play.METHODS})
            for credit in play.OBSERVATION_CREDITS.values():
                self.assertIn(credit, html)
                self.assertIn(credit, panels)
            for key, _ in play.METHODS:
                href = f'/planetpapers/?method={key}#play'
                self.assertIn(play.ORIGIN+href, html)
                self.assertIn(play.ORIGIN+href, panels)
                self.assertEqual(cards[href]['image'], f'play-{key}.webp')
            for slug, tool, *_ in play.ASTRONOMY:
                self.assertIn(play.SOURCES[tool][1], html)
                self.assertIn(play.SOURCES[tool][1], panels)
            self.assertTrue(any('play-'+row[0] in gallery_data['featured'] for row in play.ASTRONOMY))
            for slug, tool, *rest in play.PLAYS:
                href = f'/{tool}/#play'
                self.assertIn(f'href="{href}"', html)
                self.assertIn(f'data-play="/{tool}/?embed=1#play"', panels)
                self.assertEqual(cards[href]['image'], f'play-{slug}.webp')
            build.write_search_files(stage, tools)
            self.assertIn(play.ORIGIN+play.ROUTE, (stage/'sitemap-pages.xml').read_text())

    def test_public_collection(self):
        tools = json.loads((ROOT/'data/tools.json').read_text())
        with tempfile.TemporaryDirectory() as tmp:
            stage = Path(tmp)
            for path in ('topics/visual-data-tools', 'assets/visual-data-tools'):
                shutil.copytree(ROOT/path, stage/path)
            build.write_topics(stage, tools, ROOT)
            self.assertIn(gallery.ROUTE, (stage/'topics/index.html').read_text())
            info = gallery.build(stage, ROOT, tools)
            build.write_search_files(stage, tools, info)
            html = (stage/gallery.ROUTE.strip('/')/'index.html').read_text()
            self.assertNotIn('{{', html)
            topics = json.loads((ROOT/'data/topics.json').read_text())
            cards = {r["id"]: r for r in json.loads((ROOT/'data/visual-gallery.json').read_text())["cards"]}
            guides = gallery.guided_examples(topics, cards, tools)
            self.assertGreaterEqual(len(guides), 25)
            self.assertEqual(html.count('class="guide-link"'), len(guides))
            for key, url in guides.items():
                path, anchor = url.split("#")
                task = (stage / path.strip('/') / 'index.html').read_text().split(f'id="{anchor}"', 1)[1].split("</section>", 1)[0]
                self.assertIn(f'href="{url}"', html)
                self.assertIn(gallery.topic_preview(cards[key]), task)
                if key in gallery.PREVIEW_CREDITS:
                    self.assertIn(gallery.PREVIEW_CREDITS[key], html)
                    self.assertIn(gallery.PREVIEW_CREDITS[key], task)
            schema = json.loads(html.split('application/ld+json">')[1].split('</script>')[0])
            for credit in play.OBSERVATION_CREDITS.values():
                self.assertIn(credit, html)
            self.assertIn('https://creativecommons.org/licenses/by/4.0/', html)
            self.assertIn('https://www.eso.org/public/images/eso1821a/', html)
            self.assertIn('https://arxiv.org/pdf/1109.1561#page=48', html)
            listing = schema['mainEntity']
            items = listing['itemListElement']
            self.assertEqual(len(items), listing['numberOfItems'])
            self.assertEqual(len(items), html.count('class="instrument"'))
            self.assertEqual([i['item']['image'] for i in items], info['images'])
            torix = gallery.ORIGIN+'/ix-ledger/?exchange=24&from=2018-11-01&to=2026-12-01&half=1#ratios'
            self.assertIn((torix, gallery.ORIGIN+'/assets/visual-data-tools/torix-ratios.webp'),
                          [(i['item']['url'], i['item']['image']) for i in items])
            ns = dict(s='http://www.sitemaps.org/schemas/sitemap/0.9',
                      i='http://www.google.com/schemas/sitemap-image/1.1')
            tree = ET.parse(stage/'sitemap-pages.xml')
            pages = {e.findtext('s:loc', namespaces=ns):e for e in tree.findall('s:url', ns)}
            self.assertIn(gallery.ORIGIN+'/topics/', pages)
            self.assertTrue(any(i['item']['url'].startswith(gallery.ORIGIN+'/connections/network-replies/') for i in items))
            page = pages[schema['url']]
            self.assertEqual(page.findtext('s:lastmod', namespaces=ns), schema['dateModified'])
            self.assertEqual([e.text for e in page.findall('i:image/i:loc', ns)], info['images'])
            self.assertTrue(set(info['images']).isdisjoint(pages))
            with self.assertRaises(ValueError):
                gallery.build(stage, ROOT, [])
