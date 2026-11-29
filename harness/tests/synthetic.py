# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 SWORT LLC
"""Hand-built tick sequences with known answers, for metric and detector tests.

These are not simulations. Each one is the smallest tick stream that makes a
metric's definition testable by hand.
"""

from __future__ import annotations

from gnss_fault_harness.params import METRES_PER_DEGREE
from gnss_fault_harness.record import Tick

HOME = (-35.363261, 149.165230)


def flight(kind: str, dt: float = 0.1, end: float = 30.0, onset: float = 10.0,
           offset_m: float = 50.0) -> list[Tick]:
    """10 Hz, armed throughout, fault from `onset` to the end.

    nominal: fix, raw = fused = truth, EKF ratio 0.1.
    denial:  from onset, no fix and no raw position; the EKF ratio stays low.
    glitch:  from onset, raw jumps `offset_m` north with the fix kept; the
             fused estimate stays near truth; the EKF ratio stays low.
    """
    ticks = []
    n = int(round(end / dt))
    for i in range(n):
        t = round(i * dt, 3)
        f = kind != "nominal" and t >= onset
        tk = Tick(t_s=t, armed=True, mode="GUIDED", fix_type=3, num_sv=10,
                  rx_lat_deg=HOME[0], rx_lon_deg=HOME[1], rx_age_s=0.05,
                  est_lat_deg=HOME[0], est_lon_deg=HOME[1], est_age_s=0.0,
                  ekf_pos_horiz_variance=0.1, ekf_age_s=0.1,
                  truth_lat_deg=HOME[0], truth_lon_deg=HOME[1], truth_age_s=0.0,
                  fault_active=f)
        if f and kind == "denial":
            tk.fix_type, tk.num_sv, tk.rx_lat_deg, tk.rx_lon_deg = 1, 0, None, None
        if f and kind == "glitch":
            tk.rx_lat_deg = HOME[0] + offset_m / METRES_PER_DEGREE
        ticks.append(tk)
    return ticks
