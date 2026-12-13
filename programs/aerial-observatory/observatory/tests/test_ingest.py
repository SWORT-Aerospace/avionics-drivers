# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 SWORT LLC
"""Strict-import tests: a damaged or mislabelled observation set is rejected."""

from __future__ import annotations

import copy
import json
from pathlib import Path

import pytest

from observatory.ingest import load_observation_set, validate_set
from observatory.schema import ValidationError

FIX = Path(__file__).resolve().parents[1] / "fixtures"


def _good() -> dict:
    return json.loads((FIX / "corridor_baseline.json").read_text())


def test_bundled_fixtures_are_valid():
    for name in ("corridor_baseline.json", "corridor_followup.json"):
        s = load_observation_set(FIX / name, strict=True)
        assert s.simulated is True and s.observations


def test_raw_input_is_preserved_untouched():
    raw = _good()
    s = load_observation_set(FIX / "corridor_baseline.json", strict=True)
    assert s.raw == raw               # nothing downstream edited the original


def test_wrong_schema_is_rejected():
    d = _good(); d["schema"] = "something/else"
    assert any("schema" in p for p in validate_set(d))


def test_missing_required_field_is_rejected():
    d = _good(); del d["observations"][0]["acquisition_time"]
    probs = validate_set(d)
    assert any("acquisition_time" in p for p in probs)


def test_value_present_while_unavailable_is_rejected():
    # missing data must never carry a number
    d = _good(); d["observations"][0]["value_state"] = "unavailable"
    assert any("unavailable" in p and "value" in p for p in validate_set(d))


def test_unavailable_state_with_null_value_is_ok():
    d = _good(); d["observations"][0]["value_state"] = "unavailable"; d["observations"][0]["value"] = None
    assert validate_set(d) == []


def test_non_finite_value_is_rejected():
    d = _good(); d["observations"][0]["value"] = float("nan")
    # NaN survives json round-trip only in-memory; validate directly
    assert any("finite" in p for p in validate_set(d))


def test_bad_coordinate_is_rejected():
    d = _good(); d["observations"][0]["location"] = {"lat": "north", "lon": -1.2}
    assert any("location" in p for p in validate_set(d))


def test_out_of_range_coordinate_is_rejected():
    d = _good(); d["observations"][0]["location"] = {"lat": 999.0, "lon": -1.2}
    assert any("out of range" in p for p in validate_set(d))


def test_strict_load_raises_with_all_problems(tmp_path):
    d = _good(); del d["observations"][1]["unit"]; d["observations"][2]["value_state"] = "guess"
    p = tmp_path / "bad.json"; p.write_text(json.dumps(d))
    with pytest.raises(ValidationError) as e:
        load_observation_set(p, strict=True)
    assert "unit" in str(e.value) and "value_state" in str(e.value)


def test_non_strict_load_returns_despite_problems(tmp_path):
    d = _good(); del d["observations"][0]["unit"]
    p = tmp_path / "soft.json"; p.write_text(json.dumps(d))
    s = load_observation_set(p, strict=False)     # survivable path, caller opted in
    assert s.observations
