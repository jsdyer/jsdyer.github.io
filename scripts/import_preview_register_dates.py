"""Import the dated fields used by the V2 preview from a reviewed Regulator Watch checkout."""
import argparse
from collections import Counter
from datetime import date
from html import escape
import json
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]
FIELDS = {
    "tobique": ("Tobique", "licence expiry", "expiry_date"),
    "cga": ("Curaçao", "licence expiry", "expiry_date"),
    "ksa": ("Netherlands", "permission term end", "end_date"),
}

def saved_edition(path):
    """Link a committed source extract only when it matches the input bytes."""
    try:
        revision = subprocess.check_output(
            ["git", "log", "-1", "--format=%H", "--", path.name],
            cwd=path.parent, stderr=subprocess.DEVNULL, text=True).strip()
        blob = subprocess.check_output(["git", "show", f"{revision}:sources/{path.name}"],
                                      cwd=path.parent, stderr=subprocess.DEVNULL)
    except (OSError, subprocess.CalledProcessError):
        return None
    if revision and blob == path.read_bytes():
        return f"https://raw.githubusercontent.com/jsdyer/gamblingregulatorwatch/{revision}/sources/{path.name}"
    return None


def export(sources):
    result = {}
    for slug, (name, label, field) in FIELDS.items():
        path = sources / (slug + ".json")
        source = json.loads(path.read_text(encoding="utf-8"))
        dates = [date.fromisoformat(row[field]) for row in source["licences"] if row.get(field)]
        if not dates:
            raise ValueError(f"No {field} in {slug}")
        result[slug] = {"name": name, "field": label, "total": len(source["licences"]),
                        "years": dict(sorted(Counter(d.year for d in dates).items())),
                        "observed": source.get("observed_at") or source["checked_at"],
                        "source": source["register_url"]}
        version = source.get("source_versions", {}).get("licences", {})
        data = result[slug]
        data["original"] = version.get("url") or (
            "https://kansspelautoriteit.nl/api/gambling-providers" if slug == "ksa" else source["register_url"])
        if archive := saved_edition(path):
            data["archive"] = archive
        # Explain the right edge with a real example from the same saved edition.
        if slug == "ksa":
            last = max(dates).isoformat()
            row = next(r for r in source["licences"] if r.get(field) == last)
            data["lastExample"] = {key: row.get(key) for key in
                                   ("entity", "licence_id", "start_date", "end_date", "scope", "url")}
        if slug == "tobique":
            data["months"] = dict(sorted(Counter(d.isoformat()[:7] for d in dates).items()))
        if version.get("as_of"):
            result[slug]["edition"] = version["as_of"]
    return result


def tobique_year_split(record):
    """Render the saved expiry counts for readers before the register picker starts."""
    years = sorted((int(year), int(count)) for year, count in record["years"].items())
    with_dates = sum(count for _, count in years)
    rows = []
    for year, count in years:
        label = f"{count:,} " + ("entry" if count == 1 else "entries")
        rows.append(f'<li><span>{year}</span><meter aria-hidden="true" min="0" max="{with_dates}" '
                    f'value="{count}"></meter><strong>{label}</strong></li>')
    observed = date.fromisoformat(record["observed"]).isoformat()
    coverage = f'{with_dates:,} of {record["total"]:,} entries give an expiry date.'
    archive = ''
    if record.get("archive"):
        archive = f' <a href="{escape(record["archive"], quote=True)}">Saved register rows (JSON)</a>'
    return ('<ul>' + ''.join(rows) + '</ul><p>' + escape(coverage) +
            f' Register checked <time datetime="{observed}">{observed}</time>.{archive}</p>')


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sources", type=Path, help="Regulator Watch sources directory")
    output = ROOT / "data/v2-register-dates.json"
    data = export(parser.parse_args().sources)
    output.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
