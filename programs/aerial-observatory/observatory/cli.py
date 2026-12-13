# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 SWORT LLC
"""``obs`` -- the SWORT Aerial Observatory demonstration command line.

    obs validate SET.json                     strictly validate an observation set
    obs detect BASELINE.json FOLLOWUP.json     compare and print change records
    obs demo                                   run the bundled SIMULATED fixtures

``detect`` and ``demo`` accept --json FILE to write a documented, machine-
readable result, and --min-clearance / --fast-encroach to set the proposed
thresholds. The result separates measured, derived, simulated and unavailable
information and lists coverage gaps explicitly; it is not a flight result.
"""

from __future__ import annotations

import argparse
import datetime as _dt
import json
import sys
from pathlib import Path

from . import __version__
from .change import CorridorThresholds, detect_changes, summarize, PROCESSING_VERSION, METHOD
from .ingest import load_observation_set
from .schema import CHANGE_SCHEMA, ValidationError

FIXTURES = Path(__file__).resolve().parent / "fixtures"


def _result(baseline, followup, records, th) -> dict:
    return {
        "schema": CHANGE_SCHEMA + "#result",
        "generated_at": _dt.datetime.now(_dt.timezone.utc).isoformat(timespec="seconds"),
        "tool": f"observatory {__version__}",
        "method": METHOD,
        "processing_version": PROCESSING_VERSION,
        "thresholds": {"min_clearance_m": th.min_safe_clearance_m,
                       "fast_encroachment_m": th.fast_encroachment_m,
                       "note": "PROPOSED defaults, not validated operating limits"},
        "inputs": {
            "baseline": {"dataset_id": baseline.dataset_id, "simulated": baseline.simulated,
                         "observations": len(baseline.observations)},
            "followup": {"dataset_id": followup.dataset_id, "simulated": followup.simulated,
                         "observations": len(followup.observations)},
        },
        "simulated": baseline.simulated or followup.simulated,
        "summary": summarize(records),
        "changes": [r.to_dict() for r in records],
    }


def _print_summary(result: dict) -> None:
    s = result["summary"]
    if result.get("simulated"):
        print("  NOTE: inputs are SIMULATED fixtures, not real survey data.\n")
    print(f"  assets: {s['total']}   by priority: "
          + ", ".join(f"{k}={v}" for k, v in sorted(s["by_priority"].items())))
    print(f"  coverage: " + ", ".join(f"{k}={v}" for k, v in sorted(s["by_coverage"].items())))
    for r in result["changes"]:
        if r["priority"] in ("HIGH", "ELEVATED"):
            cv = "n/a" if r["change_value"] is None else f"{r['change_value']:+.2f} {r['unit']}"
            print(f"    [{r['priority']:9}] {r['asset_id']:8} change {cv:>12}  {r['priority_rationale']}")
    if s["coverage_gaps"]:
        print(f"  coverage gaps (UNDETERMINED, not 'no change'): {', '.join(s['coverage_gaps'])}")


def _write(result: dict, out: str | None) -> None:
    if out:
        Path(out).write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        print(f"  wrote {out}")


def _thresholds(a) -> CorridorThresholds:
    base = CorridorThresholds()
    return CorridorThresholds(
        min_safe_clearance_m=a.min_clearance if a.min_clearance is not None else base.min_safe_clearance_m,
        fast_encroachment_m=a.fast_encroach if a.fast_encroach is not None else base.fast_encroachment_m)


def cmd_validate(a) -> int:
    try:
        s = load_observation_set(a.set, strict=True)
    except ValidationError as e:
        print(str(e), file=sys.stderr)
        return 1
    print(f"OK: {a.set} valid ({len(s.observations)} observations"
          + (", SIMULATED" if s.simulated else "") + ")")
    return 0


def cmd_detect(a) -> int:
    try:
        baseline = load_observation_set(a.baseline, strict=True)
        followup = load_observation_set(a.followup, strict=True)
    except ValidationError as e:
        print(str(e), file=sys.stderr)
        return 1
    th = _thresholds(a)
    records = detect_changes(baseline, followup, th)
    result = _result(baseline, followup, records, th)
    _print_summary(result)
    _write(result, a.json)
    return 0


def cmd_demo(a) -> int:
    a.baseline = str(FIXTURES / "corridor_baseline.json")
    a.followup = str(FIXTURES / "corridor_followup.json")
    print("SWORT Aerial Observatory demo (PROVISIONAL) -- SIMULATED corridor data\n")
    return cmd_detect(a)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="obs", description=__doc__.splitlines()[0])
    p.add_argument("--version", action="version", version=f"observatory {__version__}")
    sub = p.add_subparsers(dest="cmd", required=True)

    sp = sub.add_parser("validate", help="strictly validate an observation set")
    sp.add_argument("set")
    sp.set_defaults(fn=cmd_validate)

    for name, fn, help_ in (("detect", cmd_detect, "compare a baseline and follow-up"),
                            ("demo", cmd_demo, "run the bundled simulated fixtures")):
        sp = sub.add_parser(name, help=help_)
        if name == "detect":
            sp.add_argument("baseline")
            sp.add_argument("followup")
        sp.add_argument("--json", help="write the machine-readable result here")
        sp.add_argument("--min-clearance", type=float, default=None, dest="min_clearance")
        sp.add_argument("--fast-encroach", type=float, default=None, dest="fast_encroach")
        sp.set_defaults(fn=fn)

    a = p.parse_args(argv)
    try:
        return a.fn(a)
    except BrokenPipeError:
        return 0


if __name__ == "__main__":
    sys.exit(main())
