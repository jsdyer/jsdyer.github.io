"""Mine a frozen edition of Planet Papers, which retains multi-publication NASA PS records.

From the hub root: python3 facts/miners/space.py [--checkout /path/to/planetpapers] [--check]
Without a checkout, download the same pinned files. Dates refer to the source dataset,
not the time this script runs. Host metadata was added separately from the measurements.
"""
import argparse
from calendar import month_name
from collections import defaultdict
from hashlib import sha256
import gzip
import json
from math import floor
from pathlib import Path
import subprocess
from urllib.parse import quote, urlencode
from urllib.request import Request, urlopen

REV = "21c13887bdfa60cb8b01537dfd87dd267c0d153a"
INPUT = f"https://github.com/jsdyer/planetpapers/tree/{REV}/web/data"
RAW = f"https://raw.githubusercontent.com/jsdyer/planetpapers/{REV}/web/data/"
TOOL = "https://coolcode.ca/planetpapers/"
NASA = "https://exoplanetarchive.ipac.caltech.edu/"
OUT = Path(__file__).resolve().parents[1] / "data/space.json"
MASS, RADIUS, PERIOD = range(3)
FIELDS = ("mass", "radius", "orbital-period")
UNITS = ("Earth masses", "Earth radii", "days")
COLUMNS = ("pl_masse", "pl_rade", "pl_orbper")
YEAR = 365.25


def read(checkout, name):
    if checkout:
        data = subprocess.check_output(["git", "-C", str(checkout), "show", f"{REV}:web/data/{name}"])
    else:
        with urlopen(Request(RAW + name, headers={"User-Agent": "CoolCode-Facts/1.0"}), timeout=60) as response:
            data = response.read()
    return json.loads(gzip.decompress(data) if name.endswith(".gz") else data)


def fmt(x):
    return f"{x:,.12f}".rstrip("0").rstrip(".") if x != 0 else "0"


def approx(x):
    rounded = float(format(x, ".3g"))
    return fmt(rounded)


def pubdate(iso):
    year, month, *_ = iso.split("-")
    return month_name[int(month)] + " " + year


def options_around(n, unit=""):
    amounts = [n, n / 4, n * 2, n * 5]
    return [approx(a) + unit for a in amounts]


def row(label, value, url=None):
    return {"label": label, "value": value, **({"url": url} if url else {})}


def slug(text):
    return "-".join("".join(c if c.isascii() and c.isalnum() else " " for c in text.lower()).split())


def point(measure):
    # A central estimate with a known two-sided flag, never an upper/lower limit.
    return measure[0] if measure and measure[3] == 0 and measure[0] > 0 else None


class Catalogue:
    def __init__(self, checkout):
        cat = read(checkout, "catalogue.json.gz")
        self.info = read(checkout, "index.json")
        self.host_date = cat["hosts_retrieved"]
        self.slugs = read(checkout, "planet-slugs.json.gz")
        self.refs = cat["references"]
        self.hosts = cat["hosts"]
        self.solutions = {}
        for k in sorted(set(cat["names"].values())):
            self.solutions.update(read(checkout, f"solutions-{k}.json.gz"))
        if set(self.solutions) != set(cat["names"]) or len(self.solutions) != self.info["planets"]:
            raise ValueError("Incomplete Planet Papers multi-source catalogue")
        self.default = {}
        for name, records in self.solutions.items():
            defaults = [r for r in records if r[2] == 1]
            if len(defaults) == 1:
                self.default[name] = defaults[0]
        self.facts = []

    def value(self, name, field):
        return point(self.default[name][3 + field])

    def host(self, host, field):
        return sorted((self.value(n, field), n) for n in self.default
                      if self.hosts.get(n, [None])[0] == host and self.value(n, field) is not None)

    def link(self, name, field):
        # Match Planet Papers' actual record eligibility. Its live explorer also
        # includes planets and metrics without a dedicated static record.
        rows = self.solutions[name]
        def comparable(k):
            vals = {(self.refs[r[0]][1], r[3+k][0]) for r in rows if r[1] and r[3+k] and r[3+k][3] == 0}
            return len({ref for ref, _ in vals}) >= 3 and len({v for _, v in vals}) >= 2
        if field == PERIOD and self.value(name, PERIOD) and any(comparable(k) for k in range(4)):
            return f"{TOOL}records/planets/{self.slugs[name]}/#orbit-clock"
        if comparable(field):
            return f"{TOOL}records/planets/{self.slugs[name]}/#{FIELDS[field]}"
        return self.explorer(name, field)

    def explorer(self, name, field):
        return TOOL + "?" + urlencode({"planet": name, "metric": FIELDS[field]}) + "#measurements"

    def measurement(self, name, field):
        return row(name, f"{fmt(self.value(name, field))} {UNITS[field]}", self.link(name, field))

    def add(self, key, title, fact, method, question, options, answer, name, field, evidence, host=None, paper_comparison=False):
        # Link system-wide comparisons to a usable NASA table filtered to that host.
        source = NASA + "overview/" + quote(name, safe="")
        if host:
            escaped = host.replace("'", "''")
            query = ("select pl_name,hostname,pl_orbper,pl_rade,pl_masse from ps "
                     f"where default_flag=1 and hostname='{escaped}' order by pl_orbper")
            source = NASA + "TAP/sync?" + urlencode({"query": query, "format": "csv"})
        record_url = self.link(name, field)
        if paper_comparison:
            # The orbit clock shows the latest default solution. A comparison
            # between two papers needs the historical measurements instead.
            record_url = self.explorer(name, field)
            escaped = name.replace("'", "''")
            col = COLUMNS[field]
            query = (f"select pl_name,pl_refname,pl_pubdate,{col},{col}err1,{col}err2,{col}lim from ps "
                     f"where pl_name='{escaped}'")
            source = NASA + "TAP/sync?" + urlencode({"query": query, "format": "csv"})
        if len(set(options)) != 4 or answer not in options or not 2 <= len(evidence) <= 6:
            raise ValueError(key)
        self.facts.append(dict(id="space-" + key, topic="Exoplanets", title=title, fact=fact, method=method,
                               question=question, options=options, answer=answer, record=record_url,
                               source=source, publisher="NASA Exoplanet Archive", evidence=evidence,
                               snapshot=f"Planet Papers · {self.info['retrieved']}" +
                               (f" · host data {self.host_date}" if host or key.startswith("circumbinary-") else ""),
                               input=INPUT))

    def extremes(self):
        selections = [
            ("catalogue", PERIOD, False, "shortest orbital period"),
            ("catalogue", RADIUS, False, "smallest radius"),
            ("catalogue", MASS, False, "smallest mass"),
            ("kepler", PERIOD, True, "longest orbital period"),
            ("kepler", PERIOD, False, "shortest orbital period"),
            ("circumbinary", PERIOD, False, "shortest orbital period"),
        ]
        for group, field, largest, label in selections:
            group_label = {"catalogue": "planets", "kepler": "Kepler-named planets",
                           "circumbinary": "planets flagged as orbiting a pair of stars"}[group]
            candidates = [(self.value(n, field), n) for n in self.default
                          if self.value(n, field) is not None
                          and (group != "kepler" or n.startswith("Kepler-"))
                          and (group != "circumbinary" or self.hosts.get(n, [None, None])[1] == 1)]
            candidates.sort(reverse=largest)
            (v, winner), (v2, runner) = candidates[:2]
            if v == v2:
                raise ValueError("Tied extreme requires a different question")
            names = [n for _, n in candidates[:4]]
            fact = (f"Among the {len(candidates):,} {group_label} with a usable default "
                    f"{FIELDS[field].replace('-', ' ')} in Planet Papers, {winner} has the {label} "
                    f"at {fmt(v)} {UNITS[field]}. Next is {runner} at {fmt(v2)} {UNITS[field]}.")
            if group == "catalogue" and field == PERIOD:
                title = f"A whole orbit in {approx(v * 24)} hours"
            else:
                context = {"catalogue": "in Planet Papers", "kepler": "among the Kepler-named records",
                           "circumbinary": "among the circumbinary records"}[group]
                title = f"{winner} has the {label} {context}"
            self.add(group + "-" + slug(label), title, fact,
                     "Rank the positive, non-limit estimates from unique NASA default solutions in Planet Papers’ "
                     "multi-publication subset. Missing values are excluded. " +
                     ({"kepler": "Use names starting with Kepler-.", "circumbinary": "Require the default circumbinary flag to equal 1.",
                       "catalogue": "Ranks apply to this snapshot."}[group]),
                     f"Which of these {group_label} has the {label} in the Planet Papers snapshot?",
                     names, winner, winner, field, [self.measurement(n, field) for n in names])

    def spans(self):
        for host in ("55 Cnc", "Kepler-1869", "Kepler-344", "HD 10180", "Kepler-186", "Kepler-32"):
            periods = self.host(host, PERIOD)
            (short, fast), (long, slow) = periods[0], periods[-1]
            ratio = long / short
            choices = options_around(ratio)
            self.add(slug(host) + "-laps", f"One orbit of {slow} lasts about {approx(ratio)} orbits of {fast}",
                     f"{fast} has a reported period of {fmt(short)} days and {slow} takes {fmt(long)} days. "
                     f"At those rates {fast} makes about {approx(ratio)} circuits for every one by {slow}.",
                     f"Among planets in the snapshot with host {host}, divide the longest usable default orbital period "
                     "by the shortest. The ratio includes partial orbits.",
                     f"About how many circuits does {fast} make while {slow} completes one?",
                     choices, choices[0], fast, PERIOD, [self.measurement(n, PERIOD) for n in (fast, slow)], host)

    def clocks(self):
        for name, days, window in (
            ("Kepler-542 b", YEAR, "365.25 Earth days"),
            ("51 Peg b", 30, "30 Earth days"),
            ("Kepler-78 b", 7, "one Earth week"),
            ("Kepler-16 b", 3652.5, "a decade of 3,652.5 Earth days"),
        ):
            period = self.value(name, PERIOD)
            count = floor(days / period)
            nums = [count, max(1, count // 2), count + 3, count * 2 + 1]
            opts = [f"{n} complete orbits" for n in nums]
            self.add(slug(name) + "-clock", f"{name} fits {count} full orbits into {window}",
                     f"The archive’s default period for {name} is {fmt(period)} days. Starting at the beginning of "
                     f"an orbit, {count} full trips around its host fit into {window}.",
                     "Divide the stated Earth-time interval by the reported default period and discard the fractional orbit.",
                     f"Starting a fresh orbit, how many full trips around its host can {name} complete in {window}?",
                     opts, opts[0], name, PERIOD, [self.measurement(name, PERIOD), row("Time available", fmt(days) + " days")])

    def near_ratios(self):
        # These adjacent reported orbits sit near different simple ratios. A
        # period ratio alone cannot establish a dynamical resonance.
        pairs = [("Kepler-223", "b", "c"), ("K2-138", "b", "c"), ("GJ 876", "c", "b"),
                 ("Kepler-36", "b", "c"), ("Kepler-444", "b", "c")]
        ratios = {"2 to 1": 2, "3 to 2": 1.5, "4 to 3": 4/3, "5 to 4": 1.25, "7 to 6": 7/6}
        for host, x, y in pairs:
            fast, slow = f"{host} {x}", f"{host} {y}"
            short, long = [self.value(n, PERIOD) for n in (fast, slow)]
            observed = long / short
            match = min(ratios, key=lambda label: abs(observed - ratios[label]))
            if abs(ratios[match] - observed) > .05:
                raise ValueError("Clue no longer near a simple ratio")
            opts = [match] + [v for v in ratios if v != match][:3]
            self.add(slug(host) + "-period-ratio", f"{fast} and {slow} run close to {match}",
                     f"For each orbit of {slow}, {fast} makes about {observed:.3f} orbits. "
                     f"That is close to {match} in orbital counts.",
                     "Divide the longer reported default period by the shorter. Compare this number with the four "
                     "fractions in the question. The calculation describes timing only.",
                     f"Which ratio is closest to the number of orbits by {fast} for each orbit by {slow}?",
                     opts, match, fast, PERIOD, [self.measurement(n, PERIOD) for n in (fast, slow)], host)

    def thresholds(self):
        for host, field, threshold in (("Kepler-444", PERIOD, 10), ("TRAPPIST-1", PERIOD, 7),
                                        ("Kepler-11", PERIOD, 30), ("Kepler-20", RADIUS, 1),
                                        ("TOI-178", PERIOD, 10)):
            values = self.host(host, field)
            count = sum(value < threshold for value, _ in values)
            subject = f"orbit in under {threshold} Earth days" if field == PERIOD else "have a smaller reported radius than Earth"
            # Include boundary examples on both sides for large systems, and
            # link the complete host query above the optional evidence details.
            boundary = sorted(values, key=lambda pair: abs(pair[0] - threshold))[:5]
            opts = [str(n) for n in dict.fromkeys([count, len(values), 1, 3, 5, 0, 2])][:4]
            name = values[0][1]
            self.add(slug(host) + "-threshold", f"{count} of {len(values)} listed {host} planets {subject}",
                     f"Among the {len(values)} {host} planets in this snapshot with a usable default "
                     f"{FIELDS[field].replace('-', ' ')}, {count} {subject}.",
                     f"Count positive default estimates strictly below {threshold} {UNITS[field]} and compare with "
                     f"all usable estimates for {host} in the Planet Papers subset. Missing estimates and limits are excluded.",
                     f"Of the {len(values)} listed {host} planets with a measured {FIELDS[field].replace('-', ' ')}, how many {subject}?",
                     opts, str(count), name, field,
                     [row("Usable default estimates", str(len(values)))] + [self.measurement(n, field) for _, n in sorted(boundary)],
                     host)

    def contrasts(self):
        for host, small, big in (("Kepler-36", "b", "c"), ("Kepler-37", "b", "d")):
            a, b = host + " " + small, host + " " + big
            ratio = self.value(b, RADIUS) / self.value(a, RADIUS)
            delta = self.value(b, PERIOD) - self.value(a, PERIOD)
            opts = options_around(ratio, " times")
            self.add(slug(host) + "-size-gap", f"{b} has about {approx(ratio)} times the radius of {a}",
                     f"The default orbital periods of {a} and {b} differ by about {approx(delta)} days. "
                     f"The reported radii are {fmt(self.value(a, RADIUS))} Earth radii for {a} and {fmt(self.value(b, RADIUS))} for {b}.",
                     "Divide the larger default radius by the smaller. Subtract the shorter default period from the longer.",
                     f"How many times larger is the reported radius of {b} than that of {a}?",
                     opts, opts[0], a, RADIUS,
                     [self.measurement(n, k) for k in (RADIUS, PERIOD) for n in (a, b)], host)

        for name in ("Kepler-51 b", "55 Cnc e"):
            mass, radius = self.value(name, MASS), self.value(name, RADIUS)
            percent = 100 * mass / radius**3
            opts = options_around(percent, "%")
            self.add(slug(name) + "-density", f"{name}’s mass and radius imply about {approx(percent)}% of Earth’s mean density",
                     f"The same default solution gives {name} a mass of {fmt(mass)} Earth masses and a radius "
                     f"of {fmt(radius)} Earth radii. Taken together, these central estimates imply about "
                     f"{approx(percent)}% of Earth’s mean density.",
                     "For spherical volumes, the mean-density ratio is mass in Earth units divided by radius in Earth units cubed. "
                     "Multiply by 100 for a percentage. The calculation uses the central estimates without propagating uncertainties.",
                     f"What percentage of Earth’s mean density do the default mass and radius of {name} imply?",
                     opts, opts[0], name, MASS, [self.measurement(name, k) for k in (MASS, RADIUS)])

        a, b = "Kepler-30 c", "Kepler-30 d"
        ratio = self.value(a, MASS) / self.value(b, MASS)
        size = self.value(a, RADIUS) / self.value(b, RADIUS)
        opts = options_around(ratio, " times")
        self.add("kepler-30-mass-gap", f"{a} has nearly {round(ratio)} times the reported mass of {b}",
                 f"The ratio between the two reported masses is {approx(ratio)} to one. The ratio between their radii "
                 f"is only {approx(size)} to one.",
                 "Divide c by d separately for mass and radius, using only positive default central estimates.",
                 f"How many times as massive as {b} is {a} in the archive’s default estimates?",
                 opts, opts[0], a, MASS, [self.measurement(n, k) for k in (MASS, RADIUS) for n in (a, b)], "Kepler-30")

        a, b = "Kepler-138 c", "Kepler-138 d"
        radius = self.value(a, RADIUS)
        if radius != self.value(b, RADIUS):
            raise ValueError("Pair no longer shares the reported radius")
        opts = ["Radius", "Mass", "Orbital period", "Number of orbits per Earth year"]
        self.add("kepler-138-radius-match", f"{a} and {b} share a reported radius",
                 f"Both default solutions report {fmt(radius)} Earth radii. Their reported years last "
                 f"{fmt(self.value(a, PERIOD))} days for {a} and {fmt(self.value(b, PERIOD))} for {b}.",
                 "Compare the recorded central values at their published precision. Equality of the reported radii "
                 "does not establish identical physical sizes.",
                 f"Which reported measurement is the same for {a} and {b} in the default solutions?",
                 opts, opts[0], a, RADIUS, [self.measurement(n, k) for k in (RADIUS, PERIOD, MASS) for n in (a, b)], "Kepler-138")

        n = "Kepler-52 b"
        bound = self.default[n][3]
        if bound[3] != 1:
            raise ValueError("Expected a published upper limit")
        opts = ["An upper limit", "A lower limit", "A central mass estimate", "The orbital period"]
        self.add("kepler-52-b-mass-bound", f"The {fmt(bound[0])}-Earth-mass entry for {n} is a ceiling",
                 f"{n}’s default solution gives an upper mass limit of {fmt(bound[0])} Earth masses. "
                 "A ranking of measured masses excludes that value.",
                 "Read the mass-limit flag on the NASA Planetary Systems default row. Flag 1 indicates an upper limit.",
                 f"How does the archive classify the default {fmt(bound[0])}-Earth-mass figure for {n}?",
                 opts, opts[0], n, MASS, [row("Default mass", "< " + fmt(bound[0]) + " Earth masses", self.explorer(n, MASS)),
                                         row("NASA mass-limit flag", "1 (upper limit)", NASA + "docs/API_PS_columns.html")])

    def quoted_widths(self):
        for name, field in (("TRAPPIST-1 e", MASS), ("Kepler-450 b", RADIUS), ("Kepler-79 d", RADIUS),
                            ("51 Peg b", PERIOD), ("HIP 41378 f", PERIOD), ("TRAPPIST-1 h", PERIOD)):
            published = defaultdict(set)
            for r in self.solutions[name]:
                m = r[3+field]
                if point(m) and r[1] and m[1] and m[2] and m[1] > 0 > m[2]:
                    published[r[1]].add((r[0], tuple(m)))
            first, last = min(published), max(published)
            if len(published[first]) != 1 or len(published[last]) != 1:
                raise ValueError("Ambiguous publication endpoints for " + name)
            endpoints = [next(iter(published[date])) for date in (first, last)]
            if endpoints[0][0] == endpoints[1][0]:
                raise ValueError("Identical reference at both endpoints")
            widths = [(m[1] - m[2]) / (2 * m[0]) for _, m in endpoints]
            ratio = widths[0] / widths[1]
            if ratio <= 1:
                raise ValueError("Quoted fractional uncertainty did not shrink")
            metric = FIELDS[field].replace("-", " ")
            opts = options_around(ratio, " times")
            proof = []
            for date, (ref, m), width in zip((first, last), endpoints, widths):
                label, paper_url = self.refs[ref]
                proof.append(row(f"{label} · {date}",
                                 f"{fmt(m[0])} +{fmt(m[1])} / −{fmt(-m[2])} {UNITS[field]} · relative half-width {approx(100 * width)}%",
                                 paper_url))
            self.add(slug(name) + "-quoted-" + FIELDS[field],
                     f"{name}’s later {metric} estimate has a narrower quoted range",
                     f"The quoted relative half-width for {name}’s {metric} fell from about {approx(100 * widths[0])}% "
                     f"in {pubdate(first)} to {approx(100 * widths[1])}% in {pubdate(last)}. That makes the earlier relative range "
                     f"about {approx(ratio)} times as wide.",
                     "Use the first and last distinct dated references with positive non-limit estimates and two reported error "
                     "bounds. Divide the mean absolute upper and lower errors by the central value, then compare the two "
                     "relative half-widths. Publications can use different uncertainty conventions.",
                     f"For {name}’s {metric}, about how many times wider was the quoted relative range in {pubdate(first)} than in {pubdate(last)}?",
                     opts, opts[0], name, field, proof, paper_comparison=True)


def build(checkout):
    data = Catalogue(checkout)
    data.extremes()
    data.spans()
    data.clocks()
    data.near_ratios()
    data.thresholds()
    data.contrasts()
    data.quoted_widths()
    if len({f["id"] for f in data.facts}) != len(data.facts):
        raise ValueError("Duplicate fact ID")
    # Give a saved question a reproducible option order independent of locale.
    for fact in data.facts:
        fact["options"].sort(key=lambda option: sha256((fact["id"] + option).encode()).digest())
    return json.dumps(data.facts, ensure_ascii=False, indent=2, allow_nan=False) + "\n"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checkout", type=Path)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    output = build(args.checkout)
    if args.check:
        if OUT.read_text() != output:
            raise SystemExit("Space facts differ from the pinned source calculation.")
    else:
        OUT.parent.mkdir(parents=True, exist_ok=True)
        OUT.write_text(output)
