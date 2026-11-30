# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 SWORT LLC
"""Aggregate per-flight vehicle responses into a resilience scorecard and grade.

The grade is intentionally simple and conservative, so a club and a customer
read it the same way. Each of the seven threat scenarios (S1-S7) scores 2 for
PASS, 1 for WARN, 0 for FAIL, taking the worst flight as the scenario's
result. The baseline S0 is a control: if the vehicle cannot hold station
cleanly with no fault, the run is marked invalid rather than graded, because
nothing downstream would mean anything.
"""

from __future__ import annotations

import statistics
from dataclasses import asdict, dataclass, field

from . import __version__
from .record import Flight
from .response import VehicleResponse, score_response
from .scenarios import FAULT_CLEARS_S, SUITE_VERSION, TIMING, by_key, criteria_for

POINTS = {"PASS": 2, "WARN": 1, "FAIL": 0, "NO_DATA": 0}
THREAT_KEYS = ("S1", "S2", "S3", "S4", "S5", "S6", "S7")
MAX_POINTS = 2 * len(THREAT_KEYS)


@dataclass
class ScenarioResult:
    key: str
    name: str
    threat: str
    verdict: str
    points: int
    worst_excursion_m: float | None
    failsafe_rate: str
    flights: list[dict]
    summary: str

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class Scorecard:
    suite: str
    suite_sha256: str
    grade: str
    score_points: int
    max_points: int
    valid: bool
    headline_excursion_m: float | None
    vehicle: str
    autopilot: dict
    scenarios: list[ScenarioResult]
    harness_version: str = field(default=__version__)

    def to_dict(self) -> dict:
        d = asdict(self)
        return d


def _aggregate(key: str, responses: list[VehicleResponse]) -> ScenarioResult:
    s = by_key(key)
    if not responses:
        return ScenarioResult(key, s.name, s.threat, "NO_DATA", 0, None, "0/0", [],
                              "no flights recorded for this scenario")
    order = {"NO_DATA": 0, "PASS": 1, "WARN": 2, "FAIL": 3}
    worst = max(responses, key=lambda r: order[r.verdict])
    excursions = [r.excursion_m for r in responses if r.excursion_m is not None]
    fs = sum(1 for r in responses if r.failsafe_fired)
    summary = worst.note
    return ScenarioResult(
        key=key, name=s.name, threat=s.threat, verdict=worst.verdict,
        points=POINTS[worst.verdict],
        worst_excursion_m=max(excursions) if excursions else None,
        failsafe_rate=f"{fs}/{len(responses)}",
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


def build_scorecard(flights: list[Flight], *, vehicle: str, autopilot: dict) -> Scorecard:
    """Score every recorded flight and assemble the grade."""
    by_scenario: dict[str, list[VehicleResponse]] = {}
    for fl in flights:
        key = fl.header.get("arm", "?")
        try:
            crit = criteria_for(key)
        except KeyError:
            continue
        r = score_response(fl, onset_s=TIMING.injection_s, fault_clears_s=FAULT_CLEARS_S,
                           end_s=TIMING.end_s, criteria=crit)
        by_scenario.setdefault(key, []).append(r)

    baseline = by_scenario.get("S0", [])
    valid = bool(baseline) and all(r.verdict == "PASS" for r in baseline)

    results = [_aggregate(k, by_scenario.get(k, [])) for k in ("S0",) + THREAT_KEYS]
    threat_results = [r for r in results if r.key in THREAT_KEYS]
    points = sum(r.points for r in threat_results)
    any_fail = any(r.verdict == "FAIL" for r in threat_results)
    scored = {r.key for r in threat_results if r.verdict != "NO_DATA"}
    grade = _grade(points, any_fail) if valid and len(scored) == len(THREAT_KEYS) else "incomplete"

    excursions = [r.worst_excursion_m for r in threat_results if r.worst_excursion_m is not None]
    return Scorecard(
        suite=SUITE_VERSION, suite_sha256=flights[0].header.get("campaign", {}).get("sha256", "")
        if flights else "", grade=grade, score_points=points, max_points=MAX_POINTS,
        valid=valid, headline_excursion_m=max(excursions) if excursions else None,
        vehicle=vehicle, autopilot=autopilot, scenarios=results)
