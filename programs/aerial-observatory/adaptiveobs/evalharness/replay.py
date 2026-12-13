# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 SWORT LLC
"""Replay adapter for recorded resilience-kit flights (schema ``gfh.flight/1``).

This reads the JSON Lines records the GNSS resilience kit already publishes
(``results/standard-v1/.../records.tar.gz``). It is a file-format adapter: it
does not import the kit, and the kit does not know it exists.

A record is split in two on the way in:

* the REPORTED channel (receiver accuracy, estimator variance metric, fix type,
  satellite count, flags, ages) goes to the navigation-quality interface;
* the difference between the estimator's position and the simulator's
  reference position stays on the evaluation side as the true error.

Limits, stated once: the recorded flights are a hovering multicopter holding
position for 130 s. Laying the 70 s around a fault onto a survey mission's
clock replays the estimator's reporting behaviour; it is not a flight of this
mission, and the recorded vehicle's own motion is not reproduced.
"""

from __future__ import annotations

import json
import math
import tarfile
from pathlib import Path

RECOVERY_MODES = ("LAND", "RTL", "SMART_RTL", "BRAKE")


def default_archive() -> Path | None:
    here = Path(__file__).resolve()
    for parent in here.parents:
        p = parent / "results" / "standard-v1" / "arducopter-4.7.3-sitl" / "records.tar.gz"
        if p.exists():
            return p
    return None


class NavReplay:
    def __init__(self, archive: Path, scenario: str, flight: int, t_ep: float):
        with tarfile.open(archive) as tf:
            f = tf.extractfile(f"{scenario}/flight_{flight}.jsonl")
            rows = [json.loads(line) for line in f]
        self.header = rows[0]
        self.source = (f"ArduCopter EKF3 diagnostics, {self.header['autopilot']['family']}, "
                       f"record {scenario}/flight_{flight}")
        fault = self.header.get("fault") or {}
        self.onset = float(fault.get("onset_s", 60.0))
        self.t_ep = t_ep
        self.ticks = [r for r in rows if r.get("schema") == "gfh.tick/1" and r.get("est_lat_deg") is not None]
        self.t = [r["t_s"] for r in self.ticks]
        self.t_end = self.t[-1]
        self.mode_change_t = None
        for r in self.ticks:
            if r["t_s"] >= self.onset and r.get("mode") in RECOVERY_MODES:
                self.mode_change_t = r["t_s"]
                self.mode_after = r["mode"]
                break

    def _rec_time(self, t: float) -> float:
        if t < self.t_ep:
            return (self.onset - 14.0) + (t % 12.0)            # loop a nominal stretch before the fault
        dt = t - self.t_ep
        span = self.t_end - self.onset
        return self.onset + dt if dt < span else self.t_end - 5.0 + ((dt - span) % 5.0)

    def _tick(self, t: float) -> dict:
        tr = self._rec_time(t)
        lo, hi = 0, len(self.t) - 1
        while lo < hi:
            mid = (lo + hi) // 2
            if self.t[mid] < tr:
                lo = mid + 1
            else:
                hi = mid
        return self.ticks[lo]

    def reported(self, t: float) -> dict:
        r = self._tick(t)
        ages = [a for a in (r.get("rx_age_s"), r.get("ekf_age_s"), r.get("est_age_s")) if a is not None]
        return {"age_s": max(ages) if ages else None, "h_sigma_m": r.get("rx_h_acc_m"),
                "ekf_pos_horiz_variance": r.get("ekf_pos_horiz_variance"), "fix_type": r.get("fix_type"),
                "num_sv": r.get("num_sv"), "flags": r.get("ekf_flags")}

    def true_error(self, t: float) -> tuple[float, float]:
        """Estimator position minus simulator reference, east and north, metres."""
        r = self._tick(t)
        if r.get("truth_lat_deg") is None:
            return 0.0, 0.0
        north = (r["est_lat_deg"] - r["truth_lat_deg"]) * 111_320.0
        east = (r["est_lon_deg"] - r["truth_lon_deg"]) * 111_320.0 * math.cos(math.radians(r["truth_lat_deg"]))
        return east, north

    def fc_ended_at(self) -> float | None:
        """Mission time at which the RECORDED autopilot entered a recovery mode, if it did."""
        if self.mode_change_t is None:
            return None
        return self.t_ep + (self.mode_change_t - self.onset)
