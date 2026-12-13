# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 SWORT LLC
"""The six interface records exchanged between the parts of the demonstrator.

Each record is a frozen dataclass that validates itself on construction and
round-trips through plain dictionaries (``to_dict`` / ``from_dict``). There is
deliberately no single confidence number anywhere: validity, freshness, the
uncertainty that was actually reported, and the reasons something is missing
are separate fields, and a consumer has to look at each.
"""

from __future__ import annotations

import dataclasses
from dataclasses import dataclass, field
from typing import Any

SCHEMA_VERSION = "adaptobs.schemas/1"

PROVENANCE = ("simulation", "replay", "hardware")
MEASUREMENT_STATUS = ("measured", "derived", "modeled", "simulated")
VALIDATION_STATUS = ("provisional", "independently_validated")
ACTIONS = (
    "continue_plan",            # keep flying the original collection plan
    "repeat_segment",           # one bounded repeat of a run of tiles, same geometry
    "alt_geometry_segment",     # one bounded pass on a laterally offset track
    "defer_region",             # stop spending on a region for now; no vehicle action
    "stop_science_notify",      # end science collection and tell the operator
    "request_contingency",      # ask the flight controller for a contingency it already supports
    "instrument_recovery",      # payload-internal resynchronisation; no vehicle action
)
FLIGHT_ACTIONS = ("repeat_segment", "alt_geometry_segment", "request_contingency")


class SchemaError(ValueError):
    """A record was built with a missing, mistyped or contradictory field."""


def _need(cond: bool, msg: str) -> None:
    if not cond:
        raise SchemaError(msg)


def _num(v: Any, name: str, lo: float | None = None, optional: bool = False) -> None:
    if v is None and optional:
        return
    _need(isinstance(v, (int, float)) and not isinstance(v, bool) and v == v, f"{name} must be a finite number")
    if lo is not None:
        _need(v >= lo, f"{name} must be >= {lo}")


class _Record:
    def to_dict(self) -> dict:
        return {"schema": SCHEMA_VERSION, "type": type(self).__name__, **dataclasses.asdict(self)}

    @classmethod
    def from_dict(cls, d: dict):
        d = dict(d)
        _need(d.pop("schema", SCHEMA_VERSION) == SCHEMA_VERSION, "unknown schema version")
        _need(d.pop("type", cls.__name__) == cls.__name__, f"not a {cls.__name__}")
        names = {f.name for f in dataclasses.fields(cls)}
        extra = set(d) - names
        _need(not extra, f"unknown fields for {cls.__name__}: {sorted(extra)}")
        for k, v in list(d.items()):
            if isinstance(v, list):
                d[k] = tuple(tuple(x) if isinstance(x, list) else x for x in v)
        return cls(**d)


@dataclass(frozen=True)
class NavigationQuality(_Record):
    """What the navigation source itself reports about its estimate.

    It reports diagnostics; it does not name a cause. ``valid`` is the source's
    own statement and is False whenever a required diagnostic is absent.
    """
    t_s: float                          # acquisition time, mission clock
    frame: str                          # reference frame of the estimate
    source: str                         # which estimator or adapter produced this
    provenance: str                     # simulation | replay | hardware
    valid: bool
    age_s: float | None                 # freshness of the newest contributing sample
    h_sigma_m: float | None = None      # receiver-reported horizontal accuracy, if provided
    ekf_pos_horiz_variance: float | None = None   # estimator innovation metric, if provided
    fix_type: int | None = None
    num_sv: int | None = None
    flags: int | None = None
    missing: tuple[str, ...] = ()       # why a field above is None

    def __post_init__(self):
        _num(self.t_s, "t_s", 0.0)
        _need(bool(self.frame) and bool(self.source), "frame and source are required")
        _need(self.provenance in PROVENANCE, f"provenance must be one of {PROVENANCE}")
        _need(isinstance(self.valid, bool), "valid must be a bool")
        for n in ("age_s", "h_sigma_m", "ekf_pos_horiz_variance"):
            _num(getattr(self, n), n, 0.0, optional=True)
        for n in ("age_s", "h_sigma_m", "ekf_pos_horiz_variance", "fix_type", "num_sv"):
            if getattr(self, n) is None:
                _need(any(m.startswith(n + ":") for m in self.missing),
                      f"{n} is None but no 'missing' reason names it")
        if self.age_s is None or (self.h_sigma_m is None and self.ekf_pos_horiz_variance is None):
            _need(not self.valid, "cannot be valid without freshness and at least one uncertainty metric")


@dataclass(frozen=True)
class SensorHealth(_Record):
    instrument_id: str
    t_s: float
    provenance: str
    timing_valid: bool
    data_continuity: bool               # False if frames were dropped since the last report
    fault: str | None                   # None, or a short fault name
    recovery_state: str                 # nominal | recovering | recovered | failed
    recovery_attempts: int = 0
    temperature_c: float | None = None  # None unless actually measured
    supply_v: float | None = None
    storage_free_fraction: float | None = None
    missing: tuple[str, ...] = ()

    def __post_init__(self):
        _need(bool(self.instrument_id), "instrument_id is required")
        _num(self.t_s, "t_s", 0.0)
        _need(self.provenance in PROVENANCE, f"provenance must be one of {PROVENANCE}")
        _need(self.recovery_state in ("nominal", "recovering", "recovered", "failed"), "bad recovery_state")
        _need(isinstance(self.recovery_attempts, int) and self.recovery_attempts >= 0, "bad recovery_attempts")
        for n in ("temperature_c", "supply_v", "storage_free_fraction"):
            if getattr(self, n) is None:
                _need(any(m.startswith(n + ":") for m in self.missing),
                      f"{n} is None but no 'missing' reason names it")

    @property
    def usable(self) -> bool:
        return self.timing_valid and self.fault is None and self.recovery_state in ("nominal", "recovered")


@dataclass(frozen=True)
class ObservationQuality(_Record):
    observation_id: str
    tile: tuple[int, int]               # (line, index): the footprint
    footprint_m: tuple[float, float, float, float]   # x0, y0, x1, y1 in the site frame
    t_s: float
    measurement_type: str
    geometry: str                       # nadir | offset
    return_fraction: float              # share of samples with a valid return
    noise_estimate_m: float | None      # spread about a fitted plane; None if too few returns
    repeat_discrepancy_m: float | None  # against the previous recorded pass of this tile, if any
    fitted_slope: float | None          # magnitude of the fitted surface gradient, m per m
    coverage_limitations: tuple[str, ...]
    status: str                         # provisional | independently_validated

    def __post_init__(self):
        _need(bool(self.observation_id), "observation_id is required")
        _need(len(self.tile) == 2 and len(self.footprint_m) == 4, "tile and footprint shapes")
        _num(self.t_s, "t_s", 0.0)
        _need(0.0 <= self.return_fraction <= 1.0, "return_fraction must be in [0, 1]")
        _num(self.noise_estimate_m, "noise_estimate_m", 0.0, optional=True)
        _num(self.repeat_discrepancy_m, "repeat_discrepancy_m", 0.0, optional=True)
        _num(self.fitted_slope, "fitted_slope", 0.0, optional=True)
        _need(self.geometry in ("nadir", "offset"), "geometry must be nadir or offset")
        _need(self.status in VALIDATION_STATUS, f"status must be one of {VALIDATION_STATUS}")


@dataclass(frozen=True)
class MeasurementRecord(_Record):
    observation_id: str
    raw_ref: str                        # where the raw frame is recorded
    calibration_ref: str
    processing_version: str
    quantity: str
    units: str
    value: float | None                 # mean elevation of valid samples
    uncertainty: float | None
    uncertainty_unavailable_reason: str | None
    status: str                         # measured | derived | modeled | simulated

    def __post_init__(self):
        _need(bool(self.observation_id and self.raw_ref and self.processing_version), "ids are required")
        _need(self.status in MEASUREMENT_STATUS, f"status must be one of {MEASUREMENT_STATUS}")
        _need((self.uncertainty is None) == (self.uncertainty_unavailable_reason is not None),
              "give an uncertainty or the reason it is unavailable, never neither or both")


@dataclass(frozen=True)
class ObservationRequest(_Record):
    request_id: str
    t_s: float
    action: str
    requested_measurement: str
    scientific_reason: str              # the evidence, stated as a hypothesis, not a diagnosis
    hypothesis: str
    line: int | None
    tiles: tuple[int, ...]              # tile indices on that line
    expected_benefit_tiles: float       # expected number of tiles that become acceptable
    benefit_basis: str                  # where that expectation comes from
    resource_estimate_m: float          # flight distance; the energy model is an approximation
    expires_t_s: float
    alternatives: tuple[str, ...]
    supporting_observations: tuple[str, ...]

    def __post_init__(self):
        _need(self.action in ACTIONS, f"action must be one of {ACTIONS}")
        _num(self.t_s, "t_s", 0.0)
        _num(self.expected_benefit_tiles, "expected_benefit_tiles", 0.0)
        _num(self.resource_estimate_m, "resource_estimate_m", 0.0)
        _need(self.expires_t_s >= self.t_s, "a request cannot expire before it is made")
        _need(bool(self.scientific_reason and self.benefit_basis), "reason and benefit basis are required")
        if self.action in ("repeat_segment", "alt_geometry_segment"):
            _need(self.line is not None and len(self.tiles) > 0, "a segment request names a line and tiles")
            _need(list(self.tiles) == list(range(self.tiles[0], self.tiles[0] + len(self.tiles))),
                  "a segment is one contiguous run of tiles")


@dataclass(frozen=True)
class ConstraintDecision(_Record):
    request_id: str
    t_s: float
    accepted: bool
    reasons: tuple[str, ...]            # one line per failed constraint, or why it was accepted
    constraints_evaluated: tuple[str, ...]
    inputs: tuple[tuple[str, str], ...]  # (name, value-or-version) actually used
    missing_information: tuple[str, ...]
    approval_required: bool
    approval: str                       # not_required | granted | unavailable | not_requested
    checker_version: str

    def __post_init__(self):
        _need(isinstance(self.accepted, bool), "accepted must be a bool")
        _need(len(self.reasons) > 0, "a decision always states its reasons")
        _need(self.approval in ("not_required", "granted", "unavailable", "not_requested"), "bad approval")
        if self.accepted:
            _need(not self.missing_information, "a request with missing information cannot be accepted")
            _need(self.approval in ("not_required", "granted"), "an accepted request has its approval")
