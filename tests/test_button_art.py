"""The published preview needs no image library or runtime badge service."""
import importlib.util
import json
import re
from html.parser import HTMLParser
from pathlib import Path
import struct
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
BOARD = ROOT / 'v2/link'


class Gallery(HTMLParser):
    def __init__(self):
        super().__init__()
        self.targets = {}
        self.files = set()
        self.thumbnails = set()
        self.animated = set()
        self.retina = set()

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == 'a' and 'download' in attrs and attrs.get('href'):
            name = attrs['href']
            if 'data-target' in attrs:
                self.targets[Path(name).stem] = attrs['data-target']
            self.files.add(name)
            if 'data-gif' in attrs:
                self.animated.add(name.replace('.png', '.gif'))
        if tag == 'img' and attrs.get('src'):
            self.retina.add(attrs.get('srcset', ''))
            self.thumbnails.add((attrs['src'], attrs['width'], attrs['height']))


class ButtonArtTests(unittest.TestCase):
    def test_destinations_and_homepage_shortcuts(self):
        gallery = Gallery()
        gallery.feed((BOARD / 'index.html').read_text())
        tools = {t['id']: t['url'] for t in json.loads((ROOT / 'data/tools.json').read_text())
                 if t['access'] == 'browser'}
        for entry in json.loads((ROOT / 'data/unlisted-tools.json').read_text()):
            if entry.get('parent') in tools:
                tools[entry['id']] = tools[entry['parent']] + entry['id'] + '/'
        root = 'https://coolcode.ca'
        self.assertEqual(gallery.targets['harbour'], root + '/lightkeeper/play/')
        self.assertEqual(gallery.targets['canada'], root + '/')
        custom = tools.keys() & gallery.targets.keys()
        self.assertGreaterEqual(len(custom), 30)
        for slug in custom:
            self.assertEqual(gallery.targets[slug], root + tools[slug])
        allowed = {'/', '/facts/', '/lightkeeper/play/', *tools.values()}
        for target in gallery.targets.values():
            self.assertIn(target, {root + path for path in allowed})
        home = (ROOT / 'templates/home-v2.html').read_text()
        shortcuts = re.findall(r'href="/link/#button-([a-z0-9-]+)"', home)
        self.assertTrue(shortcuts)
        self.assertFalse(set(shortcuts) - gallery.targets.keys())

    def test_static_downloads_and_dimensions(self):
        gallery = Gallery()
        markup = (BOARD / 'index.html').read_text()
        gallery.feed(markup)
        self.assertIn('noindex,nofollow,noarchive', markup)
        png = {'buttons/' + f.name for f in (BOARD / 'buttons').glob('*.png')}
        gif = {'buttons/' + f.name for f in (BOARD / 'buttons').glob('*.gif')}
        regular = {p for p in png if '@2x' not in p}
        self.assertGreaterEqual(len(regular), 54)
        self.assertGreaterEqual(len(gif), 25)
        self.assertEqual(png - regular, {p.replace('.png', '@2x.png') for p in regular})
        self.assertEqual(gallery.retina, {p + ' 2x' for p in png - regular})
        self.assertEqual(gallery.files, png | gif)
        self.assertEqual(gallery.animated, gif)
        self.assertEqual(gallery.thumbnails, {(p, '88', '31') for p in regular})
        for name in png:
            data = (BOARD / name).read_bytes()
            self.assertTrue(data.startswith(b'\x89PNG\r\n\x1a\n'))
            size = (176, 62) if '@2x' in name else (88, 31)
            self.assertEqual(struct.unpack('>II', data[16:24]), size)
        for name in gif:
            self.assertIn(name.replace('.gif', '.png'), png)
            data = (BOARD / name).read_bytes()
            self.assertTrue(data.startswith(b'GIF89a'))
            self.assertEqual(struct.unpack('<HH', data[6:10]), (88,31))
            self.assertIn(b'NETSCAPE2.0', data)

    @unittest.skipUnless(importlib.util.find_spec('PIL'), 'Optional Pillow artwork comparison')
    def test_animation_matches_still_and_timing(self):
        # Decoding the exported files works without the artist's fonts or Inkscape.
        sys.path.insert(0, str(ROOT / 'scripts'))
        from button_art import TIMINGS, register
        register()
        from PIL import Image, ImageChops, ImageSequence, ImageStat

        folder = BOARD / 'buttons'
        self.assertEqual(set(TIMINGS), {p.stem for p in folder.glob('*.png') if '@' not in p.name})
        for name, durations in TIMINGS.items():
            if not durations:
                continue
            with Image.open(folder / (name + '.png')) as png, Image.open(folder / (name + '.gif')) as gif:
                self.assertEqual(gif.info['loop'], 0)
                self.assertEqual(gif.n_frames, len(durations), name)
                # The GIF has a limited palette. Its first frame should still
                # read like the matching PNG when visitors pause the animation.
                diff = ImageChops.difference(png.convert('RGB'), gif.convert('RGB'))
                self.assertLess(max(ImageStat.Stat(diff).mean), 5, name)
                frames = set()
                for i, frame in enumerate(ImageSequence.Iterator(gif)):
                    self.assertEqual(frame.info['duration'], durations[i])
                    frames.add(frame.convert('RGB').tobytes())
                self.assertGreater(len(frames), 1, name)
