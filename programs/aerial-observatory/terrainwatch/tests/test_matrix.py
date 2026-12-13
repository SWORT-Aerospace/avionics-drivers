# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 SWORT LLC
"""The acceptance matrix of docs/terrain-watch/VALIDATION.md, as tests.

Two pre-registered criteria are known to be missed, and are pinned here rather
than relaxed: under M3C2 the *mean* magnitude of a small sharp-edged patch is
biased low, because the M3C2 cylinder averages across the patch edge. If either
starts passing, or any other case starts missing, this test fails and the
validation record must be updated.
"""

from __future__ import annotations

import pytest

from terrainwatch.validation import run_matrix

KNOWN_MISSES = {("V2", "m3c2"), ("V8", "m3c2")}


@pytest.fixture(scope="module")
def rows():
    return run_matrix()


def _row(rows, cid, backend):
    return next(r for r in rows if r["id"] == cid and r["backend"] == backend)


def test_misses_are_exactly_the_known_ones(rows):
    misses = {(r["id"], r["backend"]) for r in rows if not r["passed"]}
    assert misses == KNOWN_MISSES, f"validation record out of date: misses are now {sorted(misses)}"


def test_known_misses_are_the_edge_averaging_effect_and_nothing_worse(rows):
    v2 = _row(rows, "V2", "m3c2")["metrics"]
    # found once, right sign, fully recovered, and the MEDIAN is within tolerance
    for kind in ("erosion", "deposition"):
        assert v2[f"{kind}_found_once_right_sign"] and v2[f"{kind}_recall"] >= 0.8
        assert v2[f"{kind}_median_error_fraction"] <= 0.20
        assert 0.20 < v2[f"{kind}_mean_error_fraction"] <= 0.35
    v8 = _row(rows, "V8", "m3c2")["metrics"]
    assert v8["interval1_candidate_cells_at_C"] == 0
    assert v8["history_class_at_C"] == "single_interval_change"
    assert v8["interval2_median_error_fraction"] <= 0.20


def test_identical_surveys_produce_nothing(rows):
    for backend in ("dod", "m3c2"):
        m = _row(rows, "V1a", backend)["metrics"]
        assert m["candidates"] == 0 and m["detected_cells"] == 0


def test_false_findings_stay_within_the_stated_bounds(rows):
    for cid, backend in (("V1b", "dod"), ("V1b", "m3c2"), ("V3c", "dod"), ("V5", "m3c2")):
        m = _row(rows, cid, backend)["metrics"]
        assert m["cell_false_detection_rate"] <= 0.075
        assert m["false_candidates_per_10k_cells"] <= 2.0


def test_alignment_reports_bias_and_does_not_remove_real_change(rows):
    a = _row(rows, "V3a", "dod")["metrics"]
    assert a["offset_warning"] and abs(a["stable_residual_median_m"] - 0.5) <= 0.05
    b = _row(rows, "V3b", "dod")["metrics"]
    assert abs(b["independent_checkpoint_median_m"]) <= 0.05
    assert b["patch_mean_abs_error_m"] <= 0.20 and b["patch_recall"] >= 0.8


def test_horizontal_shift_is_diagnosed(rows):
    m = _row(rows, "V3c", "dod")["metrics"]
    assert m["misregistration_warning"]
    assert 0.9 <= m["estimated_shift_east_m"] <= 1.8     # first-order estimate of a 1.5 m shift


def test_missing_coverage_is_never_a_finding_or_a_non_finding(rows):
    for backend in ("dod", "m3c2"):
        m = _row(rows, "V4", backend)["metrics"]
        assert m["gap_cells_no_data"] == m["gap_cells"] and m["candidate_cells_in_gap"] == 0


def test_sparser_cloud_widens_the_detection_limit(rows):
    m = _row(rows, "V5", "m3c2")["metrics"]
    assert m["lod_median_m_quarter_density"] > m["lod_median_m_equal_density"] and m["patch_found"]


def test_incompatible_inputs_are_rejected_with_reasons(rows):
    m = _row(rows, "V6", "dod")["metrics"]
    assert all(v for v in m.values())
    assert "crs" in m["crs_mismatch"] and "units" in m["unit_mismatch"]
    assert "vertical_reference" in m["vertical_reference_mismatch"]
    assert "CRS" in m["file_crs_differs_from_declared"] and "grid differs" in m["grids_differ"]


def test_change_below_the_limit_is_not_flagged(rows):
    m = _row(rows, "V7", "dod")["metrics"]
    assert m["candidates_covering_patch"] == 0 and m["fraction_of_patch_below_limit"] >= 0.85


def test_history_classes(rows):
    for backend in ("dod", "m3c2"):
        m = _row(rows, "V9", backend)["metrics"]
        assert m == {"class_at_A": "successive_change", "class_at_B": "reversal",
                     "class_at_D": "insufficient_evidence", "class_at_E": "no_candidate_in_any_interval"}
    m = _row(rows, "V8", "dod")["metrics"]
    assert m["interval1_candidate_cells_at_C"] == 0 and m["interval2_mean_error_fraction"] <= 0.20
