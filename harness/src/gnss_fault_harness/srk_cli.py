# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 SWORT LLC
"""``srk`` -- the SWORT Resilience Kit command line.

Point it at an autopilot and get a resilience grade for the aircraft:

    srk list                                    the standard scenario suite
    srk test  --sitl BIN --defaults PARM \\
              --vehicle "My F450" --out runs/f450    fly the suite, grade it, write a report
    srk score runs/f450                         re-grade recorded flights (JSON)
    srk report runs/f450 --out card.html        (re)build the HTML scorecard
    srk compare runs/before runs/after --out cmp.html   before and after a change

``srk test`` records every flight, so a grade can always be re-derived and
audited from the raw records, and new figures drawn without re-flying.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import __version__
from .record import iter_flights
from .report import write_report
from .scenarios import STANDARD_V1, SUITE_VERSION, build_campaign
from .scorecard import build_scorecard

VERDICT_MARK = {"PASS": "PASS", "WARN": "WARN", "FAIL": "FAIL", "NO_DATA": " -- "}


def cmd_list(a) -> int:
    print(f"SWORT Resilience Kit · scenario suite {SUITE_VERSION}\n")
    for s in STANDARD_V1:
        exp = "recovery mode expected" if s.criteria.failsafe_expected else "estimator should reject"
        print(f"  {s.key}  {s.name:26s} [{s.threat}]")
        print(f"      {s.rationale}")
        print(f"      pass < {s.criteria.pass_excursion_m:g} m · fail >= {s.criteria.fail_excursion_m:g} m · {exp}\n")
    return 0


def _autopilot_identity(flights) -> dict:
    for fl in flights:
        ap = fl.header.get("autopilot")
        if ap:
            return ap
    return {}


def cmd_test(a) -> int:
    from .runner import run_campaign
    camp = build_campaign(speedup=a.speedup)
    out = Path(a.out)
    only = a.scenario or None
    print(f"SWORT Resilience Kit {__version__} · suite {SUITE_VERSION} ({camp.sha256[:12]})")
    print(f"vehicle: {a.vehicle}\nflying {len(camp.arms)} scenarios x {len(camp.flights)} sites "
          f"into {out}\n")
    run_campaign(camp, Path(a.sitl), out, defaults=a.defaults and Path(a.defaults),
                 eeprom=a.eeprom and Path(a.eeprom), style=a.style, arms=only,
                 fault_receivers=a.fault_receivers)
    return _grade_and_report(out, a.vehicle, Path(a.out) / "scorecard.html", figures_dir=None,
                             json_out=Path(a.out) / "scorecard.json")


def _collect(records: Path):
    return [fl for _, fl in iter_flights(records)]


def _grade_and_report(records: Path, vehicle: str, html_out: Path | None, figures_dir: Path | None,
                      json_out: Path | None) -> int:
    flights = _collect(records)
    if not flights:
        print(f"no flight records under {records}", file=sys.stderr)
        return 1
    card = build_scorecard(flights, vehicle=vehicle, autopilot=_autopilot_identity(flights))
    print(f"\n  RESILIENCE GRADE: {card.grade}   ({card.score_points}/{card.max_points} points"
          f"{'' if card.valid else ', baseline not clean'})")
    if card.grade == "withheld":
        print("  grade withheld; the run is not dependable for the following reasons:")
        for r in card.withheld_reasons:
            print(f"    - {r}")
    for n in card.scope_notes:
        print(f"  scope: {n}")
    if card.headline_excursion_m is not None:
        print(f"  worst-case excursion under attack: {card.headline_excursion_m:.1f} m\n")
    print(f"  {'#':3s}{'scenario':28s}{'result':8s}{'excursion':12s}recovery")
    for s in card.scenarios:
        exc = "n/a" if s.worst_excursion_m is None else f"{s.worst_excursion_m:.1f} m"
        print(f"  {s.key:3s}{s.name:28s}{VERDICT_MARK[s.verdict]:8s}{exc:12s}{s.recovery_rate}")
    figures = None
    if figures_dir and figures_dir.exists():
        figures = {p.stem.replace('_', ' '): p for p in sorted(figures_dir.glob('*.png'))}
    if json_out:
        json_out.write_text(json.dumps(card.to_dict(), indent=2))
        print(f"\n  scorecard JSON: {json_out}")
    if html_out:
        write_report(card, html_out, figures=figures)
        print(f"  scorecard HTML: {html_out}")
    return 0


def cmd_score(a) -> int:
    flights = _collect(Path(a.records))
    if not flights:
        print(f"no flight records under {a.records}", file=sys.stderr)
        return 1
    card = build_scorecard(flights, vehicle=a.vehicle, autopilot=_autopilot_identity(flights))
    print(json.dumps(card.to_dict(), indent=2))
    return 0


def cmd_report(a) -> int:
    return _grade_and_report(Path(a.records), a.vehicle, Path(a.out),
                             figures_dir=a.figures and Path(a.figures), json_out=None)


def cmd_compare(a) -> int:
    from . import compare as cmp
    cards = []
    for records, label in ((a.before, a.before_label), (a.after, a.after_label)):
        flights = _collect(Path(records))
        if not flights:
            print(f"no flight records under {records}", file=sys.stderr)
            return 1
        cards.append(build_scorecard(flights, vehicle=label, autopilot=_autopilot_identity(flights)))
    c = cmp.compare(*cards)
    print("  " + cmp.summary_line(c))
    for n in c["cautions"]:
        print(f"  caution: {n}")
    for r in c["scenarios"]:
        print(f"  {r['key']:3s}{r['name']:28s}{r['before']:8s}-> {r['after']:8s}{r['change']}")
    if a.out:
        cmp.write(c, Path(a.out))
        print(f"\n  comparison HTML: {a.out}")
    if a.json:
        Path(a.json).write_text(json.dumps(c, indent=2))
        print(f"  comparison JSON: {a.json}")
    return 0 if c["comparable"] else 2


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="srk", description=__doc__.splitlines()[0])
    p.add_argument("--version", action="version", version=f"srk {__version__} (suite {SUITE_VERSION})")
    sub = p.add_subparsers(dest="cmd", required=True)

    sp = sub.add_parser("list", help="show the standard scenario suite")
    sp.set_defaults(fn=cmd_list)

    sp = sub.add_parser("test", help="fly the suite against a SITL autopilot and grade it")
    sp.add_argument("--sitl", required=True, help="ArduCopter SITL binary (you build or fetch it)")
    sp.add_argument("--defaults", help="ArduPilot defaults file (current launch style)")
    sp.add_argument("--eeprom", help="EEPROM image (legacy ArduCopter 3.3)")
    sp.add_argument("--style", default="auto", choices=("auto", "current", "legacy"))
    sp.add_argument("--vehicle", default="unnamed vehicle", help="label for the report")
    sp.add_argument("--out", required=True, help="output directory for records and scorecard")
    sp.add_argument("--speedup", type=float, default=8.0)
    sp.add_argument("--scenario", action="append", help="run only this scenario key (repeatable)")
    sp.add_argument("--fault-receivers", default="first", choices=("first", "all"),
                    help="first: the standard suite, faults reach receiver 1 only. all: a control for "
                         "vehicles with a second simulated receiver, applying every fault to both")
    sp.set_defaults(fn=cmd_test)

    sp = sub.add_parser("score", help="re-grade recorded flights, print scorecard JSON")
    sp.add_argument("records")
    sp.add_argument("--vehicle", default="unnamed vehicle")
    sp.set_defaults(fn=cmd_score)

    sp = sub.add_parser("report", help="build the HTML scorecard from recorded flights")
    sp.add_argument("records")
    sp.add_argument("--out", default="scorecard.html")
    sp.add_argument("--vehicle", default="unnamed vehicle")
    sp.add_argument("--figures", help="directory of PNG figures to embed")
    sp.set_defaults(fn=cmd_report)

    sp = sub.add_parser("compare", help="compare two recorded campaigns, before and after a change")
    sp.add_argument("before")
    sp.add_argument("after")
    sp.add_argument("--before-label", default="before")
    sp.add_argument("--after-label", default="after")
    sp.add_argument("--out", help="write a self-contained HTML comparison")
    sp.add_argument("--json", help="write the comparison as JSON")
    sp.set_defaults(fn=cmd_compare)

    a = p.parse_args(argv)
    try:
        return a.fn(a)
    except BrokenPipeError:
        sys.stderr.close()
        return 0


if __name__ == "__main__":
    sys.exit(main())
