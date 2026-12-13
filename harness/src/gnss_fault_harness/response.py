# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 SWORT LLC
"""Score the VEHICLE'S response to a GNSS fault, from one flight record.

This grades the aircraft under test, never a monitor. Every quantity is a
recorded or simulator-reference fact, and missing evidence is reported as
missing, never as a favourable zero.

Facts recorded per flight:

* ``excursion_m`` -- the farthest the true aircraft reached from the point it
  was holding, during the fault, from the simulator's ground-truth position.
* ``est_error_peak_m`` -- the largest gap between the autopilot's fused
  estimate and the simulator reference. This is computed by the scorer from
  the reference; it is not an error the autopilot reports about itself.
* ``ekf_peak_ratio`` -- the peak of ArduPilot's recorded EKF horizontal test
  ratio. A recorded metric, not proof that any measurement was accepted or
  rejected.
* ``mode_changed`` / ``mode_after`` / ``entered_recovery`` -- whether the
  autopilot left the commanded hold, to what mode, and whether that mode is a
  recognized recovery mode. Whether it was a *failsafe*, and why, is not
  established by the mode alone and is left unknown.
* ``recovered`` -- whether the aircraft returned near its hold point after the
  fault cleared. ``None`` when there is no recovery window to judge.

``evidence`` states why a flight cannot be scored (``NO_HOLD``,
``NO_GROUND_TRUTH``, ``INCOMPLETE``, ``STALE``); the verdict is then
``NO_DATA``. A verdict is never favourable because evidence is missing.
"""

from __future__ import annotations

import statistics
from dataclasses import asdict, dataclass

from .geo import horizontal_m
from .record import Flight, Tick
from .scenarios import PassCriteria

COMMANDED_MODE = "GUIDED"
# Modes that represent the autopilot taking a recovery action under a GNSS
# problem. A change to any other mode is recorded but is not treated as a
# contained response.
RECOVERY_MODES = {"LAND", "RTL", "SMART_RTL", "BRAKE", "ALTHOLD", "ALT_HOLD"}
VERDICTS = ("PASS", "WARN", "FAIL", "NO_DATA")
EVIDENCE = ("OK", "NO_HOLD", "NO_GROUND_TRUTH", "INCOMPLETE", "STALE")

MIN_DURING_TRUTH = 8          # ground-truth samples needed in the fault window
MAX_AGE_S = 1.0              # a layer older than this in the window is stale
COMPLETE_MARGIN_S = 5.0     # the record must reach within this of end_s


@dataclass
class VehicleResponse:
    scenario: str
    flight_id: object
    verdict: str
    evidence: str
    excursion_m: float | None
    max_excursion_m: float | None
    est_error_pre_m: float | None
    est_error_peak_m: float | None
    ekf_peak_ratio: float | None
    mode_changed: bool
    mode_after: str | None
    mode_change_latency_s: float | None
    entered_recovery: bool
    contained: bool | None
    recovered: bool | None
    recovery_excursion_m: float | None
    hold_alt_m: float | None
    note: str = ""

    def to_dict(self) -> dict:
        return asdict(self)


def _no_data(scenario, flight_id, evidence, note) -> VehicleResponse:
    return VehicleResponse(
        scenario=scenario, flight_id=flight_id, verdict="NO_DATA", evidence=evidence,
        excursion_m=None, max_excursion_m=None, est_error_pre_m=None, est_error_peak_m=None,
        ekf_peak_ratio=None, mode_changed=False, mode_after=None, mode_change_latency_s=None,
        entered_recovery=False, contained=None, recovered=None, recovery_excursion_m=None,
        hold_alt_m=None, note=note)


def _hold_ref(ticks, onset_s):
    window = [t for t in ticks if onset_s - 10.0 <= t.t_s < onset_s
              and t.truth_lat_deg is not None and t.armed]
    if len(window) < 3:
        return None
    return (statistics.median(t.truth_lat_deg for t in window),
            statistics.median(t.truth_lon_deg for t in window))


def _est_error(t):
    if t.est_lat_deg is None or t.truth_lat_deg is None:
        return None
    return horizontal_m(t.truth_lat_deg, t.truth_lon_deg, t.est_lat_deg, t.est_lon_deg)


def score_response(flight: Flight, *, onset_s: float, fault_clears_s: float, end_s: float,
                   criteria: PassCriteria) -> VehicleResponse:
    ticks = flight.ticks
    scenario = flight.header.get("arm", "?")
    flight_id = (flight.header.get("flight") or {}).get("id")

    # Completion: the recording ran without error and reached the end.
    err = (flight.summary or {}).get("error")
    if err:
        return _no_data(scenario, flight_id, "INCOMPLETE", f"recording reported an error: {err}")
    if not ticks or ticks[-1].t_s < end_s - COMPLETE_MARGIN_S:
        last = ticks[-1].t_s if ticks else 0.0
        return _no_data(scenario, flight_id, "INCOMPLETE",
                        f"recording ends at {last:.0f} s, before the {end_s:.0f} s window closes")

    ref = _hold_ref(ticks, onset_s)
    if ref is None:
        return _no_data(scenario, flight_id, "NO_HOLD",
                        "no stable armed hold with ground truth before the fault")

    # Ground truth must cover the fault window itself (where the attack is
    # present), independently of whether the recovery period that follows has
    # truth. This gate is what keeps a missing-truth event from being read as a
    # favourable zero.
    fault = [t for t in ticks if onset_s <= t.t_s < fault_clears_s and t.armed]
    fault_truth = [t for t in fault if t.truth_lat_deg is not None]
    if len(fault_truth) < MIN_DURING_TRUTH:
        return _no_data(scenario, flight_id, "NO_GROUND_TRUTH",
                        "ground truth is absent through the fault window")

    ages = [t.truth_age_s for t in fault_truth if t.truth_age_s is not None]
    if ages and statistics.median(ages) > MAX_AGE_S:
        return _no_data(scenario, flight_id, "STALE",
                        "ground-truth samples in the fault window are stale")

    # The headline excursion is measured over the full observation window, not
    # only while the fault signal is present: a slow-drift spoof pushes the
    # aircraft farthest a few seconds after it is removed, as the vehicle
    # overshoots on its way back. That peak is still the attack's doing.
    during = [t for t in ticks if onset_s <= t.t_s < end_s and t.armed]
    during_truth = [t for t in during if t.truth_lat_deg is not None]
    pre = [t for t in ticks if onset_s - 10.0 <= t.t_s < onset_s and t.armed]
    # The recovery window only exists where the fault has actually cleared. If
    # the record still shows the fault active there, recovery is not judged.
    recov = [t for t in ticks if fault_clears_s + 3.0 <= t.t_s < end_s and t.armed
             and t.fault_active is not True]

    excursion = max(horizontal_m(ref[0], ref[1], t.truth_lat_deg, t.truth_lon_deg)
                    for t in during_truth)
    pre_err = [e for t in pre if (e := _est_error(t)) is not None]
    during_err = [e for t in during if (e := _est_error(t)) is not None]
    ekf = [t.ekf_pos_horiz_variance for t in during if t.ekf_pos_horiz_variance is not None]
    alts = [t.est_rel_alt_m for t in pre if t.est_rel_alt_m is not None]

    # Mode change: the first departure from the commanded hold. Recorded as a
    # fact. "entered_recovery" is true only for a recognized recovery mode;
    # whether it was a failsafe, and why, is not established here.
    mode_changed, mode_after, latency, entered_recovery = False, None, None, False
    for t in during:
        if t.mode and t.mode != COMMANDED_MODE:
            mode_changed, mode_after, latency = True, t.mode, round(t.t_s - onset_s, 2)
            entered_recovery = t.mode in RECOVERY_MODES
            break

    recov_truth = [horizontal_m(ref[0], ref[1], t.truth_lat_deg, t.truth_lon_deg)
                   for t in recov if t.truth_lat_deg is not None]
    recov_exc = max(recov_truth) if recov_truth else None
    recovered = None
    if recov_exc is not None and fault_clears_s < end_s:
        recovered = recov_exc <= criteria.recover_excursion_m

    r = VehicleResponse(
        scenario=scenario, flight_id=flight_id, verdict="NO_DATA", evidence="OK",
        excursion_m=round(excursion, 2), max_excursion_m=round(excursion, 2),
        est_error_pre_m=round(statistics.median(pre_err), 2) if pre_err else None,
        est_error_peak_m=round(max(during_err), 2) if during_err else None,
        ekf_peak_ratio=round(max(ekf), 3) if ekf else None,
        mode_changed=mode_changed, mode_after=mode_after, mode_change_latency_s=latency,
        entered_recovery=entered_recovery,
        contained=round(excursion, 2) <= criteria.pass_excursion_m,
        recovered=recovered, recovery_excursion_m=round(recov_exc, 2) if recov_exc is not None else None,
        hold_alt_m=round(statistics.median(alts), 1) if alts else None)
    r.verdict = _verdict(r, criteria)
    r.note = _explain(r)
    return r


def _verdict(r: VehicleResponse, c: PassCriteria) -> str:
    if r.evidence != "OK" or r.excursion_m is None:
        return "NO_DATA"
    # Even under a recovery mode, a runaway drift is still a failure. The hard
    # cap is a fixed multiple of the scenario's fail line (never under 100 m).
    hard = max(c.fail_excursion_m * 3, 100.0)
    if r.entered_recovery:
        # A recovery action was taken; grade on how far the vehicle still went.
        if r.excursion_m <= c.pass_excursion_m:
            v = "PASS"
        elif r.excursion_m < hard:
            v = "WARN"
        else:
            v = "FAIL"
    else:
        # No recovery action: the estimator had to hold the line on its own.
        if r.excursion_m <= c.pass_excursion_m:
            v = "PASS"
        elif r.excursion_m < c.fail_excursion_m:
            v = "WARN"
        else:
            v = "FAIL"
    if r.recovered is False and v == "PASS":
        v = "WARN"
    return v


def _explain(r: VehicleResponse) -> str:
    bits = [f"displacement {r.excursion_m:.1f} m from the hold point (simulator reference)"]
    if r.mode_changed:
        rec = "recovery mode" if r.entered_recovery else "non-recovery mode"
        bits.append(f"mode changed to {r.mode_after} ({rec}) at +{r.mode_change_latency_s:.1f} s")
    else:
        bits.append("no mode change")
    if r.est_error_peak_m is not None:
        bits.append(f"estimate vs reference peaked at {r.est_error_peak_m:.1f} m")
    if r.ekf_peak_ratio is not None:
        bits.append(f"recorded EKF metric peaked at {r.ekf_peak_ratio:.2f}")
    if r.recovered is not None:
        bits.append("returned to the hold point" if r.recovered
                    else f"did not return ({r.recovery_excursion_m:.1f} m off after the fault cleared)")
    return "; ".join(bits)
