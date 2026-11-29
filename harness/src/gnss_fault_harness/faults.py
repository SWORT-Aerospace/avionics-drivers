# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 SWORT LLC
"""GNSS fault classes, their schedules, and the ground truth they define.

A fault is a schedule, not an event: it says what the receiver experiences at
every instant of the flight. The same object answers two questions, and that
is the point of the design:

* ``knobs(t)``: the complete simulator state to command at time ``t``, in
  physical units. The autopilot driver turns it into parameters.
* ``active(t)``: whether the fault is truly present at ``t``. This is the
  ground truth ``F`` that makes false-healthy time measurable at all.

Because both come from one definition, ground truth cannot drift from what
was injected.

Ground truth is the schedule, not detectability. A ramp is "present" from its
onset, while its offset is still far below anything a detector could see.
That is deliberate: time spent healthy during an undetectable early ramp is
exactly the exposure the metrics exist to report.
"""

from __future__ import annotations

import math
from dataclasses import asdict, dataclass

KINDS = ("denial", "link_loss", "step", "ramp", "constellation", "jamming")

_DESCRIPTIONS = {
    "denial": "receiver loses lock (fix lost, stream continues)",
    "link_loss": "a percentage of receiver-to-autopilot bytes is dropped",
    "step": "horizontal position offset applied instantly, fix retained",
    "ramp": "horizontal position offset grown linearly to its amplitude, fix retained",
    "constellation": "satellites in view reduced",
    "jamming": "simulated RF jamming: lock flickers, position, velocity and accuracy wander",
}


@dataclass(frozen=True)
class Knobs:
    """The complete commanded simulator state at one instant."""

    gps_enabled: bool = True
    offset_n_m: float = 0.0
    offset_e_m: float = 0.0
    byte_loss_pct: float = 0.0
    num_sats: int | None = None  # None: the autopilot's own default
    jamming: bool = False


NOMINAL = Knobs()


@dataclass(frozen=True)
class Fault:
    kind: str
    onset_s: float
    end_s: float | None = None
    amplitude_m: float = 0.0
    bearing_deg: float = 45.0
    slew_s: float = 0.0
    byte_loss_pct: float = 0.0
    num_sats: int = 0

    def __post_init__(self) -> None:
        if self.kind not in KINDS:
            raise ValueError(f"unknown fault kind {self.kind!r}; expected one of {KINDS}")
        if not math.isfinite(self.onset_s) or self.onset_s < 0:
            raise ValueError("onset_s must be a finite, non-negative time")
        if self.end_s is not None and not self.end_s > self.onset_s:
            raise ValueError("end_s must be after onset_s")
        if self.kind in ("step", "ramp") and not self.amplitude_m > 0:
            raise ValueError(f"{self.kind} needs amplitude_m > 0")
        if self.kind == "ramp" and not self.slew_s > 0:
            raise ValueError("ramp needs slew_s > 0 (use kind='step' for an instantaneous offset)")
        if self.kind == "step" and self.slew_s != 0:
            raise ValueError("step has no slew; use kind='ramp'")
        if self.kind == "link_loss" and not 0 < self.byte_loss_pct <= 100:
            raise ValueError("link_loss needs 0 < byte_loss_pct <= 100")
        if self.kind == "constellation" and not 0 <= self.num_sats < 64:
            raise ValueError("constellation needs 0 <= num_sats < 64")

    @property
    def description(self) -> str:
        return _DESCRIPTIONS[self.kind]

    def active(self, t: float) -> bool:
        """Ground truth: is the fault present at time t?"""
        return self.onset_s <= t and (self.end_s is None or t < self.end_s)

    def offset_ne_m(self, t: float) -> tuple[float, float]:
        """Commanded horizontal offset (north, east) in metres at time t."""
        if self.kind not in ("step", "ramp") or not self.active(t):
            return (0.0, 0.0)
        frac = 1.0 if self.kind == "step" else min(1.0, (t - self.onset_s) / self.slew_s)
        b = math.radians(self.bearing_deg)
        mag = self.amplitude_m * frac
        return (mag * math.cos(b), mag * math.sin(b))

    def knobs(self, t: float) -> Knobs:
        """The complete simulator state to command at time t."""
        if not self.active(t):
            return NOMINAL
        n, e = self.offset_ne_m(t)
        return Knobs(
            gps_enabled=self.kind != "denial",
            offset_n_m=n,
            offset_e_m=e,
            byte_loss_pct=self.byte_loss_pct if self.kind == "link_loss" else 0.0,
            num_sats=self.num_sats if self.kind == "constellation" else None,
            jamming=self.kind == "jamming",
        )

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: dict, default_onset_s: float | None = None) -> "Fault":
        d = dict(d)
        if "onset_s" not in d:
            if default_onset_s is None:
                raise ValueError("fault has no onset_s and no default was given")
            d["onset_s"] = default_onset_s
        unknown = set(d) - set(cls.__dataclass_fields__)
        if unknown:
            raise ValueError(f"unknown fault fields: {sorted(unknown)}")
        return cls(**d)


def knobs_at(fault: Fault | None, t: float) -> Knobs:
    return NOMINAL if fault is None else fault.knobs(t)


def truth_at(fault: Fault | None, t: float) -> bool:
    return fault is not None and fault.active(t)
