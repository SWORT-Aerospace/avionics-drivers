# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 SWORT LLC
"""Hand-built hold-flight records for resilience scoring tests.

Not a simulation: each builder is the smallest tick stream that makes a
scoring rule testable by hand, on the standard-v1 timeline.
"""

from __future__ import annotations

from gnss_fault_harness.params import METRES_PER_DEGREE
from gnss_fault_harness.record import Flight, Tick

HOME = (-35.363261, 149.165230)
TICK_DT = 0.1


def _at(n_m: float, e_m: float) -> tuple[float, float]:
    import math
    return (HOME[0] + n_m / METRES_PER_DEGREE,
            HOME[1] + e_m / (METRES_PER_DEGREE * math.cos(math.radians(HOME[0]))))


def hold_flight(key: str, *, excursion_m: float, est_error_m: float = 0.0,
                mode_during: str | None = None, mode_at_s: float = 65.0,
                recover: bool = True, onset_s: float = 60.0, clears_s: float = 100.0,
                end_s: float = 130.0, flight_id: int = 0,
                campaign_sha: str = "test", binary_sha: str = "test") -> Flight:
    """A position-hold flight where the fault pushes true position by
    ``excursion_m`` (north) during [onset, clears], and the estimate sits
    ``est_error_m`` off truth. Optionally the autopilot changes to
    ``mode_during`` partway through the fault, and optionally a non-recovery
    tail. Whether that mode change is a recovery is decided by the scorer, not
    asserted here."""
    ticks = []
    t = 20.0
    while t <= end_s:
        during = onset_s <= t < clears_s
        after = t >= clears_s
        exc = excursion_m if during else (excursion_m if (after and not recover) else 0.0)
        tn, te = _at(exc, 0.0)
        en, ee = _at(exc + est_error_m if during else exc, 0.0)
        mode = "GUIDED"
        if mode_during and during and t >= mode_at_s:
            mode = mode_during
        ticks.append(Tick(
            t_s=round(t, 2), armed=True, mode=mode, fix_type=3, num_sv=10,
            rx_lat_deg=en, rx_lon_deg=ee, rx_age_s=0.05,
            est_lat_deg=en, est_lon_deg=ee, est_rel_alt_m=20.0, est_age_s=0.0,
            ekf_pos_horiz_variance=(est_error_m / 25.0 if during else 0.05), ekf_age_s=0.1,
            truth_lat_deg=tn, truth_lon_deg=te, truth_age_s=0.0,
            fault_active=during))
        t += TICK_DT
    header = {"arm": key, "flight": {"id": flight_id},
              "campaign": {"sha256": campaign_sha, "timing": {"arm_time_s": 20.0}},
              "autopilot": {"binary_sha256": binary_sha, "family": "ardupilot-sim-gps1"}}
    return Flight(header, ticks, {"error": None})
