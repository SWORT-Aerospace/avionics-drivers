# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 SWORT LLC
"""The existing-data pilot scenario reproduces the planning figures it was given,
and does not count any cost twice."""

from __future__ import annotations

import importlib.util
from pathlib import Path

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("pilot_model", HERE / "pilot_model.py")
pm = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(pm)


def _result():
    return pm.compute(pm.load_assumptions(HERE / "pilot_assumptions.csv"))


def test_base_case_matches_the_planning_figures():
    r = _result()
    b = r["base"]
    assert r["price"] == 1500
    assert b["components"] == {"specialist_labour": 600, "compute_storage": 50,
                               "customer_support": 100, "included_correction_round": 150}
    assert b["direct_cost"] == 900 and b["contribution"] == 600 and b["contribution_margin"] == 0.4


def test_downside_of_twelve_additional_hours_is_a_three_hundred_dollar_loss():
    d = _result()["downside"]
    assert d["additional_specialist_hours"] == 12
    assert d["direct_cost"] == 1800 and d["contribution"] == -300


def test_components_sum_to_the_direct_cost_exactly_once():
    b = _result()["base"]
    assert sum(b["components"].values()) == b["direct_cost"]


def test_the_included_correction_round_adds_no_hours_but_extra_rounds_do():
    rounds = _result()["sensitivity"]["extra_correction_rounds"]
    assert rounds[0]["extra_correction_rounds"] == 0 and rounds[0]["contribution"] == 600
    assert [x["contribution"] for x in rounds] == [600, 450, 300, 150]


def test_unpaid_work_is_a_separate_view_and_never_changes_the_direct_cost():
    r = _result()
    assert r["base"]["direct_cost"] == 900
    lb = r["loaded_base"]
    assert lb["loaded_contribution"] == 600 - lb["unpaid_sample_review"] - lb["acquisition"]


def test_founder_cash_view_is_labelled_and_the_economic_view_is_unchanged():
    lv = _result()["sensitivity"]["labour_source"]
    assert lv["founder"]["economic_contribution"] == lv["contractor"]["economic_contribution"] == 600
    assert "not profit" in lv["founder"]["note"]


def test_customer_value_is_reported_unknown_not_invented():
    cv = _result()["customer_value"]
    assert cv["cash_savings"] is None and cv["capacity_released_hours"] is None
    assert cv["status"].startswith("UNKNOWN")
