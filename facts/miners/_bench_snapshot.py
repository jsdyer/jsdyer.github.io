"""Read a pinned tool edition and reproduce its reviewed facts and quiz choices."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
from urllib.request import urlopen


def generate(topic, repo, revision, path, digest, mine):
    parser = argparse.ArgumentParser(description=f"Reproduce {topic} findings")
    parser.add_argument("--checkout", type=Path, help=f"Local {repo} repository containing {revision}")
    parser.add_argument("--check", action="store_true", help="Compare without rewriting")
    args = parser.parse_args()
    url = f"https://raw.githubusercontent.com/jsdyer/{repo}/{revision}/{path}"
    if args.checkout:
        raw = subprocess.check_output(["git", "-C", args.checkout, "show", f"{revision}:{path}"])
    else:
        with urlopen(url, timeout=60) as response:
            raw = response.read()
    if hashlib.sha256(raw).hexdigest() != digest:
        raise ValueError(f"Review changed snapshot at {url}")
    rows = mine(raw)
    for row in rows:
        row["input"] = url
        # Keep the published ordering stable without always putting the answer first.
        row["options"].sort(key=lambda option: hashlib.sha256((row["id"] + option).encode()).digest())
        if len(row["fact"]) > 160 or len(set(row["options"])) != 4:
            raise ValueError(f"Review wording or choices for {row['id']}")
    target = Path(__file__).resolve().parents[1] / "data" / f"{topic}.json"
    text = json.dumps(rows, indent=2, ensure_ascii=False) + "\n"
    if args.check:
        if target.read_text(encoding="utf-8") != text:
            raise SystemExit(f"{target} differs from the pinned edition")
    else:
        target.write_text(text, encoding="utf-8")
    print(f"{len(rows)} findings in {target.name}")
