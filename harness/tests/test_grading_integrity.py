# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 SWORT LLC
"""Regression tests for Milestone 1: trustworthy assessments and grading.

Each test encodes a confirmed defect from the correctness review. They are
written against the intended corrected behaviour: missing evidence must never
become a favourable result, the grade must be withheld with a specific reason
when the run is incomplete or inconsistent, and a mode change is not by itself
a contained failsafe.
"""

from __future__ import annotations

import math

import pytest

from gnss_fault_harness.params import METRES_PER_DEGREE
from gnss_fault_harness.record import Flight, Tick
from gnss_fault_harness.response import VehicleResponse, score_response
from gnss_fault_harness.scenarios import FAULT_CLEARS_S, TIMING, criteria_for
from gnss_fault_harness.scorecard import build_scorecard

HOME = (-35.363261, 149.165230)
ON, CLR, END = TIMING.injection_s, FAULT_CLEARS_S, TIMING.end_s


def _at(n_m, e_m):
    return (HOME[0] + n_m / METRES_PER_DEGREE,
            HOME[1] + e_m / (METRES_PER_DEGREE * math.cos(math.radians(HOME[0]))))


def flight(key, *, excursion=0.0, est_err=0.0, truth=True, truth_during=True,
           mode_during="GUIDED", ekf=0.05, flight_id=0, end=END, onset=ON, clears=CLR,
           summary_error=None, campaign_sha="sha-A", ap_sha="ap-A", recover=True,
           ages=0.05, settings=None):
    """Build one hold flight with fine control over what evidence is present."""
    ticks = []
    t = 20.0
    while t <= end + 1e-9:
        during = onset <= t < clears
        after = t >= clears
        exc = excursion if during else (excursion if (after and not recover) else 0.0)
        tn, te = _at(exc, 0.0)
        en, ee = _at(exc + est_err if during else exc, 0.0)
        tk = Tick(t_s=round(t, 2), armed=True, mode=(mode_during if during else "GUIDED"),
                  fix_type=3, num_sv=10, est_lat_deg=en, est_lon_deg=ee, est_rel_alt_m=20.0,
                  est_age_s=ages, ekf_pos_horiz_variance=(ekf if during else 0.05), ekf_age_s=ages,
                  fault_active=during, rx_age_s=ages)
        if truth and not (during and not truth_during):
            tk.truth_lat_deg, tk.truth_lon_deg, tk.truth_age_s = tn, te, ages
        ticks.append(tk)
        t += 0.1
    autopilot = {"binary_sha256": ap_sha, "family": "ardupilot-sim-gps1"}
    if settings is not None:
        autopilot["harness_settings_readback"] = settings
    header = {"arm": key, "flight": {"id": flight_id},
              "campaign": {"sha256": campaign_sha, "timing": {"arm_time_s": 20.0}},
              "autopilot": autopilot}
    return Flight(header, ticks, {"error": summary_error})


def resp(key, **kw):
    return score_response(flight(key, **kw), onset_s=ON, fault_clears_s=CLR, end_s=END,
                          criteria=criteria_for(key))


def nodata_resp(key, fid=1):
    return VehicleResponse(scenario=key, flight_id=fid, verdict="NO_DATA", evidence="INCOMPLETE",
                           excursion_m=None, max_excursion_m=None, est_error_pre_m=None,
                           est_error_peak_m=None, ekf_peak_ratio=None, mode_changed=False,
                           mode_after=None, mode_change_latency_s=None, entered_recovery=False,
                           contained=None, recovered=None, recovery_excursion_m=None,
                           hold_alt_m=None)


# ---- score_response: missing evidence stays unavailable -----------------------

def test_missing_ground_truth_during_event_is_no_data_not_contained():
    r = resp("S4", excursion=50.0, truth_during=False)
    assert r.verdict == "NO_DATA"
    assert r.evidence in ("NO_GROUND_TRUTH", "INCOMPLETE")
    assert r.excursion_m is None            # never a favourable "0 m"


def test_truncated_record_is_no_data():
    r = resp("S4", excursion=50.0, end=70.0)   # recording ends long before end_s
    assert r.verdict == "NO_DATA"
    assert r.evidence == "INCOMPLETE"


def test_errored_record_is_no_data():
    r = resp("S4", excursion=50.0, summary_error="stream timeout")
    assert r.verdict == "NO_DATA"
    assert r.evidence == "INCOMPLETE"


def test_zero_excursion_with_real_truth_is_a_real_zero():
    r = resp("S3", excursion=0.1)
    assert r.verdict == "PASS" and r.excursion_m == pytest.approx(0.1, abs=0.2)


def test_no_recovery_window_leaves_recovery_unknown():
    r = resp("S4", excursion=3.0, clears=END)   # fault never clears before end
    assert r.recovered is None                  # not False, not "recovered"


# ---- mode change is not a contained failsafe ---------------------------------

def test_unrelated_mode_change_is_not_counted_as_recovery():
    # S4 does not expect a failsafe; a jump past the fail line must FAIL even if
    # the mode changed to something unrelated.
    r = resp("S4", excursion=50.0, mode_during="AUTO", recover=False)
    assert r.mode_changed is True
    assert r.entered_recovery is False
    assert r.verdict == "FAIL"              # not softened to WARN


def test_failsafe_expected_scenario_needs_a_recovery_mode():
    # S1 expects a failsafe. A change to a non-recovery mode is not containment.
    bad = resp("S1", excursion=60.0, mode_during="AUTO", recover=False)
    assert bad.entered_recovery is False and bad.verdict == "FAIL"
    good = resp("S1", excursion=60.0, mode_during="LAND", recover=False)
    assert good.entered_recovery is True and good.verdict in ("PASS", "WARN")


# ---- scorecard: NO_DATA must not hide behind PASS ----------------------------

def test_no_data_replicate_is_not_hidden_behind_pass():
    from gnss_fault_harness.scorecard import _aggregate
    good = resp("S4", excursion=3.0)
    agg = _aggregate("S4", [good, nodata_resp("S4")])
    assert agg.verdict == "NO_DATA"          # the incomplete replicate shows


# ---- scorecard: grade is withheld with a specific reason ---------------------

def _full_run(_settings=None, **over):
    """A complete, valid 3-replicate run that should grade."""
    flights = []
    spec = {"S0": dict(excursion=0.3), "S1": dict(excursion=60.0, mode_during="LAND", recover=False),
            "S2": dict(excursion=60.0, mode_during="LAND", recover=False),
            "S3": dict(excursion=0.1), "S4": dict(excursion=50.0, recover=False),
            "S5": dict(excursion=120.0, recover=False), "S6": dict(excursion=120.0, recover=False),
            "S7": dict(excursion=60.0, mode_during="LAND", recover=False)}
    spec.update(over)
    for key, kw in spec.items():
        for fid in range(3):
            flights.append(flight(key, flight_id=fid, settings=_settings, **kw))
    return flights


def test_complete_valid_run_grades():
    card = build_scorecard(_full_run(), vehicle="t", autopilot={}, require_replicates=3)
    assert card.grade in ("A", "B", "C", "D", "F")
    assert card.withheld_reasons == []


def test_seven_s1_without_baseline_is_withheld():
    flights = [flight("S1", flight_id=i, excursion=5.0, mode_during="LAND") for i in range(7)]
    card = build_scorecard(flights, vehicle="t", autopilot={})
    assert card.grade == "withheld"
    assert any("baseline" in r.lower() or "S0" in r for r in card.withheld_reasons)


def test_duplicate_replicate_ids_are_withheld():
    flights = _full_run()
    flights.append(flight("S4", flight_id=0, excursion=50.0, recover=False))  # duplicate id
    card = build_scorecard(flights, vehicle="t", autopilot={}, require_replicates=3)
    assert card.grade == "withheld"
    assert any("duplicate" in r.lower() for r in card.withheld_reasons)


def test_missing_scenario_is_withheld():
    flights = [f for f in _full_run() if f.header["arm"] != "S5"]
    card = build_scorecard(flights, vehicle="t", autopilot={}, require_replicates=3)
    assert card.grade == "withheld"
    assert any("S5" in r or "missing" in r.lower() for r in card.withheld_reasons)


def test_missing_replicate_is_withheld():
    flights = [f for f in _full_run() if not (f.header["arm"] == "S5" and f.header["flight"]["id"] == 2)]
    card = build_scorecard(flights, vehicle="t", autopilot={}, require_replicates=3)
    assert card.grade == "withheld"
    assert any("replicate" in r.lower() for r in card.withheld_reasons)


def test_mixed_identities_are_withheld():
    flights = _full_run()
    flights.append(flight("S4", flight_id=9, excursion=50.0, campaign_sha="sha-B", recover=False))
    card = build_scorecard(flights, vehicle="t", autopilot={}, require_replicates=3)
    assert card.grade == "withheld"
    assert any("campaign" in r.lower() or "identit" in r.lower() for r in card.withheld_reasons)


def test_mixed_configuration_is_withheld():
    # Same campaign and autopilot, but one flight was flown with a different
    # recorded failsafe/EKF configuration: not the same test conditions.
    flights = _full_run(_settings={"FS_EKF_THRESH": 0.8})
    flights = [f for f in flights if not (f.header["arm"] == "S4" and f.header["flight"]["id"] == 2)]
    flights.append(flight("S4", flight_id=2, excursion=50.0, recover=False,
                          settings={"FS_EKF_THRESH": 1.2}))
    card = build_scorecard(flights, vehicle="t", autopilot={}, require_replicates=3)
    assert card.grade == "withheld"
    assert any("configuration" in r.lower() for r in card.withheld_reasons)


def test_incomplete_replicate_withholds_the_grade():
    flights = _full_run()
    # corrupt one S5 replicate: lose ground truth during the event
    flights = [f for f in flights if not (f.header["arm"] == "S5" and f.header["flight"]["id"] == 1)]
    flights.append(flight("S5", flight_id=1, excursion=120.0, truth_during=False, recover=False))
    card = build_scorecard(flights, vehicle="t", autopilot={}, require_replicates=3)
    assert card.grade == "withheld"
