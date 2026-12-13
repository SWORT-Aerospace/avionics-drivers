#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 SWORT LLC
"""Independently assessable evidence for the real Longyearbyen example.

There is no ground truth of elevation change for this site in this repository.
What does exist independently of the comparison is the Norwegian Polar
Institute's glacier outlines. Glaciers in Svalbard thinned between 1990 and
2009, so real surface lowering should concentrate inside those outlines, and a
detection on ground that is neither glacier nor glacier margin is more likely
an artefact or a small real change that cannot be confirmed here.

This script reports where the detected change falls relative to the outlines.
It is a plausibility check, not an accuracy validation: it says nothing about
whether the magnitudes are right.

    python tools/real_data_evidence.py data/runs/longyearbyen [--json out.json]
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np

from terrainwatch import measure as M
from terrainwatch.io import Grid, rasterize, read_geometries

HERE = Path(__file__).resolve().parents[1]
OUTLINES = [HERE / "data" / "longyearbyen" / "glacier_mask" / f"CryoClim_GAO_SJ_{y}.shp" for y in ("1990", "2010")]


def evidence(run_dir: Path) -> dict:
    f = json.loads((run_dir / "findings.json").read_text())
    iv = f["intervals"][0]
    with np.load(run_dir / "arrays_I1.npz") as z:
        d, state, labels = z["d"], z["state"], z["labels"]
    g = f["grid"]
    grid = Grid(g["x0"], g["y0"], g["cell_m"], g["nrows"], g["ncols"], g["crs"])
    feats = []
    for p in OUTLINES:
        ff, _ = read_geometries(p, grid.crs, bounds=grid.bounds())
        feats += ff
    glacier = rasterize(feats, grid, all_touched=True)
    cand = labels > 0
    low, gain = cand & (d < 0), cand & (d > 0)
    areas = np.array([c["area_m2"] for c in iv["candidates"]])
    top = min(20, len(iv["candidates"]))
    top_on = sum(1 for i in range(1, top + 1) if glacier[labels == i].mean() > 0.5)
    a = iv["alignment"]
    after = a.get("horizontal_shift_diagnostic_after")

    def share(m):
        return None if m.sum() == 0 else round(float((m & glacier).sum() / m.sum()), 3)

    return {
        "project": f["project"]["project_id"], "alignment": a["method"],
        "coregistration": a.get("coregistration"),
        "glacier_share_of_site": round(float(glacier.mean()), 3),
        "independent_checkpoints_after_alignment": a["residual_after_checkpoints"],
        "apparent_horizontal_shift_before_m": round(a["horizontal_shift_diagnostic"]["magnitude_m"], 2),
        "apparent_horizontal_shift_after_m": None if after is None else round(after["magnitude_m"], 2),
        "detection_limit_by_slope_class_m": [round(c["lod_m"], 2) for c in iv["uncertainty"]["by_slope_class"]],
        "candidates": len(iv["candidates"]),
        "candidates_at_least_1_ha": int((areas >= 1e4).sum()),
        "candidates_at_least_10_ha": int((areas >= 1e5).sum()),
        "candidate_area_share_of_site": round(float(cand.mean()), 4),
        "lowering_area_inside_glacier_outlines": share(low),
        "gain_area_inside_glacier_outlines": share(gain),
        "all_candidate_area_inside_glacier_outlines": share(cand),
        "cells_detected_on_glacier": round(float((state[glacier] == M.DETECTED).mean()), 3),
        "cells_detected_off_glacier": round(float((state[~glacier] == M.DETECTED).mean()), 3),
        f"largest_{top}_candidates_mostly_on_glacier": top_on,
        "compute_seconds": iv["timing"]["compute_seconds"],
        "meaning": "plausibility check against independently mapped glacier outlines; not an accuracy validation",
    }


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("run_dirs", nargs="+")
    ap.add_argument("--json")
    a = ap.parse_args()
    results = [evidence(Path(r)) for r in a.run_dirs]
    for r in results:
        print(f"\n== {r['project']} (alignment: {r['alignment']})")
        for k, v in r.items():
            if k not in ("project", "alignment", "coregistration"):
                print(f"   {k} = {v}")
    if a.json:
        Path(a.json).write_text(json.dumps(results, indent=2) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
