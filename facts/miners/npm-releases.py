"""Compare published npm versions and direct dependencies."""
import json
from _bench_snapshot import generate
from _record_cards import collection


def mine(raw):
    packages = {r['pkg']['name']: r['pkg']['versions'] for r in json.loads(raw)['packages']}
    cards, add = collection('npm-releases', 'JavaScript package releases', 'npm registry',
                            'https://registry.npmjs.org/vue', 'Registry snapshot · December 2, 2026')
    totals = {k: sum((v.get('publishedAt') or '').startswith('2016-') for v in packages[k]) for k in ('vue','preact')}
    assert totals == dict(vue=72, preact=86)
    add('race', 'packagepulse/#year=2016', 'Which package published more often?',
        'The npm histories show 86 Preact versions published in 2016 and 72 Vue versions, a difference of 14.',
        'Count dated versions by UTC publication year, including prereleases. Version counts alone say little about adoption.',
        'Which of these packages had more versions published in 2016?', 'Preact',
        ['Vue', 'They tied', 'Neither published a version'], [('Preact', 86), ('Vue', 72)])
    cards[-1]['evidence'][0]['url'] = 'https://registry.npmjs.org/preact'
    versions = {v['version']: v for v in packages['vue']}
    deps = [versions[v]['dependencies'] for v in ('2.0.0','3.0.0')]
    assert not deps[0] and sorted(deps[1]) == ['@vue/compiler-dom','@vue/runtime-dom','@vue/shared']
    add('vue', 'packagepulse/#package=vue&from=2.0.0&to=3.0.0', 'What changed inside Vue?',
        'Vue 2.0.0 listed no direct runtime dependencies on npm. Vue 3.0.0 listed three, all published under @vue.',
        'Compare the dependencies field for those exact releases. Development dependencies and packages pulled in indirectly fall outside this count.',
        'How many direct runtime dependencies did Vue 3.0.0 list?', 3, ['0','1','12'],
        [('Vue 2.0.0', 'None listed'), ('Vue 3.0.0', ', '.join(sorted(deps[1])))])
    return cards


if __name__ == "__main__":
    generate("npm-releases", "packagepulse", "2976b4df35c0692df38ec15045b1e22a7dbf5f9b",
             "web/data/defaults.json", "491a4e3d072be25c3b82b682d8b546b17fd0af5335902d1d397071c54e01aabb", mine)
