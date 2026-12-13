# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 SWORT LLC
"""Survey-site geometry shared by the operational parts. No truth lives here."""

from __future__ import annotations

import math
from dataclasses import dataclass


@dataclass(frozen=True)
class Site:
    lines: int
    tiles: int
    tile_len_m: float
    line_spacing_m: float
    speed_m_s: float
    samples_side: int
    boundary_margin_m: float
    offset_track_m: float

    @classmethod
    def from_protocol(cls, p: dict) -> "Site":
        return cls(**p["site"])

    @property
    def tile_time_s(self) -> float:
        return self.tile_len_m / self.speed_m_s

    @property
    def tile_area_m2(self) -> float:
        return self.tile_len_m * self.line_spacing_m

    def line_y(self, line: int) -> float:
        return line * self.line_spacing_m

    def footprint(self, line: int, idx: int) -> tuple[float, float, float, float]:
        y = self.line_y(line)
        return (idx * self.tile_len_m, y - self.line_spacing_m / 2,
                (idx + 1) * self.tile_len_m, y + self.line_spacing_m / 2)

    def boundary(self) -> tuple[float, float, float, float]:
        m = self.boundary_margin_m
        return (-m, -m, self.tiles * self.tile_len_m + m, (self.lines - 1) * self.line_spacing_m + m)

    def base_direction(self, line: int) -> int:
        return 1 if line % 2 == 0 else -1          # serpentine

    def base_order(self, line: int) -> list[int]:
        r = list(range(self.tiles))
        return r if self.base_direction(line) == 1 else r[::-1]

    def run_track(self, line: int, tiles: tuple[int, ...], geometry: str,
                  from_xy: tuple[float, float]) -> tuple[tuple[float, float], tuple[float, float], list[int]]:
        """Entry point, exit point and tile order for a run, entered at its nearer end."""
        y = self.line_y(line)
        if geometry == "offset":                   # offset toward the interior of the site
            y += self.offset_track_m if line < self.lines / 2 else -self.offset_track_m
        a = (tiles[0] * self.tile_len_m, y)
        b = ((tiles[-1] + 1) * self.tile_len_m, y)
        if math.dist(from_xy, a) <= math.dist(from_xy, b):
            return a, b, list(tiles)
        return b, a, list(tiles)[::-1]

    def run_cost_m(self, line: int, tiles: tuple[int, ...], geometry: str, from_xy: tuple[float, float]) -> float:
        a, b, _ = self.run_track(line, tiles, geometry, from_xy)
        return math.dist(from_xy, a) + math.dist(a, b)

    def base_remaining_m(self, next_line: int, from_xy: tuple[float, float]) -> float:
        """Distance still needed to fly base lines ``next_line`` onward, ending where the plan ends."""
        d, pos = 0.0, from_xy
        length = self.tiles * self.tile_len_m
        for line in range(next_line, self.lines):
            y = self.line_y(line)
            start = (0.0, y) if self.base_direction(line) == 1 else (length, y)
            end = (length, y) if self.base_direction(line) == 1 else (0.0, y)
            d += math.dist(pos, start) + length
            pos = end
        return d

    def base_end_xy(self, from_xy: tuple[float, float], next_line: int) -> tuple[float, float]:
        if next_line >= self.lines:
            return from_xy
        last = self.lines - 1
        length = self.tiles * self.tile_len_m
        return (length if self.base_direction(last) == 1 else 0.0, self.line_y(last))

    def base_total_m(self) -> float:
        end = self.base_end_xy((0.0, 0.0), 0)
        return self.base_remaining_m(0, (0.0, 0.0)) + math.dist(end, (0.0, 0.0))
