"""Render a dated, offline homepage comparison from the FraudPulse CAFC edition."""
import json
from html import escape
from urllib.parse import urlencode


def feature(root):
    data = json.loads((root / 'data/fraud-feature.json').read_text())
    edition = data['edition']
    if edition['id'] != '2025' or edition['sourceId'] != data['source']['id']:
        raise ValueError('Review the homepage fraud story when changing the edition')
    views = []
    for metric, label in [('loss', 'Reported losses'), ('reports', 'Reports')]:
        rows = sorted((r for r in edition['categories'] if r[metric] is not None),
                      key=lambda r: -r[metric])[:5]
        if [r['reportRank' if metric == 'reports' else 'lossRank'] for r in rows] != list(range(1, 6)):
            raise ValueError('Check CAFC ranks against the published table')
        maximum = rows[0][metric]
        query = urlencode(dict(view='summaries', summaryEdition=edition['id'], summaryMetric=metric))
        url = '/fraudpulse/?' + escape(query)
        bars = []
        for row in rows:
            value = row[metric]
            text = f'${value/1e6:g}M' if metric == 'loss' else f'{value:,}'
            bars.append(f'<li><span>{escape(row["label"])}</span><b>{text}</b>'
                        f'<i aria-hidden="true" style="width:{100*value/maximum:.3f}%"></i></li>')
        views.append(f'<div data-fraud-view="{metric}"><h3>{label} in Canada · 2025</h3>'
                     f'<ol>{"".join(bars)}</ol><a href="{url}">See the full {label.lower()} table →</a></div>')
    first, second = [max(edition['categories'], key=lambda r: r[m] or 0) for m in ('reports','loss')]
    return f'''<section class="fraud-story" data-no-print aria-labelledby="fraud-heading"><div class="fraud-columns">
<div><p class="category">Explore FraudPulse Canada · 2025</p>
<h2 id="fraud-heading">Which scams cost Canadians the most?</h2>
<p>{escape(first["label"])} led the Canadian Anti-Fraud Centre list with {first["reports"]:,} reports.
Investment fraud led in reported losses at about ${second["loss"]/1e6:g} million.
Compare the five most reported scams with the five highest losses.</p>
<p><a href="/fraudpulse/?view=summaries&amp;summaryEdition=2026-h1">January–June 2026 losses</a> ·
<a href="/fraudpulse/">Explore reports by province</a></p>
<small><a href="{escape(data["source"]["url"])}">Canadian Anti-Fraud Centre, 2025 top ten</a>.
Each chart shows the top five published categories. Losses are rounded Canadian dollars.
A missing category may rank lower or have no published figure.</small></div>
<div class="fraud-chart"><div hidden data-fraud-switch role="group" aria-label="Rank fraud categories by">
<button type="button" data-rank="loss" aria-pressed="true">Dollars lost</button>
<button type="button" data-rank="reports" aria-pressed="false">Reports</button></div>
<div aria-live="polite">{"".join(views)}</div></div></div></section>'''


if __name__ == '__main__':
    import argparse
    from pathlib import Path
    parser = argparse.ArgumentParser()
    parser.add_argument('directory', type=Path, help='Reviewed FraudPulse web/data directory')
    folder = parser.parse_args().directory
    edition = next(x for x in json.loads((folder / 'summaries.json').read_text())['editions'] if x['id']=='2025')
    source = next(x for x in json.loads((folder / 'manifest.json').read_text())['sources'] if x['id']==edition['sourceId'])
    target = Path(__file__).resolve().parents[1] / 'data/fraud-feature.json'
    target.write_text(json.dumps(dict(edition=edition,source=source),ensure_ascii=False,indent=2)+'\n')
