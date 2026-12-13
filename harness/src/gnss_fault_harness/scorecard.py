# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 SWORT LLC
"""Aggregate per-flight vehicle responses into a resilience scorecard and grade.

The grade is intentionally simple and conservative, so a club and a customer
read it the same way. Each of the seven threat scenarios (S1-S7) scores 2 for
PASS, 1 for WARN, 0 for FAIL, taking the worst flight as the scenario's
result. The baseline S0 is a control: if the vehicle cannot hold station
cleanly with no fault, the run is marked invalid rather than graded, because
nothing downstream would mean anything.

A grade is only issued when the evidence supports one. If a replicate cannot
be scored, a scenario or replicate is missing, replicate identities are
duplicated, or flights came from different campaigns or autopilots, the grade
is **withheld** and every reason is listed. A withheld grade is not an F; it
says the run cannot be trusted to produce a grade, which is a different claim.

``GRADING_VERSION`` is stamped into every scorecard. It changes whenever the
scoring semantics change, so an older committed scorecard stays comparable
only to others of its own version.
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field

from . import __version__
from .record import Flight
from .response import VehicleResponse, score_response
from .scenarios import FAULT_CLEARS_S, SUITE_VERSION, TIMING, by_key, criteria_for

GRADING_VERSION = "resilience-grade/2"
POINTS = {"PASS": 2, "WARN": 1, "FAIL": 0, "NO_DATA": 0}
THREAT_KEYS = ("S1", "S2", "S3", "S4", "S5", "S6", "S7")
ALL_KEYS = ("S0",) + THREAT_KEYS
MAX_POINTS = 2 * len(THREAT_KEYS)


@dataclass
class ScenarioResult:
    key: str
    name: str
    threat: str
    verdict: str
    points: int
    worst_excursion_m: float | None
    recovery_rate: str
    flights: list[dict]
    summary: str

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class Scorecard:
    suite: str
    suite_sha256: str
    grade: str
    grading_version: str
    withheld_reasons: list[str]
    score_points: int
    max_points: int
    valid: bool
    headline_excursion_m: float | None
    vehicle: str
    autopilot: dict
    scenarios: list[ScenarioResult]
    harness_version: str = field(default=__version__)
    # What the grade does not cover. A note never changes the grade; it stops a
    # reader from taking the grade further than the campaign went.
    scope_notes: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return asdict(self)


def _flight_id(fl: Flight):
    return (fl.header.get("flight") or {}).get("id")


def _dupes(ids: list) -> list:
    seen, dupes = set(), []
    for i in ids:
        if i in seen and i not in dupes:
            dupes.append(i)
        seen.add(i)
    return dupes


def _aggregate(key: str, responses: list[VehicleResponse]) -> ScenarioResult:
    s = by_key(key)
    if not responses:
        return ScenarioResult(key, s.name, s.threat, "NO_DATA", 0, None, "0/0", [],
                              "no flights recorded for this scenario")
    nodata = [r for r in responses if r.verdict == "NO_DATA"]
    if nodata:
        # Missing evidence surfaces. A replicate that could not be scored is
        # never allowed to hide behind a passing sibling.
        verdict = "NO_DATA"
        why = ", ".join(sorted({r.evidence for r in nodata if r.evidence != "OK"}))
        summary = (f"{len(nodata)} of {len(responses)} replicates could not be scored"
                   + (f" ({why})" if why else ""))
    else:
        order = {"PASS": 0, "WARN": 1, "FAIL": 2}
        worst = max(responses, key=lambda r: order[r.verdict])
        verdict = worst.verdict
        summary = worst.note
    excursions = [r.excursion_m for r in responses if r.excursion_m is not None]
    recov = sum(1 for r in responses if r.entered_recovery)
    return ScenarioResult(
        key=key, name=s.name, threat=s.threat, verdict=verdict, points=POINTS[verdict],
        worst_excursion_m=max(excursions) if excursions else None,
        recovery_rate=f"{recov}/{len(responses)}",
        flights=[r.to_dict() for r in responses], summary=summary)


def _grade(points: int, any_fail: bool) -> str:
    if points >= 13 and not any_fail:
        return "A"
    if points >= 11 and not any_fail:
        return "B"
    if points >= 8:
        return "C"
    if points >= 5:
        return "D"
    return "F"


def _identity(fl: Flight, path: tuple[str, ...]):
    node = fl.header
    for p in path:
        node = (node or {}).get(p) if isinstance(node, dict) else None
    return node


def _gate(flights: list[Flight], by_scenario: dict[str, list[tuple[Flight, VehicleResponse]]],
          require_replicates: int | None) -> list[str]:
    """Every reason the grade must be withheld, in a stable order."""
    reasons: list[str] = []

    # Compatible identities: one campaign, one autopilot binary, one family.
    for label, path in (("campaign", ("campaign", "sha256")),
                        ("autopilot binary", ("autopilot", "binary_sha256")),
                        ("autopilot family", ("autopilot", "family"))):
        seen = sorted({v for fl in flights if (v := _identity(fl, path)) is not None})
        if len(seen) > 1:
            reasons.append(f"{label} identity differs across flights: {', '.join(map(str, seen))}")

    # Compatible configuration: the autopilot's recorded failsafe/EKF settings
    # must match, or the flights were not flown under the same test conditions.
    cfgs = {json.dumps(c, sort_keys=True) for fl in flights
            if (c := _identity(fl, ("autopilot", "harness_settings_readback"))) is not None}
    if len(cfgs) > 1:
        reasons.append("autopilot configuration (recorded settings) differs across flights")

    # Baseline control.
    base = by_scenario.get("S0", [])
    if not base:
        reasons.append("baseline S0 is missing; no clean hold to read the attacks against")
    elif not all(r.verdict == "PASS" for _, r in base):
        reasons.append("baseline S0 did not hold cleanly; the control failed")

    # Completeness, per scenario.
    for key in ALL_KEYS:
        pairs = by_scenario.get(key, [])
        if not pairs:
            reasons.append(f"scenario {key} is missing")
            continue
        ids = [_flight_id(fl) for fl, _ in pairs]
        dups = _dupes(ids)
        if dups:
            reasons.append(f"scenario {key} has duplicate replicate ids: {', '.join(map(str, dups))}")
        n = len(set(ids))
        if require_replicates is not None and n != require_replicates:
            reasons.append(f"scenario {key} has {n} replicates, expected {require_replicates}")
        nd = [r for _, r in pairs if r.verdict == "NO_DATA"]
        if nd:
            why = ", ".join(sorted({r.evidence for r in nd if r.evidence != "OK"})) or "unscored"
            reasons.append(f"scenario {key} could not be scored on "
                           f"{len(nd)} of {len(pairs)} replicates ({why})")
    return reasons


def scope_notes_for(autopilot: dict) -> list[str]:
    """Limits on what a grade covers, read from the recorded autopilot identity."""
    notes = []
    if autopilot.get("second_receiver") and autopilot.get("fault_receivers", "first") != "all":
        notes.append(
            "faults reached receiver 1 of 2: this grade covers a faulty receiver, not "
            "interference that reaches both receivers; fly --fault-receivers all for that")
    return notes


def build_scorecard(flights: list[Flight], *, vehicle: str, autopilot: dict,
                    require_replicates: int | None = None) -> Scorecard:
    """Score every recorded flight and assemble the grade, or withhold it."""
    by_scenario: dict[str, list[tuple[Flight, VehicleResponse]]] = {}
    for fl in flights:
        key = fl.header.get("arm", "?")
        try:
            crit = criteria_for(key)
        except KeyError:
            continue
        r = score_response(fl, onset_s=TIMING.injection_s, fault_clears_s=FAULT_CLEARS_S,
                           end_s=TIMING.end_s, criteria=crit)
        by_scenario.setdefault(key, []).append((fl, r))

    reasons = _gate(flights, by_scenario, require_replicates)

    results = [_aggregate(k, [r for _, r in by_scenario.get(k, [])]) for k in ALL_KEYS]
    threat_results = [r for r in results if r.key in THREAT_KEYS]
    points = sum(r.points for r in threat_results)
    any_fail = any(r.verdict == "FAIL" for r in threat_results)
    scored_all = all(r.verdict != "NO_DATA" for r in threat_results)

    base = by_scenario.get("S0", [])
    valid = bool(base) and all(r.verdict == "PASS" for _, r in base)

    if reasons or not scored_all:
        if not reasons:
            reasons = ["one or more threat scenarios could not be scored"]
        grade = "withheld"
    else:
        grade = _grade(points, any_fail)

    excursions = [r.worst_excursion_m for r in threat_results if r.worst_excursion_m is not None]
    return Scorecard(
        suite=SUITE_VERSION,
        suite_sha256=(flights[0].header.get("campaign", {}).get("sha256", "") if flights else ""),
        grade=grade, grading_version=GRADING_VERSION, withheld_reasons=reasons,
        score_points=points, max_points=MAX_POINTS, valid=valid,
        headline_excursion_m=max(excursions) if excursions else None,
        vehicle=vehicle, autopilot=autopilot, scenarios=results,
        scope_notes=scope_notes_for(autopilot))
