# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 SWORT LLC
"""Import and strictly validate an observation set, preserving the raw input.

Strict by default: a set with the wrong schema, a missing required field, a
non-finite number, a bad coordinate pair, an unknown value state, or a value
present where the state says it is unavailable is rejected with a list of
specific, line-referenced problems. The raw parsed JSON is preserved untouched
alongside the typed observations, so nothing downstream edits the original
evidence.
"""

from __future__ import annotations

import datetime as _dt
import json
import math
from dataclasses import dataclass
from pathlib import Path

from .schema import OBSERVATION_SET_SCHEMA, OBSERVATION_SCHEMA, VALUE_STATES, Observation, ValidationError

_REQUIRED_OBS = ("asset_id", "location", "coordinate_reference", "acquisition_time",
                 "source_id", "quantity", "unit", "value_state")


def _finite(x) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def _iso_ok(s) -> bool:
    if not isinstance(s, str):
        return False
    try:
        _dt.datetime.fromisoformat(s.replace("Z", "+00:00"))
        return True
    except ValueError:
        return False


@dataclass
class ObservationSet:
    dataset_id: str
    simulated: bool
    observations: list            # list[Observation]
    provenance: dict
    raw: dict                     # the untouched parsed input


def _validate_observation(i: int, o: dict, problems: list) -> None:
    where = f"observation[{i}]"
    if not isinstance(o, dict):
        problems.append(f"{where}: not an object")
        return
    for key in _REQUIRED_OBS:
        if key not in o:
            problems.append(f"{where}: missing required field '{key}'")
    state = o.get("value_state")
    if state is not None and state not in VALUE_STATES:
        problems.append(f"{where}: value_state '{state}' not one of {VALUE_STATES}")
    val = o.get("value")
    if state == "unavailable":
        if val not in (None,):
            problems.append(f"{where}: value_state is 'unavailable' but a value is present "
                            f"(missing data must not carry a number)")
    elif state in ("measured", "derived", "simulated"):
        if not _finite(val):
            problems.append(f"{where}: value_state '{state}' requires a finite numeric value")
    loc = o.get("location")
    if not isinstance(loc, dict) or not _finite(loc.get("lat")) or not _finite(loc.get("lon")):
        problems.append(f"{where}: location must have finite numeric lat and lon")
    elif not (-90 <= loc["lat"] <= 90 and -180 <= loc["lon"] <= 180):
        problems.append(f"{where}: location lat/lon out of range")
    if not o.get("coordinate_reference"):
        problems.append(f"{where}: coordinate_reference is required and non-empty")
    if not _iso_ok(o.get("acquisition_time")):
        problems.append(f"{where}: acquisition_time must be ISO-8601")
    if o.get("processing_time") is not None and not _iso_ok(o.get("processing_time")):
        problems.append(f"{where}: processing_time, if present, must be ISO-8601")
    for k in ("quantity", "unit", "source_id", "asset_id"):
        if not o.get(k):
            problems.append(f"{where}: {k} is required and non-empty")


def validate_set(raw: dict) -> list:
    """Return a list of problem strings; empty means the set is valid."""
    problems: list = []
    if not isinstance(raw, dict):
        return ["top level is not a JSON object"]
    if raw.get("schema") != OBSERVATION_SET_SCHEMA:
        problems.append(f"schema must be '{OBSERVATION_SET_SCHEMA}', got {raw.get('schema')!r}")
    if not raw.get("dataset_id"):
        problems.append("dataset_id is required and non-empty")
    obs = raw.get("observations")
    if not isinstance(obs, list) or not obs:
        problems.append("observations must be a non-empty list")
        return problems
    for i, o in enumerate(obs):
        if isinstance(o, dict) and o.get("schema") not in (None, OBSERVATION_SCHEMA):
            problems.append(f"observation[{i}]: schema must be '{OBSERVATION_SCHEMA}' when present")
        _validate_observation(i, o, problems)
    return problems


def load_observation_set(path: str | Path, *, strict: bool = True) -> ObservationSet:
    """Load and validate an observation set from a JSON file.

    With strict=True (default), any structural problem raises ValidationError
    listing every problem found. The raw parsed input is preserved on the
    returned object regardless.
    """
    text = Path(path).read_text(encoding="utf-8")
    try:
        raw = json.loads(text)
    except json.JSONDecodeError as e:
        raise ValidationError(f"{path}: not valid JSON: {e}") from e
    problems = validate_set(raw)
    if problems and strict:
        raise ValidationError(f"{path}: {len(problems)} problem(s):\n  - " + "\n  - ".join(problems))
    observations = [Observation.from_dict(o) for o in raw.get("observations", [])
                    if isinstance(o, dict)]
    return ObservationSet(
        dataset_id=raw.get("dataset_id", ""),
        simulated=bool(raw.get("simulated", False)),
        observations=observations,
        provenance=raw.get("provenance", {}),
        raw=raw,
    )
