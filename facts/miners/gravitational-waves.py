"""Reproduce Chirp Room comparisons from its two filtered GW150914 traces."""
import json
from math import floor
from statistics import correlation

from _bench_snapshot import generate
from _record_cards import collection

REVISION = "a632e7e091beb875e4f915943e50ce93d8423472"
DIGEST = "738018d033c88b312107aba5654124f17c3caf4fc82fca6cc256959c9c7db55b"
EVENT = "https://gwosc.org/eventapi/html/GWTC-1-confident/GW150914/v3/"
DISCOVERY = "https://www.ligo.caltech.edu/page/press-release-gw150914"
MERGER = (-0.150, 0.020)
EARLIER = (-0.480, -0.310)


def score(hanford, livingston, rate, window, delay_ms, sign):
    """Mirror windowScore in Chirp Room, including interpolation between samples."""
    x, y = [], []
    trace = livingston["trace"]
    for i, value in enumerate(hanford["trace"]):
        t = hanford["startOffset"] + i / rate
        if not window[0] <= t <= window[1]:
            continue
        at = i - delay_ms * rate / 1000
        j = floor(at)
        if 0 <= j < len(trace) - 1:
            part = at - j
            x.append(value)
            y.append(sign * ((1 - part) * trace[j] + part * trace[j + 1]))
    return correlation(x, y)


def signed(value):
    return f"{value:+.3f}".replace("-", "−")


def mine(raw):
    data = json.loads(raw)
    hanford, livingston = data["traces"]
    rate = data["rate"]
    assert [hanford["site"], livingston["site"]] == ["H1", "L1"]
    assert hanford["startOffset"] == livingston["startOffset"]
    assert len(hanford["trace"]) == len(livingston["trace"]) == rate == 4096
    assert data["referenceGPS"] == 1126259462.4 and data["inputSeconds"] == 32
    pair = (hanford, livingston, rate)
    scores = {ms: score(*pair, MERGER, ms, -1) for ms in range(-12, 13)}
    delay = max(scores, key=scores.get)
    near = signed(scores[delay])
    earlier = signed(score(*pair, EARLIER, delay, -1))
    original = signed(score(*pair, MERGER, 0, 1))
    opposite = signed(score(*pair, MERGER, delay, 1))
    assert (delay, near, earlier, original, opposite) == (7, "+0.589", "−0.050", "+0.018", "−0.589")

    cards, add = collection(
        "gravitational-waves", "Gravitational waves", "Gravitational Wave Open Science Center",
        EVENT, f'GW150914 · September 14, 2015 · version 3 · retrieved {data["retrieved"]}',
    )
    add("delay", "sciencearcade/chirproom/#merger", "Which detector heard the chirp first?",
        f"The gravitational wave from the September 2015 black hole merger reached LIGO in Louisiana about {delay} milliseconds before it reached Washington.",
        "LIGO reports the arrival order. To explore it, flip the Livingston trace and try each whole millisecond from −12 to +12. "
        "Moving it 7 ms later gives the highest correlation with Hanford from −150 to +20 ms on Chirp Room’s clock. "
        "This short comparison illustrates the published delay.",
        "About how much earlier did Livingston receive GW150914 than Hanford?",
        f"{delay} milliseconds", ["7 microseconds", "70 milliseconds", "7 seconds"],
        [("First arrival", "Livingston, Louisiana"), ("Second arrival", "Hanford, Washington"),
         ("Best whole-millisecond shift", f"+{delay} ms"), ("LIGO", "Discovery account")])
    cards[-1]["evidence"][-1]["url"] = DISCOVERY

    add("earlier", "sciencearcade/chirproom/#earlier", "What happens a third of a second earlier?",
        f"The aligned LIGO traces for GW150914 scored {near} near the merger. Just 330 milliseconds earlier, the same comparison scored {earlier}.",
        "Shift Livingston 7 ms later and reverse its sign. Compare Pearson correlations in two 170 ms windows. "
        "Near +1 the traces move together. Near zero they show little linear agreement. A single earlier window cannot establish detection significance.",
        "With the same alignment, which stretch of the GW150914 recording showed stronger positive agreement?",
        "Near the merger", ["330 ms earlier", "Both equally", "Neither showed positive agreement"],
        [("Earlier, −480 to −310 ms", earlier), ("Near merger, −150 to +20 ms", near),
         ("Time reference", f'GPS {data["referenceGPS"]}')])

    add("flip", "sciencearcade/chirproom/#merger", "Turn one trace upside down",
        f"After a 7 ms shift, flipping one LIGO trace changes the GW150914 merger correlation from {opposite} to {near}.",
        "Use the −150 to +20 ms window. Move Livingston 7 ms later and toggle its polarity. "
        "The detectors have different orientations. Reversing one trace changes the sign of Pearson correlation while keeping its magnitude.",
        "What happens to the merger score when you reverse just one trace at a fixed delay?",
        "It changes sign", ["It doubles", "It becomes zero", "It stays the same"],
        [("No adjustments", original), ("Shift only", opposite), ("Shift and reverse", near)])

    total = len(hanford["trace"]) + len(livingston["trace"])
    add("second", "sciencearcade/chirproom/#second", "Inside one second of gravity data",
        f"Chirp Room’s one-second clip of the 2015 black hole merger contains {total:,} filtered measurements across two LIGO detectors.",
        "Count the saved samples before audio playback. Chirp Room filters each 32-second strain record and keeps one second per detector. "
        "The browser can resample those values to play them through your speakers.",
        "How many filtered values does the one-second extract hold for each detector?", f"{rate:,}",
        ["512", "1,024", "8,192"],
        [("Hanford samples", f"{len(hanford['trace']):,}"), ("Livingston samples", f"{len(livingston['trace']):,}"),
         ("Both channels", f"{total:,}")])
    for item, detector in zip(cards[-1]["evidence"], (hanford, livingston)):
        item["url"] = detector["source"]
    return cards


if __name__ == "__main__":
    generate("gravitational-waves", "chirproom", REVISION, "web/data/edition.json", DIGEST, mine)
