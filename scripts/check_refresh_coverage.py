#!/usr/bin/env python3
"""Account for data-bearing project sites outside the scheduled freshness registry."""

import json
from pathlib import Path
from sync_operations import source_repositories

ROOT = Path(__file__).resolve().parents[1]
MODES = {"snapshot", "mixed", "reference"}
DECISIONS = {"live", "edition", "curated", "unscheduled"}


def review_coverage(tools, targets, reviewed):
    monitored = {target["repo"] for target in targets if target.get("freshness")}
    outside = {
        tool["id"] for tool in tools
        if tool.get("hosting") == "project" and tool.get("data_info", {}).get("mode") in MODES
        and source_repositories([tool]) - monitored
    }
    missing = outside - reviewed.keys()
    obsolete = reviewed.keys() - outside
    invalid = sorted(tool for tool, decision in reviewed.items() if not (
        isinstance(decision, dict) and decision.get("status") in DECISIONS
        and isinstance(decision.get("reason"), str) and decision["reason"].strip()
    ))
    if missing or obsolete or invalid:
        details = [f"{label}: {', '.join(sorted(ids))}" for label, ids in (
            ("Unreviewed", missing), ("Remove obsolete reviews", obsolete), ("Invalid reviews", invalid)
        ) if ids]
        raise ValueError("\n".join(details))
    return {tool: reviewed[tool]["reason"] for tool in sorted(outside) if reviewed[tool]["status"] == "unscheduled"}


def main():
    tools = json.loads((ROOT / "data/tools.json").read_text())
    registry = json.loads((ROOT / "services/refresh-watchdog/targets.json").read_text())
    reviewed = json.loads((ROOT / "data/operations/unscheduled-sources.json").read_text())
    try:
        outstanding = review_coverage(tools, registry["targets"], reviewed)
    except ValueError as error:
        raise SystemExit(str(error)) from None
    print(f"{len(reviewed)} project tools without a scheduled freshness probe have a recorded review.")
    print(f"{len(outstanding)} of them have changing published datasets awaiting an automatic check.")
    for tool, reason in outstanding.items():
        print(f"  {tool}: {reason}")


if __name__ == "__main__":
    main()
