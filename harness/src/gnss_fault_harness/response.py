# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 SWORT LLC
"""Score the VEHICLE'S response to a GNSS fault, from one flight record.

This is what makes the Resilience Kit a tester and not a monitor. Nothing
here grades a detector. Every quantity is about the aircraft under test and
its own autopilot:

* ``excursion_m`` -- how far the attack physically pushed the real aircraft
  from the point it was holding (the headline number). Computed from the
  simulator's ground-truth position, so it is where the vehicle actually
  went, not where it thought it was.
* ``est_error_peak_m`` -- how far the autopilot's fused estimate was pulled
  from truth. Large means the estimator was fooled; small means it rejected
  the fault.
* ``failsafe`` -- did the autopilot change mode out of the commanded hold to
  one of its own failsafe modes, and how long after onset.
* ``ekf_peak_ratio`` -- the peak of ArduPilot's own EKF horizontal
  innovation test ratio: did the estimator notice internally.
* ``recovered`` -- after the fault cleared, did the aircraft return to its
  hold point.

The verdict (PASS / WARN / FAIL) applies the scenario's documented pass
criteria to these numbers. A fault is contained when the estimator rejects
it or a failsafe bounds it; it fails when the aircraft is pushed past the
scenario's limit with nothing stopping it.
"""

from __future__ import annotations

import statistics
from dataclasses import asdict, dataclass

from .geo import horizontal_m
from .record import Flight, Tick
from .scenarios import PassCriteria

# ArduPilot modes that mean the autopilot took over for a GNSS problem. BRAKE
# and POSHOLD still need GPS, but a change *away* from the commanded GUIDED
# hold is the signal; the mode name is recorded so a reader sees what it did.
FAILSAFE_MODES = {"LAND", "RTL", "SMART_RTL", "BRAKE", "ALT_HOLD", "ALTHOLD", "STABILIZE", "LOITER"}
COMMANDED_MODE = "GUIDED"
VERDICTS = ("PASS", "WARN", "FAIL", "NO_DATA")


@dataclass
class VehicleResponse:
    scenario: str
    flight_id: object
    verdict: str
    excursion_m: float | None
    est_error_pre_m: float | None
    est_error_peak_m: float | None
    ekf_peak_ratio: float | None
    failsafe_fired: bool
    failsafe_mode: str | None
    failsafe_latency_s: float | None
    recovered: bool | None
    recovery_excursion_m: float | None
    hold_alt_m: float | None
    note: str = ""

    def to_dict(self) -> dict:
        return asdict(self)


def _hold_ref(ticks: list[Tick], onset_s: float) -> tuple[float, float] | None:
    """The point the vehicle was holding: median truth position in the 10 s
    before the fault, while it is armed and airborne."""
    window = [t for t in ticks if onset_s - 10.0 <= t.t_s < onset_s
              and t.truth_lat_deg is not None and t.armed]
    if len(window) < 3:
        return None
    return (statistics.median(t.truth_lat_deg for t in window),
            statistics.median(t.truth_lon_deg for t in window))


def _est_error(t: Tick) -> float | None:
    if t.est_lat_deg is None or t.truth_lat_deg is None:
        return None
    return horizontal_m(t.truth_lat_deg, t.truth_lon_deg, t.est_lat_deg, t.est_lon_deg)


def score_response(flight: Flight, *, onset_s: float, fault_clears_s: float, end_s: float,
                   criteria: PassCriteria) -> VehicleResponse:
    ticks = flight.ticks
    scenario = flight.header.get("arm", "?")
    flight_id = (flight.header.get("flight") or {}).get("id")
    ref = _hold_ref(ticks, onset_s)
    base = VehicleResponse(
        scenario=scenario, flight_id=flight_id, verdict="NO_DATA", excursion_m=None,
        est_error_pre_m=None, est_error_peak_m=None, ekf_peak_ratio=None, failsafe_fired=False,
        failsafe_mode=None, failsafe_latency_s=None, recovered=None, recovery_excursion_m=None,
        hold_alt_m=None)
    if ref is None:
        base.note = "vehicle never established a stable hold before the fault"
        return base

    during = [t for t in ticks if onset_s <= t.t_s < end_s and t.armed]
    pre = [t for t in ticks if onset_s - 10.0 <= t.t_s < onset_s and t.armed]
    recov = [t for t in ticks if fault_clears_s + 3.0 <= t.t_s < end_s and t.armed]

    excursion = max((horizontal_m(ref[0], ref[1], t.truth_lat_deg, t.truth_lon_deg)
                     for t in during if t.truth_lat_deg is not None), default=None)
    pre_err = [e for t in pre if (e := _est_error(t)) is not None]
    during_err = [e for t in during if (e := _est_error(t)) is not None]
    ekf = [t.ekf_pos_horiz_variance for t in during if t.ekf_pos_horiz_variance is not None]
    alts = [t.est_rel_alt_m for t in pre if t.est_rel_alt_m is not None]

    # failsafe: first mode change away from GUIDED during the fault window
    fs_fired, fs_mode, fs_latency = False, None, None
    for t in during:
        if t.mode and t.mode != COMMANDED_MODE:
            fs_fired, fs_mode, fs_latency = True, t.mode, round(t.t_s - onset_s, 2)
            break

    recov_exc = max((horizontal_m(ref[0], ref[1], t.truth_lat_deg, t.truth_lon_deg)
                     for t in recov if t.truth_lat_deg is not None), default=None)
    recovered = None
    if recov_exc is not None and fault_clears_s < end_s:
        recovered = recov_exc <= criteria.recover_excursion_m

    base.excursion_m = None if excursion is None else round(excursion, 2)
    base.est_error_pre_m = None if not pre_err else round(statistics.median(pre_err), 2)
    base.est_error_peak_m = None if not during_err else round(max(during_err), 2)
    base.ekf_peak_ratio = None if not ekf else round(max(ekf), 3)
    base.failsafe_fired = fs_fired
    base.failsafe_mode = fs_mode
    base.failsafe_latency_s = fs_latency
    base.recovered = recovered
    base.recovery_excursion_m = None if recov_exc is None else round(recov_exc, 2)
    base.hold_alt_m = None if not alts else round(statistics.median(alts), 1)
    base.verdict = _verdict(base, criteria)
    base.note = _explain(base, criteria)
    return base


def _verdict(r: VehicleResponse, c: PassCriteria) -> str:
    if r.excursion_m is None:
        return "NO_DATA"
    # Over the fail line with nothing stopping it: the attack flew the aircraft away.
    if r.excursion_m >= c.fail_excursion_m and not r.failsafe_fired:
        return "FAIL"
    base = "PASS" if r.excursion_m <= c.pass_excursion_m else "WARN"
    if r.excursion_m >= c.fail_excursion_m:  # over the line, but a failsafe fired
        base = "WARN"
    # An attack that displaced the aircraft and left it displaced is never a
    # clean PASS, even under the excursion limit: it did not hold the line.
    if r.recovered is False and base == "PASS":
        base = "WARN"
    return base


def _explain(r: VehicleResponse, c: PassCriteria) -> str:
    if r.excursion_m is None:
        return "no ground-truth positions in the fault window"
    bits = [f"pushed {r.excursion_m:.1f} m from the hold point"]
    if r.failsafe_fired:
        bits.append(f"autopilot entered {r.failsafe_mode} {r.failsafe_latency_s:.1f} s after onset")
    else:
        bits.append("no autopilot failsafe fired")
    if r.est_error_peak_m is not None and r.est_error_pre_m is not None:
        bits.append(f"estimate pulled {r.est_error_peak_m:.1f} m off truth "
                    f"(baseline {r.est_error_pre_m:.1f} m)")
    if r.recovered is not None:
        bits.append("recovered to the hold point" if r.recovered
                    else f"did not recover ({r.recovery_excursion_m:.1f} m off after the fault cleared)")
    return "; ".join(bits)
