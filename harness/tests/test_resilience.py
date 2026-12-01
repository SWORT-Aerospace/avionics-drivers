# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 SWORT LLC
import json
from pathlib import Path

import pytest
from resilience_synthetic import hold_flight

from gnss_fault_harness import srk_cli
from gnss_fault_harness.record import FlightWriter
from gnss_fault_harness.response import score_response
from gnss_fault_harness.scenarios import (FAULT_CLEARS_S, STANDARD_V1, SUITE_VERSION, TIMING,
                                          build_campaign, by_key, criteria_for)
from gnss_fault_harness.scorecard import build_scorecard


def _score(key, **kw):
    fl = hold_flight(key, **kw)
    return score_response(fl, onset_s=TIMING.injection_s, fault_clears_s=FAULT_CLEARS_S,
                          end_s=TIMING.end_s, criteria=criteria_for(key))


# ---- suite definition --------------------------------------------------------

def test_suite_is_frozen_and_complete():
    keys = [s.key for s in STANDARD_V1]
    assert keys == ["S0", "S1", "S2", "S3", "S4", "S5", "S6", "S7"]
    # the campaign SHA is deterministic
    assert build_campaign().sha256 == build_campaign().sha256
    assert len(build_campaign().sha256) == 64


def test_every_scenario_has_coherent_thresholds():
    for s in STANDARD_V1:
        assert 0 < s.criteria.pass_excursion_m < s.criteria.fail_excursion_m
        if s.fault is not None:
            assert s.fault.onset_s == TIMING.injection_s
            assert s.fault.end_s == FAULT_CLEARS_S


def test_scenarios_fly_in_position_hold():
    assert build_campaign().autopilot.pattern == "hold"


# ---- response scoring, by hand -----------------------------------------------

def test_clean_hold_passes():
    r = _score("S0", excursion_m=0.5, est_error_m=0.1)
    assert r.verdict == "PASS" and r.excursion_m == pytest.approx(0.5, abs=0.2)


def test_contained_jump_passes_big_excursion_fails():
    # S4: pass < 10, fail >= 30, no failsafe
    assert _score("S4", excursion_m=3.0).verdict == "PASS"
    bad = _score("S4", excursion_m=50.0, est_error_m=50.0, recover=False)
    assert bad.verdict == "FAIL"
    assert bad.excursion_m == pytest.approx(50.0, abs=1.0)
    assert bad.est_error_peak_m == pytest.approx(50.0, abs=1.0)


def test_recovery_mode_caps_a_large_excursion_at_warn():
    # S1 denial: large drift but the autopilot entered a recovery mode -> WARN,
    # never a clean FAIL. The mode change is recorded as a fact; it is the
    # recovery mode, not the word "failsafe", that caps the verdict.
    r = _score("S1", excursion_m=60.0, mode_during="LAND", recover=False)
    assert r.mode_changed and r.mode_after == "LAND" and r.entered_recovery
    assert r.verdict == "WARN"
    assert r.mode_change_latency_s == pytest.approx(5.0, abs=0.2)


def test_non_recovery_blocks_a_clean_pass():
    # under the pass line but displaced and never returned -> WARN
    r = _score("S5", excursion_m=10.0, recover=False)
    assert r.excursion_m < criteria_for("S5").pass_excursion_m
    assert r.recovered is False and r.verdict == "WARN"


def test_no_hold_reference_is_no_data():
    fl = hold_flight("S4", excursion_m=5.0)
    for t in fl.ticks:
        t.armed = False  # never a stable armed hold
    r = score_response(fl, onset_s=TIMING.injection_s, fault_clears_s=FAULT_CLEARS_S,
                       end_s=TIMING.end_s, criteria=criteria_for("S4"))
    assert r.verdict == "NO_DATA"


# ---- scorecard + grade -------------------------------------------------------

def _grade_from(excursions: dict, **flags) -> str:
    flights = [hold_flight("S0", excursion_m=0.3)]
    for k, exc in excursions.items():
        flights.append(hold_flight(k, excursion_m=exc, recover=flags.get(k + "_rec", True),
                                   mode_during=flags.get(k + "_fs"), est_error_m=exc))
    return build_scorecard(flights, vehicle="t", autopilot={}).grade


def test_grade_a_when_everything_contained():
    assert _grade_from({k: 2.0 for k in ("S1", "S2", "S3", "S4", "S5", "S6", "S7")},
                       S1_fs="LAND", S7_fs="LAND") == "A"


def test_grade_d_matches_stock_autopilot_pattern():
    # S3,S4 small; S5,S6 walked away; S1,S2,S7 failsafe-and-drift
    g = _grade_from({"S1": 60, "S2": 60, "S3": 0.1, "S4": 50, "S5": 120, "S6": 120, "S7": 60},
                    S1_fs="LAND", S2_fs="LAND", S7_fs="LAND",
                    S4_rec=False, S5_rec=False, S6_rec=False)
    assert g == "D"


def test_invalid_when_baseline_dirty():
    flights = [hold_flight("S0", excursion_m=20.0)]  # baseline not clean
    flights += [hold_flight(k, excursion_m=1.0) for k in ("S1", "S2", "S3", "S4", "S5", "S6", "S7")]
    card = build_scorecard(flights, vehicle="t", autopilot={})
    assert card.valid is False and card.grade == "withheld"
    assert any("baseline" in r.lower() or "S0" in r for r in card.withheld_reasons)


def test_scorecard_headline_is_worst_excursion():
    flights = [hold_flight("S0", excursion_m=0.3)]
    flights += [hold_flight(k, excursion_m=v) for k, v in
                (("S1", 10), ("S2", 10), ("S3", 1), ("S4", 5), ("S5", 99), ("S6", 7), ("S7", 10))]
    card = build_scorecard(flights, vehicle="t", autopilot={})
    assert card.headline_excursion_m == pytest.approx(99, abs=1)


# ---- srk CLI -----------------------------------------------------------------

def _write_run(tmp_path, excursions):
    for key, exc in excursions.items():
        fl = hold_flight(key, excursion_m=exc, est_error_m=exc, recover=exc < 10)
        with FlightWriter(tmp_path / key / "flight_0.jsonl", fl.header) as w:
            for t in fl.ticks:
                w.tick(t)
            w.close({"error": None})


def test_cli_list(capsys):
    assert srk_cli.main(["list"]) == 0
    out = capsys.readouterr().out
    assert SUITE_VERSION in out and "S5" in out and "Slow drift" in out


def test_cli_score_and_report(tmp_path, capsys):
    _write_run(tmp_path, {"S0": 0.3, "S1": 60, "S2": 60, "S3": 0.1,
                          "S4": 50, "S5": 120, "S6": 120, "S7": 60})
    assert srk_cli.main(["score", str(tmp_path), "--vehicle", "Test"]) == 0
    card = json.loads(capsys.readouterr().out)
    assert card["suite"] == SUITE_VERSION
    assert card["grade"] in ("D", "F", "C")  # spoofs fail -> low grade
    assert card["valid"] is True

    html = tmp_path / "card.html"
    assert srk_cli.main(["report", str(tmp_path), "--out", str(html), "--vehicle", "Test F450"]) == 0
    text = html.read_text()
    assert "Test F450" in text and "RESILIENCE" in text.upper()
    assert "Slow drift" in text


def test_cli_score_empty_is_error(tmp_path):
    assert srk_cli.main(["score", str(tmp_path)]) == 1


def test_groundstation_export(tmp_path):
    import importlib.util
    import json
    import re
    from pathlib import Path

    _write_run(tmp_path, {"S0": 0.3, "S4": 50, "S5": 120})
    tool = Path(__file__).resolve().parents[1] / "tools" / "export_groundstation.py"
    spec = importlib.util.spec_from_file_location("export_gs", tool)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)

    from gnss_fault_harness.record import read_flight
    fl = read_flight(tmp_path / "S4" / "flight_0.jsonl")
    ex = mod.export_flight(fl, "S4")
    assert ex["key"] == "S4" and ex["verdict"] == "FAIL"
    # true and estimated tracks diverge during the attack; lengths line up
    assert len(ex["t"]) == len(ex["tn"]) == len(ex["en"]) == len(ex["mode"])
    assert max(abs(v) for v in ex["tn"] if v is not None) > 10  # the aircraft moved

    out = tmp_path / "flights.js"
    import sys
    argv = sys.argv
    try:
        sys.argv = ["x", str(tmp_path), "--out", str(out), "--one-per-scenario"]
        mod.main()
    finally:
        sys.argv = argv
    text = out.read_text()
    assert text.startswith("// SPDX-License-Identifier: Apache-2.0")
    data = json.loads(re.search(r"= (\[.*\]);", text, re.S).group(1))
    assert {f["key"] for f in data} == {"S0", "S4", "S5"}
