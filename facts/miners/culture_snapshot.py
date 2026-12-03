"""Shared pinned-input and quiz helpers for the postal and municipal art editions."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import subprocess
from urllib.request import urlopen


def evidence(label, value, url=None):
    return dict(label=label, value=str(value), **({"url": url} if url else {}))


def card(key, title, fact, method, question, answer, alternatives, evidence):
    options = [str(x) for x in (answer, *alternatives)]
    options.sort(key=lambda choice: sha256((key + choice).encode()).digest())
    if len(fact) > 160 or len(set(options)) != 4:
        raise ValueError(key)
    return dict(id=key, title=title, fact=fact, method=method, question=question,
                answer=str(answer), options=options, evidence=evidence)


def run(topic, repo, revision, mine):
    parser = argparse.ArgumentParser()
    parser.add_argument("--checkout", help="Read the pinned revision from this local git repository")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()

    def read(path):
        url = f"https://raw.githubusercontent.com/jsdyer/{repo}/{revision}/{path}"
        if args.checkout:
            content = subprocess.check_output(["git", "-C", args.checkout, "show", f"{revision}:{path}"])
        else:
            with urlopen(url, timeout=60) as response:
                content = response.read()
        return json.loads(content), url

    rows = list(mine(read))
    dest = Path(__file__).resolve().parents[1] / "data" / (topic + ".json")
    text = json.dumps(rows, ensure_ascii=False, indent=2) + "\n"
    if args.check:
        if dest.read_text(encoding="utf-8") != text:
            raise SystemExit(f"Review differences in {dest}")
    else:
        dest.write_text(text, encoding="utf-8")
    print(f"{len(rows)} {topic} facts match {revision}")
