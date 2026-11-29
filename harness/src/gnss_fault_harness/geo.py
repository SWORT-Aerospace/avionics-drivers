# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 SWORT LLC
"""Small-offset geometry, in the autopilot's own convention."""

from __future__ import annotations

import math

from .params import METRES_PER_DEGREE


def offset_ne_m(lat0: float, lon0: float, lat1: float, lon1: float) -> tuple[float, float]:
    """North and east metres from (lat0, lon0) to (lat1, lon1).

    Equirectangular, with ArduPilot's metres-per-degree constant. Accurate to
    well under 1% for offsets up to tens of kilometres away from the poles,
    which covers every fault this harness injects.
    """
    dn = (lat1 - lat0) * METRES_PER_DEGREE
    de = (lon1 - lon0) * METRES_PER_DEGREE * math.cos(math.radians((lat0 + lat1) / 2.0))
    return dn, de


def horizontal_m(lat0: float, lon0: float, lat1: float, lon1: float) -> float:
    return math.hypot(*offset_ne_m(lat0, lon0, lat1, lon1))
