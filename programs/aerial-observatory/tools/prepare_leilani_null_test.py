#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 SWORT LLC
"""Split the fetched 2019 Leilani ground points by flight day for a no-change test.

Input: data/leilani/2019_ground.laz, written by tools/fetch_usgs_ept.py.
Output: data/leilani/day_a.laz (points timestamped 2019-07-19) and
data/leilani/day_b.laz (2019-07-21 and 2019-07-22).

The two outputs are the same ground flown on different days of ONE campaign
with one sensor. They are not a repeat survey. They are useful for exactly one
thing: over two to three days no terrain change is expected, so anything the
comparison reports is a false detection.
"""
import sys
from pathlib import Path

import laspy
import numpy as np

SRC = Path(__file__).resolve().parent.parent / "data" / "leilani" / "2019_ground.laz"
DAY_A = np.datetime64("2019-07-19")


def main() -> int:
    las = laspy.read(str(SRC))
    unix = np.asarray(las.gps_time) + 1_000_000_000 + 315_964_800
    day = (unix // 86400).astype("int64").astype("datetime64[D]")
    for name, mask in (("day_a", day == DAY_A), ("day_b", day > DAY_A)):
        out = laspy.LasData(las.header)
        out.points = las.points[mask]
        out.write(str(SRC.with_name(name + ".laz")))
        print(name, int(mask.sum()), "points; days", sorted({str(d) for d in np.unique(day[mask])}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
