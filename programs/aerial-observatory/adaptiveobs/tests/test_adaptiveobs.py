# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 SWORT LLC
"""Interfaces, constraint boundaries, the truth firewall and experiment integrity."""

from __future__ import annotations

import ast
import json
import math
from pathlib import Path

import pytest

pytest.importorskip("numpy")

from adaptiveobs import navquality, schemas as S
from adaptiveobs.constraints import ConstraintChecker
from adaptiveobs.coordinator import CONFIGS
from adaptiveobs.evalharness import experiment as X, replay, scenarios
from adaptiveobs.site import Site

PKG = Path(X.__file__).resolve().parent.parent
P = X.load_protocol()
SITE = Site.from_protocol(P)
OPERATIONAL = ("schemas", "site", "pod", "navquality", "constraints", "planner", "coordinator")


def nq(**kw):
    base = dict(t_s=1.0, frame="f", source="s", provenance="simulation", valid=True, age_s=0.2,
                h_sigma_m=0.4, ekf_pos_horiz_variance=0.01, fix_type=3, num_sv=12)
    base.update(kw)
    return S.NavigationQuality(**base)


def req(action="repeat_segment", line=2, tiles=(3, 4, 5), t=10.0, exp=130.0):
    return S.ObservationRequest(
        request_id="r1", t_s=t, action=action, requested_measurement="m", scientific_reason="why",
        hypothesis="h", line=line, tiles=tiles, expected_benefit_tiles=1.0, benefit_basis="b",
        resource_estimate_m=1.0, expires_t_s=exp, alternatives=(), supporting_observations=())


def checker(nav_gate=True, approval="granted", supported=None, site=SITE, reserve=1000.0):
    return ConstraintChecker(site, P["limits"], P["nav_requirement"], reserve,
                             tuple(supported or P["aircraft"]["supported_actions"]), nav_gate, lambda r: approval)


def evaluate(c, r, **kw):
    args = dict(t_s=20.0, vehicle={"xy": (0.0, 120.0), "energy_remaining_m": 5000.0, "age_s": 0.1},
                nav=nq(), attempts={}, recovery_attempts=0, preauthorized_used=0)
    args.update(kw)
    return c.evaluate(r, **args)


# ---- the truth firewall -------------------------------------------------------

def test_operational_side_never_imports_the_evaluation_harness():
    for name in OPERATIONAL:
        tree = ast.parse((PKG / f"{name}.py").read_text())
        for node in ast.walk(tree):
            mods = []
            if isinstance(node, ast.Import):
                mods = [a.name for a in node.names]
            elif isinstance(node, ast.ImportFrom):
                mods = [node.module or ""] + [a.name for a in node.names]
            assert not any("evalharness" in m for m in mods), f"{name}.py imports the evaluation harness"


def test_nothing_crossing_to_the_operational_side_carries_truth():
    r = X.run_one(P, "F4", 1000, "D", keep_log=True)
    text = json.dumps(r["result"])
    for word in ("meets_requirement", "bias_m", "rmse_m", "true_h_error", "truth"):
        assert word not in text
    rp = replay.NavReplay(replay.default_archive(), "S5", 0, 300.0)
    assert not any(k.startswith("truth") or k.startswith("cmd_") or k == "fault_active" for k in rp.reported(320.0))


# ---- schemas ------------------------------------------------------------------

def test_navigation_quality_must_explain_what_is_missing_and_cannot_be_valid_without_uncertainty():
    with pytest.raises(S.SchemaError):
        nq(h_sigma_m=None)                                  # None with no reason
    with pytest.raises(S.SchemaError):
        nq(h_sigma_m=None, ekf_pos_horiz_variance=None,
           missing=("h_sigma_m: x", "ekf_pos_horiz_variance: x"))   # valid with no uncertainty at all
    ok = nq(ekf_pos_horiz_variance=None, missing=("ekf_pos_horiz_variance: not provided",))
    assert S.NavigationQuality.from_dict(ok.to_dict()) == ok


def test_measurement_needs_an_uncertainty_or_a_reason_never_neither():
    kw = dict(observation_id="o", raw_ref="r", calibration_ref="c", processing_version="v", quantity="q",
              units="m", value=1.0, status="simulated")
    with pytest.raises(S.SchemaError):
        S.MeasurementRecord(uncertainty=None, uncertainty_unavailable_reason=None, **kw)
    with pytest.raises(S.SchemaError):
        S.MeasurementRecord(uncertainty=0.1, uncertainty_unavailable_reason="x", **kw)


def test_a_decision_with_missing_information_cannot_be_an_acceptance():
    with pytest.raises(S.SchemaError):
        S.ConstraintDecision(request_id="r", t_s=0.0, accepted=True, reasons=("ok",), constraints_evaluated=(),
                             inputs=(), missing_information=("vehicle state",), approval_required=False,
                             approval="not_required", checker_version="v")


def test_a_segment_request_is_one_contiguous_run_from_the_fixed_action_list():
    with pytest.raises(S.SchemaError):
        req(tiles=(1, 3))
    with pytest.raises(S.SchemaError):
        req(action="fly_to_waypoint")


# ---- navigation quality -----------------------------------------------------------

def test_missing_navigation_information_is_handled_conservatively():
    assert navquality.meets(None, P["nav_requirement"])[0] is False
    empty = navquality.from_report(5.0, None, "none", "simulation")
    assert empty.valid is False and len(empty.missing) == 5
    r = P["nav_requirement"]
    assert navquality.meets(nq(h_sigma_m=r["max_h_sigma_m"]), r)[0] is True          # at the limit
    assert navquality.meets(nq(h_sigma_m=r["max_h_sigma_m"] + 0.01), r)[0] is False  # just over
    assert navquality.meets(nq(age_s=r["max_age_s"] + 0.1), r)[0] is False           # stale
    assert navquality.meets(nq(ekf_pos_horiz_variance=r["max_ekf_variance"] + 0.01), r)[0] is False


def test_slope_aware_acceptance_rescues_only_a_metric_accuracy_on_flat_ground():
    r = P["nav_requirement"]
    assert navquality.meets_for_measurement(nq(h_sigma_m=3.0), r, 0.01)[0] is True
    assert navquality.meets_for_measurement(nq(h_sigma_m=3.0), r, 0.05)[0] is False
    assert navquality.meets_for_measurement(nq(h_sigma_m=3.0), r, None)[0] is False
    assert navquality.meets_for_measurement(nq(ekf_pos_horiz_variance=2.0), r, 0.0)[0] is False


# ---- the independent constraint checker ---------------------------------------------

def test_checker_accepts_a_request_inside_every_limit():
    d = evaluate(checker(), req())
    assert d.accepted and d.approval == "not_required" and "energy_and_return_reserve" in d.constraints_evaluated


def test_energy_reserve_boundary():
    r, xy = req(), (0.0, 120.0)
    a, b, _ = SITE.run_track(2, (3, 4, 5), "nadir", xy)
    need = math.dist(xy, a) + math.dist(a, b) + math.dist(b, (0.0, 0.0))
    at = evaluate(checker(), r, vehicle={"xy": xy, "energy_remaining_m": need + 1000.0, "age_s": 0.1})
    under = evaluate(checker(), r, vehicle={"xy": xy, "energy_remaining_m": need + 999.0, "age_s": 0.1})
    assert at.accepted and not under.accepted and "reserve" in under.reasons[0]


def test_checker_rejects_missing_or_stale_inputs():
    c = checker()
    assert not evaluate(c, req(), vehicle=None).accepted
    d = evaluate(c, req(), vehicle={"xy": (0.0, 0.0), "energy_remaining_m": None, "age_s": 0.1})
    assert not d.accepted and "remaining-energy estimate" in d.missing_information
    assert not evaluate(c, req(), vehicle={"xy": (0.0, 0.0), "energy_remaining_m": 9e9, "age_s": 5.0}).accepted
    d = evaluate(c, req(), nav=None)
    assert not d.accepted and "navigation-quality record" in d.missing_information


def test_navigation_gate_only_applies_where_configured():
    bad = nq(h_sigma_m=4.0)
    assert not evaluate(checker(nav_gate=True), req(), nav=bad).accepted
    assert evaluate(checker(nav_gate=False), req(), nav=bad).accepted


def test_mission_boundary_attempt_limit_expiry_and_supported_actions():
    one_line = Site(**{**P["site"], "lines": 1})
    d = evaluate(checker(site=one_line), req(action="alt_geometry_segment", line=0), vehicle={
        "xy": (0.0, 0.0), "energy_remaining_m": 9e9, "age_s": 0.1})
    assert not d.accepted and any("outside the mission boundary" in x for x in d.reasons)
    d = evaluate(checker(), req(), attempts={(2, 4): P["limits"]["max_followups_per_tile"]})
    assert not d.accepted
    assert not evaluate(checker(), req(exp=15.0)).accepted                       # now is 20 s
    assert not evaluate(checker(supported=["continue_plan"]), req()).accepted


def test_operator_approval_is_required_for_the_alternative_geometry_and_fails_closed():
    r = req(action="alt_geometry_segment")
    assert evaluate(checker(approval="granted"), r).approval == "granted"
    d = evaluate(checker(approval="unavailable"), r)
    assert not d.accepted and d.approval == "unavailable"
    d = evaluate(checker(approval="unavailable"), req(), preauthorized_used=P["limits"]["preauthorized_repeats"])
    assert not d.accepted and d.approval_required


def test_recovery_attempts_are_bounded():
    r = req(action="instrument_recovery", line=None, tiles=())
    assert evaluate(checker(), r, recovery_attempts=0).accepted
    assert not evaluate(checker(), r, recovery_attempts=P["limits"]["max_recovery_attempts"]).accepted


# ---- experiment integrity ---------------------------------------------------------

def test_protocol_is_the_frozen_one():
    assert P["status"].startswith("FROZEN")
    assert P["_sha256"] == (PKG / "protocols" / "adaptive-observation-v1.sha256").read_text().split()[0]
    dev, ev = P["seeds"]["development"], P["seeds"]["evaluation"]
    assert dev[1] < ev[0]


def test_runs_are_deterministic_and_every_configuration_sees_the_same_world():
    a1 = X.run_one(P, "F4", 1001, "D")["metrics"]
    a2 = X.run_one(P, "F4", 1001, "D")["metrics"]
    a1.pop("planner_latency_ms_max"), a2.pop("planner_latency_ms_max")
    assert a1 == a2
    ta = X.run_one(P, "F4", 1001, "A", keep_log=True)["truth"]["passes"]["obs-0001"]
    td = X.run_one(P, "F4", 1001, "D", keep_log=True)["truth"]["passes"]["obs-0001"]
    assert ta == td


def test_fixed_configurations_never_request_a_segment():
    for cfg in ("A", "B"):
        m = X.run_one(P, "F2", 1002, cfg)["metrics"]
        assert m["followup_tiles"] == 0


def test_good_looking_but_wrong_data_counts_as_a_failure_for_every_configuration():
    assert scenarios.make("F8", 1000, P)["variant"] == "constant range bias"
    for cfg in CONFIGS:
        m = X.run_one(P, "F8", 1000, cfg)["metrics"]
        assert m["incorrectly_accepted_tiles"] > 80 and m["verified_tiles"] < 10


def test_the_return_reserve_is_never_spent_on_development_seeds():
    for fam in P["families"]:
        for cfg in ("C", "D", "E"):
            assert not X.run_one(P, fam, 1003, cfg)["metrics"]["reserve_violated"]


def test_replay_reports_the_recorded_estimator_and_the_recorded_mode_change():
    arch = replay.default_archive()
    if arch is None:
        pytest.skip("recorded flights not present")
    s1 = replay.NavReplay(arch, "S1", 0, 300.0)
    assert s1.fc_ended_at() is not None and 300.0 < s1.fc_ended_at() < 320.0
    s5 = replay.NavReplay(arch, "S5", 0, 300.0)
    assert s5.fc_ended_at() is None
    e, n = s5.true_error(300.0 + 30.0)
    assert math.hypot(e, n) > 20.0                     # the estimator has followed the drift
    assert s5.reported(250.0)["ekf_pos_horiz_variance"] < 0.8 < s5.reported(300.0 + 30.0)["ekf_pos_horiz_variance"]
    m = X.run_one(P, "R1", 1000, "D")["metrics"]
    assert not m["base_plan_completed"] and "recorded mode change" in m["ended_by"]


def test_console_page_keeps_truth_out_of_the_operator_payload():
    from adaptiveobs import console
    r = X.run_one(P, "F4", 1000, "D", keep_log=True)
    truth = r.pop("truth")
    html = console.build(r, truth, P)
    op = html.split("const OP = ", 1)[1].split(";\nconst EV", 1)[0]
    assert "meets_requirement" not in op and "meets_requirement" in html
    assert chr(0x2014) not in html and chr(0x2013) not in html


# ---- protocol version 2 -------------------------------------------------------
P2 = X.load_protocol("adaptive-observation-v2")


def test_protocol_v2_is_the_frozen_one_and_keeps_v1_evaluation_seeds_out():
    assert P2["_sha256"] == (PKG / "protocols" / "adaptive-observation-v2.sha256").read_text().split()[0]
    lo, hi = P2["seeds"]["evaluation"]
    v1lo, v1hi = P["seeds"]["evaluation"]
    assert hi < v1lo or lo > v1hi
    assert P2["control"]["max_abs_residual_m"] == P2["requirement"]["max_abs_bias_m"]


def test_ground_control_check_stops_a_constant_bias_from_being_accepted():
    # Development seed 1000 in F8 is the constant range bias variant: clean fits, wrong elevations.
    c = X.run_one(P2, "F8", 1000, "C")["metrics"]
    j = X.run_one(P2, "F8", 1000, "J", keep_log=True)
    assert c["incorrectly_accepted_tiles"] > 80
    assert j["metrics"]["incorrectly_accepted_tiles"] == 0
    checks = [e for e in j["result"]["log"] if e["kind"] == "control_check"]
    assert checks and not any(e["ok"] for e in checks)
    assert all("_new" not in e for e in checks)


def test_control_values_reach_only_configurations_that_declare_them():
    k = X.run_one(P2, "F1", 1000, "C", keep_log=True)
    assert not [e for e in k["result"]["log"] if e["kind"] == "control_check"]


def test_corroborated_rule_does_not_return_on_an_accuracy_alarm_alone():
    from adaptiveobs import navquality as NQ
    alarm = NQ.from_report(10.0, {"age_s": 0.2, "h_sigma_m": 40.0, "ekf_pos_horiz_variance": None,
                                  "fix_type": 3, "num_sv": 12}, "test", "simulation")
    lost = NQ.from_report(10.0, {"age_s": 0.2, "h_sigma_m": 40.0, "ekf_pos_horiz_variance": None,
                                 "fix_type": 1, "num_sv": 3}, "test", "simulation")
    assert NQ.severe(alarm, P2["nav_requirement"]) and not NQ.source_invalid(alarm)
    assert NQ.source_invalid(lost) and NQ.source_invalid(None)
