"""Render the two static result sections from the reviewed aggregate JSON."""
import argparse
from collections import Counter
from datetime import date
import json
from pathlib import Path

from import_snapshot import CATEGORIES

BASE = Path(__file__).resolve().parent


def time_cell(window):
    value = window['median_rtt_ms']
    return '—' if value is None else f'{value:.3f}'


def render(snapshot, page):
    summary_rows, group_rows, coverage, highlights = [], [], [], []
    counts = Counter()
    for window in snapshot['windows']:
        day = date.fromisoformat(window['day']).isoformat()
        timing = time_cell(window) + ' ms' if window['median_rtt_ms'] is not None else 'No timed replies'
        highlights.append(f'<a href="?day={day}#outside"><time datetime="{day}">{day}</time>'
                          f'<strong>{timing}</strong>{window["timed_destinations"]} of {window["traces"]} traces timed</a>')
        summary_rows.append(f'<tr><th scope="row">{day}</th><td>{window["eligible_probes"]}</td><td>{window["probes"]}</td>'
                            f'<td>{window["traces"]}</td><td>{window["timed_destinations"]}</td><td>{time_cell(window)}</td></tr>')
        hops = window['hops']
        coverage.append(f'<li>On {day}, {hops["mapped"]} listed hops mapped to one ASN, {hops["silent"]} had no ordinary reply address and '
                        f'{hops["unresolved"]} had replies without one identifiable origin.</li>')
        for row in window['groups']:
            asn, code = row['outside_asn'], row['evidence']
            if asn is not None:
                counts[int(asn)] += row['traces']
            name = 'Unidentified' if asn is None else f'AS{int(asn)}'
            group_rows.append(f'<tr data-day="{day}" data-network="{asn or "unknown"}" data-evidence="{code}" data-traces="{row["traces"]}">'
                              f'<th scope="row">{day}</th><td>{name}</td><td>{CATEGORIES[code]}</td><td>{row["traces"]}</td>'
                              f'<td>{row["probes"]}</td><td>{row["timed_destinations"]}</td><td>{time_cell(row)}</td></tr>')
    summary = ['<div class="windows">', *highlights, '</div>',
               '<details><summary>Probe counts and network breakdown</summary>',
               '<div class="table-scroll" role="region" aria-label="Daily comparison" tabindex="0"><table>',
               '<caption>Probe participation and K-root round-trip time by date</caption>',
               '<thead><tr><th scope="col">Date (UTC)</th><th scope="col">Eligible probes</th><th scope="col">Probes with traces</th><th scope="col">Traces</th><th scope="col">Traces with timed destination replies</th><th scope="col">Median destination RTT (ms)</th></tr></thead>',
               '<tbody>', *summary_rows, '</tbody></table></div>']
    if counts:
        asn = counts.most_common(1)[0][0]
        summary.append(f'<h3>How often was AS{asn} the first identifiable outside network?</h3>')
        for window in snapshot['windows']:
            day = date.fromisoformat(window['day']).isoformat()
            selected = [row for row in window['groups'] if row['outside_asn'] == asn]
            count = sum(row['traces'] for row in selected)
            adjacent = sum(row['traces'] for row in selected if row['evidence'] == 'adjacent')
            summary.append(f'<p>On {day}, AS{asn} appeared first outside AS14593 in {count} of {window["traces"]} traces. '
                           f'An AS14593 reply appeared at the preceding hop in {adjacent} of those traces. '
                           f'<a href="?day={day}&amp;network={asn}#outside">Inspect the {day} groups</a>.</p>')
    summary.extend(['<details><summary>How many hops could be identified?</summary><ul>', *coverage, '</ul></details>'])
    summary.append('</details>')
    for label, rows in [('summary', summary), ('group', group_rows)]:
        opening, closing = f'<!-- {label} results -->', f'<!-- /{label} results -->'
        if page.count(opening) != 1 or page.count(closing) != 1:
            raise ValueError(f'Expected one {label} results section')
        before, old = page.split(opening)
        _, after = old.split(closing)
        page = before + opening + '\n' + '\n'.join(rows) + '\n' + closing + after
    return page


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    page_path = BASE / 'index.html'
    page = page_path.read_text()
    updated = render(json.loads((BASE / 'sample.json').read_text()), page)
    if args.check:
        if page != updated:
            parser.exit(1, 'Starlink article is out of sync with sample.json\n')
    else:
        page_path.write_text(updated)


if __name__ == '__main__':
    main()
