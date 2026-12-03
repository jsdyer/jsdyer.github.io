"""Freeze the starter name portraits. Other searches read Name Waves on demand."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
from urllib.request import urlopen

REV = '0af339326c9afc2403f10c0c0283da7871718984'
ROOT = Path(__file__).resolve().parents[2]
EXAMPLES = [('Jennifer', 'ontario', 'F'), ('Jeffrey', 'british-columbia', 'M'),
            ('Mary', 'nova-scotia', 'F'), ('Noah', 'canada', 'M')]


def extract(read):
    index = read('web/data/index.json')
    sources = [{k: v for k, v in s.items() if k != 'files'} for s in read('web/config.json')['sources']]
    examples = {}
    for label, area, sex in EXAMPLES:
        name = label.upper()
        shard = hashlib.sha1(name.encode()).hexdigest()[:2]  # Name Waves file partition
        path = f'web/data/names/{shard}.json'
        series = read(path)[name]
        if not any(type(row[1]) is int for row in series[area + '/' + sex]):
            raise ValueError(f'No comparable values for {name}')
        examples[name] = dict(label=label, area=area, sex=sex, path=path, series=series)
    return dict(revision=REV, checked=index['checked_at'][:10], coverage=index['coverage'],
                sources=sources, examples=examples)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--checkout', type=Path)
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()

    def read(path):
        if args.checkout:
            return json.loads(subprocess.check_output(['git', '-C', args.checkout, 'show', f'{REV}:{path}']))
        with urlopen(f'https://raw.githubusercontent.com/jsdyer/namewaves/{REV}/{path}', timeout=45) as response:
            return json.load(response)

    target = ROOT / 'facts/experiences/names.json'
    # One series per line keeps both diffs and the published page small.
    data = extract(read)
    output = json.dumps(data, ensure_ascii=False, separators=(',', ':')).replace(']],"', ']],\n"') + '\n'
    if args.check:
        if target.read_text(encoding='utf-8') != output:
            raise SystemExit('Regenerate the starter portraits and review the differences.')
    else:
        target.write_text(output, encoding='utf-8')
    print(f"{len(data['examples'])} Name Waves examples checked")


if __name__ == '__main__':
    main()
