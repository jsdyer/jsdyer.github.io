#!/usr/bin/env python3
"""Rebuild the Canadian K-root comparison table from the public capture file."""
from argparse import ArgumentParser
from datetime import datetime, timezone
from html import escape
import json
from pathlib import Path
from statistics import median

ROOT = Path(__file__).resolve().parents[1] / "packet-detour"
BEGIN = "<!-- capture rows -->"
END = "<!-- /capture rows -->"


def capture_table():
    script = (ROOT / "measurements.js").read_text()
    routes = json.loads(script.split(" = ", 1)[1].strip().removesuffix(";"))
    rows = []
    for route in sorted(routes, key=lambda item: item["timestamp"]):
        hops = route["hops"]
        endpoint = [r["rtt"] for r in hops[-1]["replies"] if r["from"] == route["destination"]]
        time = datetime.fromtimestamp(route["timestamp"], timezone.utc).strftime("%H:%M:%S")
        city, probe = escape(route["city"]), int(route["probe"])
        missing = sum(not hop["replies"] for hop in hops)
        result = f"{median(endpoint):.3f}" if endpoint else "No destination reply"
        rows.append(f'<tr><th scope="row"><a href="../?probe={probe}">{city}</a></th>'
                    f'<td>{time}</td><td>{len(hops)}</td><td>{missing}</td><td>{result}</td>'
                    f'<td><a href="{escape(route["source"], quote=True)}">Probe {probe}</a></td></tr>')
    return "\n".join(rows)


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    target = ROOT / "canadian-k-root-routes/index.html"
    html = target.read_text()
    before, separator, table = html.partition(BEGIN)
    old, closing, after = table.partition(END)
    if not separator or not closing:
        parser.exit(1, "Capture table boundaries are missing\n")
    result = before + BEGIN + "\n" + capture_table() + "\n" + END + after
    if args.check and html != result:
        parser.exit(1, "Regenerate the comparison with scripts/packet_detour_rows.py\n")
    if not args.check:
        target.write_text(result)
