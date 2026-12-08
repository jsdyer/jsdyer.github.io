"""Build the homepage game, fact cards, question prompts and quiz from one reviewed edition."""

import argparse, json, subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
EDITION = "data-drawer-2026-12-08.json"
REV = "0a97125318d1d4d8437474b459e67d7aed28543b"
INPUT = ROOT / "facts/inputs" / EDITION
ASSETS = {
    "web/endings.json": INPUT,
    "web/ending.mjs": ROOT / "v2/assets/drawer-ending.js",
    "web/ending.css": ROOT / "v2/assets/drawer-ending.css",
}


def render(games):
    rows = []
    for i, r in enumerate(games):
        vals = {year: value for year, value, _ in r["samples"]}

        def shown(v):
            return f"{v/r['scale']:,.1f}".removesuffix(".0") + (
                "%" if r["unit"] == "%" else ""
            )

        if shown(vals[r["end"]]) != r["answer"] or any(
            shown(vals[r[y]]) not in r["fact"] for y in ("cut", "end")
        ):
            raise ValueError(r["slug"])
        unit = r["unit"]
        question = r["question"]
        # Put units on the choices, so a number is meaningful on its own.
        suffix = "" if unit in ("%", "sunspot number") else " " + unit
        if len(question) > 145:
            raise ValueError(question)

        def original(value):
            raw = f"{value:,}".removesuffix(".0")
            return raw + ("" if r["rawUnit"].startswith("%") else " ") + r["rawUnit"]

        evidence = [
            dict(
                label=str(y) + " · " + r["id"],
                value=original(vals[y]),
                url="https://coolcode.ca" + r["record"],
            )
            for y in (r["cut"], r["end"])
        ]
        method = (
            r["note"]
            + " Read series "
            + r["id"]
            + " for "
            + str(r["cut"])
            + " and "
            + str(r["end"])
            + "."
        )
        if r["scale"] != 1:
            method += (
                " Divide by "
                + f"{r['scale']:,}"
                + " to express the figures in millions."
            )
        if r["step"] < 1:
            method += " Displayed answers are rounded to one decimal place."
        method += " The linked chart can incorporate later revisions."
        key = "drawer-" + r["slug"]
        options = r["options"][i % 4 :] + r["options"][: i % 4]
        rows.append(
            dict(
                id=key,
                topic="Data Drawer",
                title=r["question"],
                browseQuestion=True,
                fact=r["fact"],
                method=method,
                question=question,
                answer=r["answer"] + suffix,
                options=[option + suffix for option in options],
                evidence=evidence,
                record="https://coolcode.ca" + r["record"],
                source=r["source"],
                publisher=r["publisher"],
                snapshot="Data Drawer edition checked "
                + r["checked"][:10]
                + ". "
                + r["publisher"]
                + " · "
                + r["terms"]
                + ". Each saved sample gives the year, original value and edition hash.",
                input="/facts/inputs/" + EDITION,
            )
        )
    return rows


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--checkout", type=Path)
    p.add_argument("--check", action="store_true")
    args = p.parse_args()

    def write(path, data):
        if args.check:
            if path.read_bytes() != data:
                raise SystemExit("Review " + str(path))
        else:
            path.write_bytes(data)

    if args.checkout:
        for name, dest in ASSETS.items():
            write(
                dest,
                subprocess.check_output(
                    ["git", "-C", str(args.checkout), "show", REV + ":" + name]
                ),
            )
    games = json.loads(INPUT.read_text())
    rows = render(games)

    def dump(v):
        return (json.dumps(v, ensure_ascii=False, indent=2) + "\n").encode()

    write(ROOT / "facts/data/data-drawer.json", dump(rows))
    path = ROOT / "facts/prompts.json"
    prompts = json.loads(path.read_text())
    if prompts.get("drawer-winter") != rows[0]["question"]:
        raise SystemExit("Review the shared opening question")


if __name__ == "__main__":
    main()
