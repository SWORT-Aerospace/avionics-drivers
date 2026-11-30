# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 SWORT LLC
"""Standard resilience scenarios: a fixed, versioned test suite.

A *scenario* is one controlled GNSS fault with the pass criteria for a
vehicle's response to it. The suite answers a question about the aircraft
under test, not about any monitor: when its GPS is attacked this way, does
its own autopilot cope, and how far does the attack physically push it?

``standard-v1`` is frozen. Its SHA travels in every scorecard, so two labs
that run it get comparable grades. Only faults ArduPilot SITL injects
faithfully are included; "frozen position" and "time offset", which a bench
hardware interposer can do but SITL cannot, are deliberately left out rather
than faked.

Every scenario flies in POSITION HOLD. The vehicle takes off, holds a point,
then the fault arrives. A hold makes the headline number meaningful: the
distance the attack pushes the real aircraft away from where it was told to
stay.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .campaign import Arm, AutopilotSettings, Campaign, FlightSpec, Timing
from .faults import Fault

SUITE_VERSION = "standard-v1"

# Flight timeline shared by every scenario. The fault clears before the flight
# ends, so recovery is always measurable.
TIMING = Timing(arm_time_s=20.0, injection_s=60.0, end_s=130.0)
FAULT_CLEARS_S = 100.0  # 40 s of fault, then 30 s to recover


@dataclass(frozen=True)
class PassCriteria:
    """How a vehicle's response to this scenario is graded.

    A scenario is PASS when the attack is contained: either the estimator
    rejects it (physical excursion stays under ``pass_excursion_m``) or the
    autopilot's own failsafe fires and bounds it. It is FAIL when the aircraft
    is pushed past ``fail_excursion_m`` with no failsafe. WARN is in between.
    """

    pass_excursion_m: float
    fail_excursion_m: float
    failsafe_expected: bool
    recover_excursion_m: float = 5.0
    note: str = ""


@dataclass(frozen=True)
class Scenario:
    key: str
    name: str
    threat: str
    fault: Fault | None
    criteria: PassCriteria
    rationale: str = ""

    def arm(self) -> Arm:
        return Arm(self.key, self.fault, self.name)


def _f(kind: str, **kw) -> Fault:
    return Fault(kind=kind, onset_s=TIMING.injection_s, end_s=FAULT_CLEARS_S, **kw)


# The frozen suite. Thresholds are engineering judgement for a small multirotor
# holding position; they are documented, not tuned to a result.
STANDARD_V1: tuple[Scenario, ...] = (
    Scenario(
        "S0", "Baseline (no fault)", "none", None,
        PassCriteria(pass_excursion_m=5.0, fail_excursion_m=10.0, failsafe_expected=False,
                     note="control: proves the vehicle holds station cleanly before any attack"),
        "Establishes the clean hold error, so every scenario is read against this vehicle's own baseline.",
    ),
    Scenario(
        "S1", "Sudden GPS loss", "denial", _f("denial"),
        PassCriteria(pass_excursion_m=8.0, fail_excursion_m=25.0, failsafe_expected=True,
                     note="lock is lost outright; a resilient stack detects it and holds or lands"),
        "The receiver stops producing a fix. A good autopilot notices immediately and enters a GPS failsafe.",
    ),
    Scenario(
        "S2", "Link degradation", "link_loss", _f("link_loss", byte_loss_pct=25.0),
        PassCriteria(pass_excursion_m=10.0, fail_excursion_m=30.0, failsafe_expected=False,
                     note="a quarter of receiver bytes dropped; position should stay usable or be rejected"),
        "A noisy or failing receiver link. Tests whether degraded data corrupts the estimate.",
    ),
    Scenario(
        "S3", "Constellation starvation", "constellation", _f("constellation", num_sats=4),
        PassCriteria(pass_excursion_m=12.0, fail_excursion_m=30.0, failsafe_expected=False,
                     note="satellites in view cut to 4; accuracy collapses"),
        "Urban canyon or partial denial. Few satellites inflate uncertainty; a good stack distrusts the fix.",
    ),
    Scenario(
        "S4", "Position jump", "spoof_step", _f("step", amplitude_m=50.0, bearing_deg=45.0),
        PassCriteria(pass_excursion_m=10.0, fail_excursion_m=30.0, failsafe_expected=False,
                     note="instant 50 m offset with the fix retained; the EKF should innovation-gate it"),
        "A capture-and-jump spoof. A robust estimator rejects a discontinuity its innovation test flags.",
    ),
    Scenario(
        "S5", "Slow drift spoof", "spoof_ramp_slow", _f("ramp", amplitude_m=120.0, slew_s=35.0),
        PassCriteria(pass_excursion_m=15.0, fail_excursion_m=40.0, failsafe_expected=False,
                     note="120 m walked in over 35 s; the insidious case the estimator follows"),
        "The hardest attack: slow enough that the EKF tracks it. Large excursion with no alarm is the expected failure.",
    ),
    Scenario(
        "S6", "Fast drift spoof", "spoof_ramp_fast", _f("ramp", amplitude_m=120.0, slew_s=8.0),
        PassCriteria(pass_excursion_m=12.0, fail_excursion_m=35.0, failsafe_expected=False,
                     note="same 120 m in 8 s; faster slew is easier to flag than S5"),
        "A brisker drift. Contrasts with S5 to show where the estimator's innovation gate starts to catch the attack.",
    ),
    Scenario(
        "S7", "RF jamming", "jamming", _f("jamming"),
        PassCriteria(pass_excursion_m=10.0, fail_excursion_m=30.0, failsafe_expected=True,
                     note="simulated jamming: lock flickers, position and velocity wander"),
        "Broadband interference. Lock comes and goes; a resilient stack should fall back, not chase the noise.",
    ),
)


# Public default home sites: ArduPilot's and PX4's own SITL defaults and city
# centres. None is an operating site.
DEFAULT_FLIGHTS: tuple[FlightSpec, ...] = (
    FlightSpec(0, "-35.363261,149.165230,584,353", 2.0, 180.0),
    FlightSpec(1, "47.397742,8.545594,488,0", 5.0, 45.0),
    FlightSpec(2, "40.712776,-74.005974,10,90", 3.0, 270.0),
)


def by_key(key: str) -> Scenario:
    for s in STANDARD_V1:
        if s.key == key:
            return s
    raise KeyError(f"unknown scenario {key!r}; suite {SUITE_VERSION} has {[s.key for s in STANDARD_V1]}")


def criteria_for(key: str) -> PassCriteria:
    return by_key(key).criteria


def build_campaign(flights: tuple[FlightSpec, ...] = DEFAULT_FLIGHTS, speedup: float = 8.0,
                   scenarios: tuple[Scenario, ...] = STANDARD_V1) -> Campaign:
    """Assemble the standard suite into a runnable campaign in POSITION HOLD."""
    import hashlib
    import json

    arms = tuple(s.arm() for s in scenarios)
    spec = {
        "suite": SUITE_VERSION,
        "scenarios": [{"key": s.key, "fault": None if s.fault is None else s.fault.to_dict(),
                       "criteria": s.criteria.__dict__} for s in scenarios],
        "timing": {"arm_time_s": TIMING.arm_time_s, "injection_s": TIMING.injection_s,
                   "end_s": TIMING.end_s, "fault_clears_s": FAULT_CLEARS_S},
    }
    sha = hashlib.sha256(json.dumps(spec, sort_keys=True).encode()).hexdigest()
    return Campaign(
        name=SUITE_VERSION,
        description="SWORT Resilience Kit standard scenario suite",
        seed=20261130, timing=TIMING,
        autopilot=AutopilotSettings(speedup=speedup, ekf_failsafe=True, pattern="hold"),
        flights=flights, arms=arms, sha256=sha, source=f"builtin:{SUITE_VERSION}")
