# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 SWORT LLC
"""Build the SYNTHETIC three-date example project.

Three dates give two intervals. The synthetic truth plants one feature for each
history class, so the output can be checked against what was put in:

* A  erodes in both intervals                     -> successive change
* B  deposits in interval 1, erodes in interval 2  -> reversal
* C  changes abruptly, only in interval 2          -> single-interval change
* D  a real change hidden under a coverage gap in the third survey
                                                   -> insufficient evidence
* E  a change well below the detection limit       -> below detection limit

Nothing here is a survey. The project declares ``"data_status": "synthetic"``,
and so does the asset line.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from . import synth
from .io import Grid

DATES = ("2025-03-01", "2025-09-01", "2026-03-01")


def truth_features(grid: Grid, noise: float) -> dict:
    x0, y0 = grid.x0, grid.y0
    w, h = grid.ncols * grid.cell, grid.nrows * grid.cell
    r = 0.045 * min(w, h)

    def at(fx, fy):
        return (x0 + fx * w, y0 - fy * h)

    return {
        "A": {"centre": at(0.30, 0.30), "radius": r, "steps": (-10 * noise, -10 * noise), "expect": "successive_change"},
        "B": {"centre": at(0.62, 0.28), "radius": r, "steps": (+9 * noise, -9 * noise), "expect": "reversal"},
        "C": {"centre": at(0.45, 0.62), "radius": r, "steps": (0.0, -14 * noise), "expect": "single_interval_change"},
        "D": {"centre": at(0.78, 0.70), "radius": r, "steps": (0.0, -12 * noise), "expect": "insufficient_evidence"},
        "E": {"centre": at(0.20, 0.72), "radius": r, "steps": (0.0, -0.6 * noise), "expect": "no_candidate_in_any_interval"},
    }


def build_three_date_project(root: str | Path, backend: str = "dod", seed: int = 7,
                             nrows: int = 240, ncols: int = 320, cell: float = 1.0,
                             noise: float | None = None, density: float = 8.0) -> tuple[Path, dict]:
    """Write a synthetic three-date project under ``root``. Returns (manifest path, truth)."""
    root = Path(root)
    root.mkdir(parents=True, exist_ok=True)
    grid = Grid(400000.0, 5200000.0, cell, nrows, ncols, synth.SYNTH_CRS)
    noise = noise if noise is not None else (0.10 if backend == "dod" else 0.03)
    base = synth.make_terrain(nrows, ncols, cell, seed=seed, p90_slope_deg=24.0)
    feats = truth_features(grid, noise)
    masks = {k: synth.disc(grid, *f["centre"], f["radius"]) for k, f in feats.items()}

    surfaces = [base.copy()]
    for step in range(2):
        z = surfaces[-1].copy()
        for k, f in feats.items():
            z[masks[k]] += f["steps"][step]
        surfaces.append(z)

    # coverage gap in the third survey, over feature D
    gap = synth.disc(grid, *feats["D"]["centre"], feats["D"]["radius"] * 1.8)
    rng = np.random.default_rng(seed + 100)
    surveys = []
    for i, (z, date) in enumerate(zip(surfaces, DATES), start=1):
        sid = f"s{i}"
        if backend == "dod":
            zz = z + rng.normal(0.0, noise, z.shape)
            if i == 3:
                zz[gap] = np.nan
            synth.write_dem(root / f"{sid}.tif", zz, grid)
            path, kind = f"{sid}.tif", "dem"
        else:
            keep = ~gap if i == 3 else None
            synth.write_laz(root / f"{sid}.laz", synth.sample_cloud(z, grid, density, noise, seed + i, keep))
            path, kind = f"{sid}.laz", "pointcloud"
        surveys.append({"id": sid, "kind": kind, "path": path, "acquisition_date": date,
                        "source": synth.SYNTH_SOURCE, "license": "n/a (synthetic)",
                        "crs": synth.SYNTH_CRS, "vertical_reference": "synthetic datum", "units": "m"})

    # stable ground = everything outside generous boxes around the planted features
    unstable = []
    for k, f in feats.items():
        cx, cy = f["centre"]
        rr = f["radius"] * 2.2
        unstable.append({"type": "Feature", "properties": {"feature": k}, "geometry": {
            "type": "Polygon", "coordinates": [[[cx - rr, cy - rr], [cx + rr, cy - rr], [cx + rr, cy + rr],
                                                [cx - rr, cy + rr], [cx - rr, cy - rr]]]}})
    (root / "unstable_areas.geojson").write_text(json.dumps(
        {"type": "FeatureCollection", "swort_crs": synth.SYNTH_CRS, "features": unstable}))

    xmin, ymin, xmax, ymax = grid.bounds()
    asset = {"type": "FeatureCollection", "swort_crs": synth.SYNTH_CRS, "features": [{
        "type": "Feature", "properties": {"asset_id": "SYN-LINE-1", "name": "SYNTHETIC corridor line"},
        "geometry": {"type": "LineString", "coordinates": [
            [xmin + 0.05 * (xmax - xmin), ymax - 0.45 * (ymax - ymin)],
            [xmin + 0.95 * (xmax - xmin), ymax - 0.50 * (ymax - ymin)]]}}]}
    (root / "synthetic_asset.geojson").write_text(json.dumps(asset))

    block = 20 * cell
    manifest = {
        "schema": "swort.terrain_project/1", "project_id": f"SYNTHETIC-3DATE-{backend.upper()}",
        "title": f"SYNTHETIC three-date example ({backend} backend)", "data_status": "synthetic",
        "crs": synth.SYNTH_CRS, "vertical_reference": "synthetic datum", "units": "m",
        "surveys": surveys,
        "stable_areas": {"mode": "outside_polygons", "paths": ["unstable_areas.geojson"],
                         "status": "synthetic", "split": {"method": "checkerboard", "block_m": block}},
        "alignment": {"method": "none"},
        "assets": {"path": "synthetic_asset.geojson", "status": "synthetic", "buffer_m": 40 * cell},
        "comparison": ({"backend": "dod", "min_cells": 4} if backend == "dod" else
                       {"backend": "m3c2", "core_spacing_m": cell, "cyl_radius_m": cell,
                        "normal_radii_m": [2 * cell, 4 * cell], "max_distance_m": 5.0, "min_cells": 4}),
        "priority_rules": {
            "source": "EXAMPLE rule set (illustrative; not a customer's)",
            "rules": [{"label": "inspect_first", "direction": "surface_lowering", "max_distance_to_asset_m": 40 * cell},
                      {"label": "inspect", "max_distance_to_asset_m": 80 * cell}],
            "default": "routine_review"},
    }
    path = root / "project.json"
    path.write_text(json.dumps(manifest, indent=2) + "\n")
    truth = {"grid": grid, "noise": noise, "features": feats, "masks": masks, "gap": gap}
    return path, truth
