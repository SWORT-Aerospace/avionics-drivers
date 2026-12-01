# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 SWORT LLC
"""Change-detection tests: missing coverage never becomes a favourable 'no change'."""

from __future__ import annotations

from pathlib import Path

from observatory.ingest import load_observation_set
from observatory.change import detect_changes, summarize

FIX = Path(__file__).resolve().parents[1] / "fixtures"


def _records():
    b = load_observation_set(FIX / "corridor_baseline.json")
    f = load_observation_set(FIX / "corridor_followup.json")
    return {r.asset_id: r for r in detect_changes(b, f)}


def test_clearance_below_minimum_is_high():
    r = _records()["SPAN-A1"]
    assert r.coverage == "complete" and r.priority == "HIGH"
    assert r.change_value == -3.5           # 2.5 - 6.0
    assert "below" in r.priority_rationale


def test_fast_encroachment_is_elevated():
    r = _records()["SPAN-A2"]
    assert r.priority == "ELEVATED" and r.change_value == -2.0


def test_stable_span_is_routine():
    r = _records()["SPAN-A3"]
    assert r.priority == "ROUTINE" and r.change_value == -0.2


def test_vegetation_cleared_is_routine_positive_change():
    r = _records()["SPAN-A8"]
    assert r.priority == "ROUTINE" and r.change_value == 1.0


def test_missing_followup_is_undetermined_not_no_change():
    r = _records()["SPAN-A4"]
    assert r.coverage == "missing_followup"
    assert r.priority == "UNDETERMINED"
    assert r.change_value is None           # never 0, never "no change"
    assert "cannot be measured" in r.priority_rationale


def test_missing_baseline_is_undetermined():
    r = _records()["SPAN-A5"]
    assert r.coverage == "missing_baseline" and r.priority == "UNDETERMINED" and r.change_value is None


def test_unavailable_value_is_undetermined():
    r = _records()["SPAN-A6"]
    assert r.priority == "UNDETERMINED" and r.change_value is None
    assert any("unavailable" in q for q in r.quality_limitations)


def test_incompatible_reference_is_undetermined():
    r = _records()["SPAN-A7"]
    assert r.coverage == "incompatible" and r.priority == "UNDETERMINED" and r.change_value is None


def test_no_change_record_invents_a_confidence_percentage():
    for r in _records().values():
        blob = (r.priority_rationale + " ".join(r.quality_limitations)).lower()
        assert "%" not in blob and "confidence" not in blob


def test_every_record_is_unreviewed_and_carries_evidence_and_method():
    for r in _records().values():
        assert r.review_state == "unreviewed"
        assert r.method and r.processing_version
        assert r.evidence                   # at least one evidence reference


def test_summary_counts_and_gaps():
    s = summarize(list(_records().values()))
    assert s["total"] == 8
    assert s["by_priority"]["HIGH"] == 1 and s["by_priority"]["ELEVATED"] == 1
    assert s["by_priority"]["UNDETERMINED"] == 4
    assert set(s["coverage_gaps"]) >= {"SPAN-A4", "SPAN-A5", "SPAN-A7"}
