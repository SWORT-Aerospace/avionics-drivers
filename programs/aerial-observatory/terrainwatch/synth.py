# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 SWORT LLC
"""Synthetic surveys for validation. Never a real survey result.

Everything produced here is a controlled test input with a known truth: a
smooth random terrain, optional erosion/deposition patches of known size and
magnitude, optional biases, shifts, gaps and density changes. Projects built
from it must declare ``"data_status": "synthetic"``.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
from scipy import ndimage

from .io import Grid

SYNTH_CRS = "EPSG:32633"          # an arbitrary projected CRS for synthetic sites
SYNTH_SOURCE = "SYNTHETIC (terrainwatch.synth); not a survey"


def make_terrain(nrows: int, ncols: int, cell: float, seed: int = 0,
                 p90_slope_deg: float = 28.0, corr_m: float = 60.0) -> np.ndarray:
    """A smooth random surface whose 90th-percentile slope is about ``p90_slope_deg``."""
    rng = np.random.default_rng(seed)
    z = ndimage.gaussian_filter(rng.standard_normal((nrows, ncols)), sigma=corr_m / cell, mode="reflect")
    gy, gx = np.gradient(z, cell)
    p90 = np.percentile(np.hypot(gx, gy), 90)
    z *= np.tan(np.radians(p90_slope_deg)) / p90
    return z - z.min() + 100.0


def disc(grid: Grid, cx: float, cy: float, radius: float) -> np.ndarray:
    """Boolean mask of the cells whose centre lies within ``radius`` of (cx, cy)."""
    xx, yy = np.meshgrid(grid.x_centers(), grid.y_centers())
    return np.hypot(xx - cx, yy - cy) <= radius


def write_dem(path: Path, z: np.ndarray, grid: Grid, nodata: float = -9999.0) -> Path:
    import rasterio
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    out = np.where(np.isfinite(z), z, nodata).astype("float32")
    with rasterio.open(path, "w", driver="GTiff", height=grid.nrows, width=grid.ncols, count=1,
                       dtype="float32", crs=grid.crs, transform=grid.affine(), nodata=nodata) as ds:
        ds.write(out, 1)
    return path


def sample_cloud(z: np.ndarray, grid: Grid, density: float, sigma: float, seed: int,
                 keep: np.ndarray | None = None) -> np.ndarray:
    """Random points on the surface: ``density`` points per m2, vertical noise ``sigma``.

    ``keep`` (a boolean grid) drops points falling in cells where it is False,
    to make a coverage gap.
    """
    rng = np.random.default_rng(seed)
    xmin, ymin, xmax, ymax = grid.bounds()
    n = int(density * (xmax - xmin) * (ymax - ymin))
    x = rng.uniform(xmin, xmax, n)
    y = rng.uniform(ymin, ymax, n)
    col = (x - grid.x0) / grid.cell - 0.5
    row = (grid.y0 - y) / grid.cell - 0.5
    zz = ndimage.map_coordinates(z, [row, col], order=1, mode="nearest") + rng.normal(0.0, sigma, n)
    pts = np.column_stack([x, y, zz])
    if keep is not None:
        ci = np.clip(np.floor((x - grid.x0) / grid.cell).astype(int), 0, grid.ncols - 1)
        ri = np.clip(np.floor((grid.y0 - y) / grid.cell).astype(int), 0, grid.nrows - 1)
        pts = pts[keep[ri, ci]]
    return np.ascontiguousarray(pts)


def write_laz(path: Path, pts: np.ndarray) -> Path:
    import laspy
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    hdr = laspy.LasHeader(point_format=3, version="1.2")
    hdr.offsets = pts.min(axis=0)
    hdr.scales = np.array([0.001, 0.001, 0.001])
    las = laspy.LasData(hdr)
    las.x, las.y, las.z = pts[:, 0], pts[:, 1], pts[:, 2]
    las.write(str(path))
    return path


def shift_horizontal(z: np.ndarray, dx_cells: float, dy_cells: float) -> np.ndarray:
    """The same surface sampled after a horizontal shift (bilinear)."""
    return ndimage.shift(z, shift=(dy_cells, dx_cells), order=1, mode="nearest")
