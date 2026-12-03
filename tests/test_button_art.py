"""The published preview needs no image library or runtime badge service."""
import importlib.util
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
        self.files = set()
        self.thumbnails = set()
        self.animated = set()

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == 'a' and 'download' in attrs and attrs.get('href'):
            name = attrs['href']
            self.files.add(name)
            if 'data-gif' in attrs:
                self.animated.add(name.replace('.png', '.gif'))
        if tag == 'img' and attrs.get('src'):
            self.thumbnails.add((attrs['src'], attrs['width'], attrs['height']))


class ButtonArtTests(unittest.TestCase):
    def test_static_downloads_and_dimensions(self):
        gallery = Gallery()
        markup = (BOARD / 'index.html').read_text()
        gallery.feed(markup)
        self.assertIn('noindex,nofollow,noarchive', markup)
        png = {'buttons/' + f.name for f in (BOARD / 'buttons').glob('*.png')}
        gif = {'buttons/' + f.name for f in (BOARD / 'buttons').glob('*.gif')}
        self.assertGreaterEqual(len(png), 7)
        self.assertTrue(gif)
        self.assertEqual(gallery.files, png | gif)
        self.assertEqual(gallery.animated, gif)
        self.assertEqual(gallery.thumbnails, {(p, '88', '31') for p in png})
        for name in png:
            data = (BOARD / name).read_bytes()
            self.assertTrue(data.startswith(b'\x89PNG\r\n\x1a\n'))
            self.assertEqual(struct.unpack('>II', data[16:24]), (88,31))
        for name in gif:
            self.assertIn(name.replace('.gif', '.png'), png)
            data = (BOARD / name).read_bytes()
            self.assertTrue(data.startswith(b'GIF89a'))
            self.assertEqual(struct.unpack('<HH', data[6:10]), (88,31))
            self.assertIn(b'NETSCAPE2.0', data)

    @unittest.skipUnless(importlib.util.find_spec('PIL'), 'Optional Pillow artwork comparison')
    def test_saved_pixels_match_the_drawings(self):
        sys.path.insert(0, str(ROOT / 'scripts'))
        from button_art import BUTTONS, draw
        from PIL import Image, ImageSequence

        for name, _, durations in BUTTONS:
            with Image.open(BOARD / 'buttons' / (name + '.png')) as png:
                self.assertEqual(png.convert('RGB').tobytes(), draw(name).tobytes(), name)
            if durations:
                with Image.open(BOARD / 'buttons' / (name + '.gif')) as gif:
                    self.assertEqual(gif.info['loop'], 0)
                    self.assertEqual(gif.n_frames, len(durations))
                    for i, frame in enumerate(ImageSequence.Iterator(gif)):
                        self.assertEqual(frame.info['duration'], durations[i])
                        self.assertEqual(frame.convert('RGB').tobytes(), draw(name,i).tobytes(), name)
