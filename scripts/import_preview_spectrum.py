"""Extract the contiguous 50 MHz–300 GHz window from a reviewed Spectrum Explorer checkout."""
import argparse
import json
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("checkout", type=Path)
    args = parser.parse_args()
    source = args.checkout / "web" / "data"
    status = json.loads((source / "status.json").read_text(encoding="utf-8"))
    bands = [
        [row["low"] / 1000, row["high"] / 1000, row["services"]]
        for row in json.loads((source / "bands.json").read_text(encoding="utf-8"))
        if row["high"] > 50_000 and row["low"] < 300_000_000
    ]
    if not bands or not bands[0][0] <= 50 or not bands[-1][1] >= 300_000:
        raise ValueError("The allocation snapshot does not cover 50 MHz–300 GHz")
    for i, (low, high, services) in enumerate(bands):
        if low >= high or not services or (i and bands[i - 1][1] != low):
            raise ValueError(f"Incomplete allocation coverage near {low} MHz")
    data = {"table": status["table"], "source": status["table_url"], "retrieved": status["retrieved"], "bandsMHz": bands}
    out = Path(__file__).resolve().parents[1] / "data" / "v2-spectrum.json"
    out.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    print(f"Saved {len(bands)} Canadian allocation ranges from the {status['table']} table.")


if __name__ == "__main__":
    main()
