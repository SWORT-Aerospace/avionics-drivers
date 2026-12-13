# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 SWORT LLC
"""Observation and change-record schemas, and their value states.

Every value carries a ``value_state`` so the four cases the review insists on
stay distinct and are never collapsed into a favourable number:

* ``measured``    -- an instrument measured it.
* ``derived``     -- computed from measurements (a model output, a difference).
* ``simulated``   -- produced by a simulator or fixture, not a real sensor.
* ``unavailable`` -- not present (a dropout, a gap). Never rendered as 0.

A change record is only "complete" when a compatible baseline and follow-up
both exist; otherwise the coverage says why, and the change value stays
unavailable. Missing evidence is never reported as "no change".
"""

from __future__ import annotations

from dataclasses import dataclass, field, asdict, fields, MISSING

OBSERVATION_SCHEMA = "swort.observation/1"
OBSERVATION_SET_SCHEMA = "swort.observation_set/1"
CHANGE_SCHEMA = "swort.change/1"

VALUE_STATES = ("measured", "derived", "simulated", "unavailable")
COVERAGE = ("complete", "missing_baseline", "missing_followup", "incompatible")
PRIORITIES = ("HIGH", "ELEVATED", "ROUTINE", "UNDETERMINED")
REVIEW_STATES = ("unreviewed", "accepted", "rejected", "needs_data")


@dataclass
class Uncertainty:
    """A stated uncertainty. Never invented; present only when the source gives it."""
    kind: str          # e.g. "stddev", "ci95", "stated_tolerance"
    value: float
    unit: str

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class Observation:
    """One measurement of one quantity, at one asset, at one time."""
    asset_id: str
    location: dict                      # {"lat": .., "lon": ..}
    coordinate_reference: str           # e.g. "EPSG:4326"
    acquisition_time: str               # ISO-8601, when observed
    source_id: str                      # platform/run identity
    quantity: str                       # e.g. "min_clearance_m"
    unit: str
    value: float | None
    value_state: str                    # one of VALUE_STATES
    area_id: str | None = None
    processing_time: str | None = None  # when derived/processed, if applicable
    quality: str | None = None          # free-text or coded limitation
    uncertainty: dict | None = None     # Uncertainty.to_dict() or None
    evidence: list = field(default_factory=list)   # tile/scan/file references

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: dict) -> "Observation":
        """Build an Observation, tolerating missing fields (for the non-strict path).

        Strict validation happens in ingest.validate_set; this constructor never
        crashes on a missing key, so a survivable-but-imperfect set can still be
        loaded when the caller explicitly opts out of strict mode.
        """
        kwargs = {}
        for f in fields(cls):
            if f.name in d:
                kwargs[f.name] = d[f.name]
            elif f.default is not MISSING:
                kwargs[f.name] = f.default
            elif f.default_factory is not MISSING:        # type: ignore[misc]
                kwargs[f.name] = f.default_factory()      # type: ignore[misc]
            else:
                kwargs[f.name] = None
        return cls(**kwargs)


@dataclass
class ChangeRecord:
    """An asset-linked change between a baseline and a follow-up observation."""
    asset_id: str
    quantity: str
    unit: str
    coordinate_reference: str | None
    location: dict | None
    coverage: str                       # one of COVERAGE
    baseline: dict | None               # {acquisition_time, source_id, value, value_state}
    followup: dict | None
    change_value: float | None          # followup - baseline (None unless complete)
    change_state: str                   # VALUE_STATES (of the change itself)
    method: str
    processing_version: str
    quality_limitations: list
    uncertainty: dict | None
    evidence: list
    review_state: str
    priority: str                       # one of PRIORITIES
    priority_rationale: str
    area_id: str | None = None

    def to_dict(self) -> dict:
        return asdict(self)


class ValidationError(ValueError):
    """Raised when an observation set is structurally invalid (strict import)."""
