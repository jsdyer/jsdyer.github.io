"""Recreate the fixed Langley camera projection with Nightfinder's pinned orbital model."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from urllib.request import urlopen

REV = "a8e268cf05cddda066910700cf07f8e7c0525420"
BASE = f"https://raw.githubusercontent.com/jsdyer/nightfinder/{REV}/web/"
FILES = {
    "iss-replay.json": "d4a3c4d7c351b14cba6287fcfeffbabd42de0576407c2fd1ee2cd26c2a920503",
    "satellite-orbits.mjs": "4ad9f8bffda949f1f21868e68f08e135264b491957370f56ab039adc26e27fc0",
    "frame.mjs": "416057a4b60fa0d22f585319a977bf7180a2b0b61d29e7af1c0b08e899b484cc",
    "horizon.mjs": "317a1e911716d23457f6be9f8d200bb4df0e1bf3855242832eceb192ef7c5ef9",
    "vendor/satellite.mjs": "988753903b9390def631093eaec7e1143cc2c15d546f42c3cb1e3fc9badea90e",
}

# Use the sightline at Nightfinder's initial slider position (142 s into the window).
PROJECT = """
import fs from 'node:fs';
import {observerAt,sampler} from './satellite-orbits.mjs';
import {project} from './frame.mjs';
const {retrieved,objects:[{omm}],source}=JSON.parse(fs.readFileSync('iss-replay.json'));
const site=[49.1044,-122.6607];
const at=sampler(omm,observerAt(...site,0));
const centre='2026-12-17T14:13:05.531Z',time=Date.parse(centre),roll=35;
const aim=at(time), samples=[];
const step=0.25;
for(let s=-40;s<=40;s+=step) {
    const point=at(time+s*1000,true);
    if(!point.visible || point.elevation<10) throw Error('Recheck visibility');
    samples.push(project(point,aim,roll*Math.PI/180).map(n=>Number(n.toFixed(8))));
}
console.log(JSON.stringify({retrieved,source,epoch:omm.EPOCH,norad:omm.NORAD_CAT_ID,
    site,centre,azimuth:+aim.azimuth.toFixed(3),elevation:+aim.elevation.toFixed(3),
    roll,step,samples}));
"""


def extract(checkout):
    with TemporaryDirectory() as tmp:
        def copy(name):
            if checkout:
                raw = subprocess.check_output(["git", "-C", checkout, "show", f"{REV}:web/{name}"])
            else:
                with urlopen(BASE + name, timeout=45) as source:
                    raw = source.read()
            if sha256(raw).hexdigest() != FILES[name]:
                raise ValueError(f"Review the pinned Nightfinder file {name} before running")
            path = Path(tmp) / name
            path.parent.mkdir(exist_ok=True)
            path.write_bytes(raw)

        with ThreadPoolExecutor(max_workers=3) as pool:
            list(pool.map(copy, FILES))
        capture = json.loads(subprocess.check_output(
            ["node", "--input-type=module", "-e", PROJECT], cwd=tmp))
    if capture["norad"] != 25544 or len(capture["samples"]) != 321:
        raise ValueError("Verify the Langley pass")
    return dict(revision=REV, **capture)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checkout", type=Path, help="Local nightfinder repository")
    parser.add_argument("--check", action="store_true")
    opts = parser.parse_args()
    text = json.dumps(extract(opts.checkout), separators=(",", ":")) + "\n"
    target = Path(__file__).resolve().parents[1] / "experiences/exposure.json"
    if opts.check:
        if target.read_text(encoding="utf-8") != text:
            raise SystemExit(f"Regenerate {target}")
    else:
        target.write_text(text, encoding="utf-8")
    print("Verified Langley ISS projection")
