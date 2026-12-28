"""Check public import totals and identify changes worth investigating."""
from datetime import datetime
import re

EXPLORER = "https://coolcode.ca/spectrum-explorer/data/status.json"
ATLAS = "https://coolcode.ca/spectrumatlas/manifest.json"
DATASETS = "https://coolcode.ca/datasetexplorer/data/manifest.json"
PROPERTY = "https://coolcode.ca/surplus-crown/data/status.json"
AUTHORIZATIONS = "https://coolcode.ca/spectrum-explorer/data/authorizations.json"
SPECTRUM_KINDS = {"fixed", "terrestrial", "broadcast", "landmobile", "aero", "maritime", "satellite"}
MONITORED = {EXPLORER, ATLAS, DATASETS, PROPERTY}

# These are activity levels rather than inventory sizes. An empty bus feed
# is still interesting. Zero local outages can be an ordinary observation.
ACTIVITY = {
    ("translink", "Fleet captured"), ("powerreturn", "Source check"),
    # A rolling hour of matched trips can shrink overnight. Check its rows
    # and forecast window in continuity_imports instead of comparing volumes.
    ("transitreceipt", "Portland arrival forecasts sampled"),
    ("transitreceipt", "Helsinki departure forecasts sampled"),
    # Daily Swedish captures also cover just the next 60 minutes. A Sunday
    # and a weekday can have different timetables even with perfect feeds.
    ("transitreceipt", "Uppsala departure forecasts sampled"),
    ("transitreceipt", "Stockholm departure forecasts sampled"),
}


STAMP = re.compile(r"\d{4}(?:-\d\d(?:-\d\d(?: \d\d:\d\d UTC)?)?)?")


def review_reason(detail):
    """Return review prompts, never a judgement about what caused a change."""
    if detail.get("status") == "unavailable":
        return detail.get("reason") if detail.get("reason", "").startswith("Check ") else None
    key = (detail["tool"], detail["label"])
    changes = detail.get("fields", {})
    reasons = []
    old, new = changes.get("count", (None, None))
    if type(old) is int and old > 0:
        if new is None:
            reasons.append("record count disappeared")
        elif new == 0 and key != ("powerreturn", "Source check"):
            reasons.append("record count fell to zero")
        elif key not in ACTIVITY and old >= 10 and 5 * new <= 4 * old:
            reasons.append("record count fell by at least 20%")
    old, new = changes.get("date", (None, None))
    if old and new:
        # Compare only the same precision and the END of a coverage range.
        # Historical log entries can also have raw timestamps with offsets.
        left, right = old.split("–")[-1], new.split("–")[-1]
        if len(left) == len(right) and STAMP.fullmatch(left) and STAMP.fullmatch(right) and right < left:
            reasons.append("reported date moved backwards")
    return ", ".join(reasons) or None


def total(values):
    values = list(values)
    if not all(type(n) is int and n >= 0 for n in values):
        raise ValueError("Invalid count")
    return sum(values)


def equal(amount, *parts):
    if total([amount]) != total(parts):
        raise ValueError("Unbalanced totals")


def terrestrial(source):
    """Return the same quantities in both maps, excluding receive-only records from TX."""
    if not re.fullmatch("[0-9a-f]{64}", source["hash"]):
        raise ValueError("Bad source fingerprint")
    datetime.strptime(source["edition"], "%Y-%m-%d")
    equal(source["rows"], source["tx"], source["rx"], source["omitted"])
    if total([source["recovered"]]) > source["tx"]:
        raise ValueError("Repaired records already count towards TX")
    return source


def source_totals(info):
    datetime.strptime(info["extractDate"], "%Y-%m-%d")
    if not re.fullmatch("[0-9a-f]{64}", info["csvSha256"]):
        raise ValueError("Invalid ISED source fingerprint")
    equal(info["sourceRows"], info["mappedRows"], *info["excludedByReason"].values())
    equal(info["mappedRows"], info["withTx"], info["receiveOnly"], info["withoutFrequency"])
    equal(info["mappedRows"], *info["regions"].values())
    if not info["withTx"] or total([info["recoveredRows"]]) > info["sourceRows"]:
        raise ValueError("Missing transmitter coverage or invalid recovery count")


def reconcile(url, doc):
    if url == EXPLORER:
        skipped = doc["skipped"]
        equal(doc["assignment_count"], *doc["tx_by_region"].values())
        equal(doc["source_rows"], doc["assignment_count"], *skipped.values())
        return terrestrial(dict(edition=doc["edition"], hash=doc["csv_sha256"], rows=doc["source_rows"],
                                tx=doc["assignment_count"], rx=skipped.get("receive only", 0),
                                omitted=skipped.get("no station details", 0), recovered=doc["recovered_width"]))
    if url == ATLAS:
        if set(doc["imports"]) != SPECTRUM_KINDS:
            raise ValueError("Missing or unexpected ISED dataset")
        for kind, info in doc["imports"].items():
            source_totals(info)
            shards = [s for s in doc["shards"] if s["kind"] == kind]
            by_region = {s["province"]: s["count"] for s in shards}
            if len(shards) != len(by_region) or by_region != info["regions"] or len(by_region) != 13:
                raise ValueError("Missing, duplicate or mismatched region")
            equal(info["mappedRows"], *by_region.values())
        if len(doc["shards"]) != 13 * len(SPECTRUM_KINDS):
            raise ValueError("Unexpected map files")
        info = doc["imports"]["terrestrial"]
        return terrestrial(dict(edition=info["extractDate"], hash=info["csvSha256"], rows=info["sourceRows"],
                                tx=info["withTx"], rx=info["receiveOnly"],
                                omitted=total(info["excludedByReason"].values()), recovered=info["recoveredRows"]))
    if url == DATASETS:
        stats = doc["checks"]
        directory = stats["portal"]
        equal(doc["count"], stats["sourceRows"])
        equal(doc["count"], directory["shared"], directory["exportOnly"])
        equal(directory["live"], directory["shared"], directory["liveOnly"])
        equal(stats["resourceRows"], stats["webLinks"], stats["metadataOnly"])
        if not directory["shared"] or directory["shared"] * 100 < 99 * max(doc["count"], directory["live"]):
            raise ValueError("Portal identifier overlap")
    if url == PROPERTY:
        stats = doc["reconciliation"]
        equal(stats["input_rows"], stats["sales"], stats["housing"], stats["provincial"])
        equal(stats["output_rows"], stats["input_rows"], stats["retained_unlisted"])
        equal(doc["count"], stats["output_rows"])


def cross_checks(documents):
    """Inspect four small public manifests already downloaded by the journal."""
    checked, issues = {}, {}
    for url, document in documents.items():
        try:
            checked[url] = reconcile(url, document)
        except (AttributeError, KeyError, TypeError, ValueError, OverflowError):
            issues[url] = "Check published import totals and required fields"
    if EXPLORER in checked and ATLAS in checked:
        a, b = checked[EXPLORER], checked[ATLAS]
        # The monthly releases do not deploy simultaneously.
        if a["edition"] == b["edition"] and a != b:
            issues[EXPLORER] = issues[ATLAS] = "Check conflicting ISED totals or fingerprints for the same edition"
    return issues
