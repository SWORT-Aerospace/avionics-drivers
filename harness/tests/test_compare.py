# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 SWORT LLC
"""The before/after comparison states a change only when the evidence supports one."""
import dataclasses

from gnss_fault_harness import compare as cmp
from gnss_fault_harness.scorecard import build_scorecard
from test_grading_integrity import _full_run


def _card(vehicle="v", autopilot=None, **over):
    return build_scorecard(_full_run(**over), vehicle=vehicle, autopilot=autopilot or {"binary_sha256": "aa"})


def test_identical_campaigns_are_comparable_and_unchanged():
    c = cmp.compare(_card(), _card())
    assert c["comparable"] and c["improved"] == [] and c["worse"] == []
    assert all(r["change"] == "same" for r in c["scenarios"])
    assert "->" in cmp.summary_line(c)


def test_a_withheld_grade_blocks_the_comparison():
    before = _card()
    after = dataclasses.replace(before, grade="withheld", withheld_reasons=["scenario S7 is missing"])
    c = cmp.compare(before, after)
    assert not c["comparable"]
    assert any("after grade was withheld" in r for r in c["not_comparable_reasons"])
    assert cmp.summary_line(c).startswith("NOT COMPARABLE")
    assert "No change in grade is stated" in cmp.render(c)


def test_different_suites_or_grading_versions_block_the_comparison():
    a = _card()
    assert not cmp.compare(a, dataclasses.replace(a, suite_sha256="other"))["comparable"]
    assert not cmp.compare(a, dataclasses.replace(a, grading_version="resilience-grade/1"))["comparable"]


def test_cautions_name_a_changed_binary_and_receiver_coverage():
    a = _card()
    b = _card(autopilot={"binary_sha256": "bb", "second_receiver": True, "fault_receivers": "first"})
    c = cmp.compare(a, b)
    text = " ".join(c["cautions"])
    assert c["comparable"]
    assert "binary differs" in text and "receiver coverage differs" in text
    assert "receiver 1 of 2" in text  # the scope note travels into the comparison
    assert "Read with these limits" in cmp.render(c)


def test_per_scenario_direction_follows_the_verdicts():
    a = _card()
    s = a.scenarios[1]
    worse = dataclasses.replace(s, verdict="FAIL" if s.verdict != "FAIL" else "PASS")
    b = dataclasses.replace(a, scenarios=[a.scenarios[0], worse] + a.scenarios[2:])
    c = cmp.compare(a, b)
    row = next(r for r in c["scenarios"] if r["key"] == s.key)
    assert row["change"] in ("worse", "improved") and row["change"] != "same"
