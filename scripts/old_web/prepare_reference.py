"""Offline import for the three small old-web reference tables. See docs/old-web-reference.md."""
import argparse
from collections import defaultdict
from datetime import date
import json
from pathlib import Path
import re
from statistics import median
from zipfile import ZipFile

MODLAND = 'https://modland.com/allmods.zip'
CITIES = 'https://www.oocities.org/'
UCD = 'https://www.unicode.org/Public/17.0.0/ucd/'
DISK_BYTES = (2880 - 1 - 18 - 14) * 512


def formats(archive):
    counts = defaultdict(list)
    with ZipFile(archive) as z:
        # Read the index in place. Discard paths beyond the format folder.
        if z.getinfo('allmods.txt').file_size > 100_000_000:
            raise ValueError('Check the updated Modland file list before importing')
        with z.open('allmods.txt') as fp:
            for line in fp:
                size, _, path = line.partition(b'\t')
                name, sep, _ = path.partition(b'/')
                if (not size.isdigit() or not sep or not int(size)
                        or not re.fullmatch(rb"[A-Za-z0-9][A-Za-z0-9 ._()!'-]{0,99}", name)):
                    raise ValueError('Review unexpected format or file size in the index')
                counts[name.decode('ascii')].append(int(size))
    if not counts:
        raise ValueError('Empty Modland index')
    return [dict(name=k, count=len(s), bytes=sum(s), median=median(s),
                 min=min(s), max=max(s), fit=sum(x <= DISK_BYTES for x in s))
            for k, s in sorted(counts.items(), key=lambda item: (-len(item[1]), item[0]))]


# Short search tags based on the category list at the top of the OoCities page.
# Additional labels from the lower directory retain an empty theme.
THEMES = {
    'Area51': 'Science fiction and fantasy',
    'Athens': 'Books, philosophy and learning',
    'Augusta': 'Golf',
    'Baja': 'Adventure trips and off-roading',
    'BourbonStreet': 'New Orleans, jazz and Southern culture',
    'CapeCanaveral': 'Aviation, engineering, science and math',
    'CapitolHill': 'Politics and public affairs',
    'CollegePark': 'Campus life',
    'Colosseum': 'Sports and athletics',
    'EnchantedForest': 'Kids’ interests',
    'Eureka': '', 'FashionAvenue': '', 'Heartland': '',
    'Hollywood': 'Movies and performers',
    'HotSprings': '', 'MadisonAvenue': '',
    'MotorCity': 'Cars and motorsport',
    'NapaValley': 'Wine',
    'Nashville': 'Country music',
    'Paris': '', 'Pentagon': '',
    'Petsburgh': 'Pets',
    'PicketFence': '',
    'Pipeline': 'Action sports',
    'RainForest': 'Nature conservation',
    'ResearchTriangle': 'Technology research',
    'RodeoDrive': '',
    'SiliconValley': 'Computers, hardware and programming',
    'SoHo': 'Writing and visual art',
    'SouthBeach': '',
    'SunsetStrip': 'Rock, blues and punk music',
    'TelevisionCity': 'TV',
    'TheTropics': '',
    'TimesSquare': 'Video games and computer games',
    'Tokyo': 'East Asia',
    'Vienna': 'Classical music, ballet and opera',
    'WallStreet': '', 'Wellesley': '', 'WestHollywood': '',
    'Yosemite': 'Hiking, climbing and outdoor recreation',
}

# The lower table omits the TimesSquare root. Only take the reviewed group
# names also listed at /timessquare/. Never infer a group from arbitrary folders.
GAMES = """Adventure Alley Arcade Arena Avatar Battlefield Bridge Bunker Castle
Cauldron Cave Cavern Chamber Chaos Chasm Corner Corridor Dome Dragon Dungeon
Fortress Frontier Galaxy Hangar Hero Labyrinth Lair Maze Metro Portal Quest
Realm Ring Stadium Tower Zone""".split()


def neighbourhoods(home, games):
    groups = {}
    for block in re.findall(r'class="geo-row">(.*?)</div>', home, re.S):
        root = re.search(r'class="geo-root">\s*<a href="/([a-z0-9]+)">', block)
        if not root:
            raise ValueError('Review GeoCities table markup')
        slug = root[1]
        labels = {}
        for parent, path, label in re.findall(r'href="/([a-z0-9]+)/([^"]+)">([^<]+)</a>', block):
            if parent != slug or label.lower() != path or not re.fullmatch('[A-Za-z]+', label):
                raise ValueError('Review unexpected subgroup path')
            labels[path] = label
        if slug in groups or not labels:
            raise ValueError('Duplicate or empty neighbourhood')
        groups[slug] = list(labels.values())
    if not re.search(r'oocities\.com/timessquare/', home) or 'timessquare' in groups:
        raise ValueError('Review TimesSquare navigation')
    folders = set(re.findall(r'href="([A-Z][a-z]+)/"', games))
    if not set(GAMES) <= folders:
        raise ValueError('Review TimesSquare group names')
    groups['timessquare'] = GAMES
    if set(groups) != {n.lower() for n in THEMES}:
        raise ValueError('Review changed neighbourhood list')
    return [dict(name=name, slug=name.lower(), theme=tag, groups=groups[name.lower()])
            for name, tag in THEMES.items()]


def emoji(mappings, codepoints):
    names = {line.split(';', 2)[0]: line.split(';', 2)[1]
             for line in codepoints.splitlines() if line.strip()}
    rows, seen = [], set()
    for raw in mappings.splitlines():
        line = raw.partition('#')[0].strip()
        if not line:
            continue
        code, docomo, kddi, softbank = line.split(';')
        codes = (docomo, kddi, softbank)
        if (code in seen or not any(codes)
                or any(v and not re.fullmatch('[A-F0-9]{4}', v) for v in codes)):
            raise ValueError('Check code sequence and Shift-JIS mappings')
        seen.add(code)
        parts = code.split()
        if not parts or any(names[k].startswith('<') for k in parts):
            raise ValueError('Check Unicode character names')
        rows.append(dict(code=code, name=' + '.join(names[k] for k in parts),
                         glyph=''.join(chr(int(k, 16)) for k in parts),
                         docomo=docomo, kddi=kddi, softbank=softbank))
    if not rows:
        raise ValueError('Empty EmojiSources table')
    return rows


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('inputs', type=Path)
    ap.add_argument('output', type=Path, help='Parent of data/ and Unicode-LICENSE.txt')
    ap.add_argument('--as-of', type=date.fromisoformat, required=True)
    args = ap.parse_args()

    def read(filename):
        return (args.inputs / filename).read_text(encoding='utf-8')

    mapping, notice = read('emoji'), read('cp')
    if not mapping.startswith('# EmojiSources-17.0.0.txt') or not notice.startswith('UNICODE LICENSE V3'):
        raise ValueError('Review the Unicode edition and notice before proceeding')
    tables = {
        'modules': dict(source=MODLAND, diskBytes=DISK_BYTES, rows=formats(args.inputs / 'modfiles.zip')),
        'neighbourhoods': dict(source=CITIES, supplement=CITIES + 'timessquare/',
                              rows=neighbourhoods(read('neigh'), read('geo'))),
        'emoji': dict(source=UCD + 'EmojiSources.txt', namesSource=UCD + 'UnicodeData.txt',
                      license='Unicode-LICENSE.txt', version='17.0.0', rows=emoji(mapping, read('ucd'))),
    }
    dest = args.output / 'data'
    dest.mkdir(parents=True, exist_ok=True)
    (args.output / 'Unicode-LICENSE.txt').write_text(notice, encoding='utf-8')
    for key, table in tables.items():
        data = dict(asOf=args.as_of.isoformat(), **table)
        text = json.dumps(data, ensure_ascii=False, separators=(',', ':')) + '\n'
        (dest / f'{key}.json').write_text(text, encoding='utf-8')
        print(key, len(data['rows']))


if __name__ == '__main__':
    main()
