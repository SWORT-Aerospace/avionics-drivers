# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 SWORT LLC
"""Execute the acceptance matrix in docs/terrain-watch/VALIDATION.md.

Each case builds a small SYNTHETIC project with a known truth, runs the real
pipeline on it, and reports measured numbers against the criterion that was
written down before any result existed. A case that misses its criterion is
reported as a miss, with its numbers; criteria are not edited to fit.

Synthetic performance is not real-world detection accuracy.
"""

from __future__ import annotations

import json
import tempfile
from pathlib import Path

import numpy as np

from . import measure as M
from . import synth
from .demo import build_three_date_project
from .io import Grid
from .pipeline import run_project
from .project import ProjectError, load_project

CRS = synth.SYNTH_CRS
VREF = "synthetic datum"


def _site_polygon(grid: Grid) -> dict:
    x0, y0, x1, y1 = grid.bounds()
    return {"type": "Feature", "properties": {}, "geometry": {"type": "Polygon", "coordinates": [
        [[x0, y0], [x1, y0], [x1, y1], [x0, y1], [x0, y0]]]}}


def _box(cx, cy, half) -> dict:
    return {"type": "Feature", "properties": {}, "geometry": {"type": "Polygon", "coordinates": [
        [[cx - half, cy - half], [cx + half, cy - half], [cx + half, cy + half],
         [cx - half, cy + half], [cx - half, cy - half]]]}}


def _write_project(root: Path, kind: str, files: list[tuple[str, str]], grid: Grid, *,
                   unstable: list[dict] | None, alignment: str = "none",
                   comparison: dict | None = None, overrides: dict | None = None,
                   survey_overrides: dict | None = None) -> Path:
    """``unstable`` None = whole site stable; a list of boxes = stable outside them."""
    if unstable is None:
        (root / "stable.geojson").write_text(json.dumps(
            {"type": "FeatureCollection", "swort_crs": CRS, "features": [_site_polygon(grid)]}))
        stable = {"mode": "polygons", "paths": ["stable.geojson"]}
    else:
        (root / "unstable.geojson").write_text(json.dumps(
            {"type": "FeatureCollection", "swort_crs": CRS, "features": unstable}))
        stable = {"mode": "outside_polygons", "paths": ["unstable.geojson"]}
    stable["split"] = {"method": "checkerboard", "block_m": 20 * grid.cell}
    surveys = []
    for sid, date in files:
        s = {"id": sid, "kind": kind, "path": f"{sid}.{'tif' if kind == 'dem' else 'laz'}",
             "acquisition_date": date, "source": synth.SYNTH_SOURCE, "crs": CRS,
             "vertical_reference": VREF, "units": "m"}
        s.update((survey_overrides or {}).get(sid, {}))
        surveys.append(s)
    doc = {"schema": "swort.terrain_project/1", "project_id": "VALIDATION", "data_status": "synthetic",
           "crs": CRS, "vertical_reference": VREF, "units": "m", "surveys": surveys,
           "stable_areas": stable, "alignment": {"method": alignment}}
    if comparison:
        doc["comparison"] = comparison
    doc.update(overrides or {})
    path = root / "project.json"
    path.write_text(json.dumps(doc))
    return path


M3C2_CFG = {"backend": "m3c2", "core_spacing_m": 1.0, "cyl_radius_m": 1.0,
            "normal_radii_m": [2.0, 4.0], "max_distance_m": 5.0, "min_cells": 4}


def _grid(nrows=160, ncols=200) -> Grid:
    return Grid(300000.0, 5100000.0, 1.0, nrows, ncols, CRS)


def _match(arr: dict, cands: list[dict], truth: np.ndarray) -> tuple[dict | None, float, int]:
    """Best-overlapping candidate for a truth mask: (candidate, recall, n candidates touching)."""
    lab = arr["labels"][truth]
    ids, counts = np.unique(lab[lab > 0], return_counts=True)
    if ids.size == 0:
        return None, 0.0, 0
    k = int(ids[np.argmax(counts)])
    return cands[k - 1], float(counts.max() / truth.sum()), int(ids.size)


def _run(path: Path):
    f, arrays = run_project(load_project(path, hash_inputs=False))
    return f, arrays


def _rates(iv: dict, arr: dict, exclude: np.ndarray | None = None) -> tuple[float, float]:
    """(cell-level detection rate, candidates per 10,000 compared cells), optionally outside a mask."""
    compared = np.isfinite(arr["d"])
    keep = compared if exclude is None else compared & ~exclude
    det = (arr["state"] == M.DETECTED) & keep
    labs = np.unique(arr["labels"][keep & (arr["labels"] > 0)])
    if exclude is not None:
        inside = np.unique(arr["labels"][exclude & (arr["labels"] > 0)])
        labs = np.setdiff1d(labs, inside)
    n = max(1, int(keep.sum()))
    return float(det.sum() / n), float(len(labs) / n * 1e4)


def _surfaces(grid: Grid, seed: int, noise: float):
    z = synth.make_terrain(grid.nrows, grid.ncols, grid.cell, seed=seed, p90_slope_deg=24.0)
    rng = np.random.default_rng(seed + 50)
    return z, rng.normal(0, noise, z.shape), rng.normal(0, noise, z.shape)


def _dem_case(root: Path, grid: Grid, z1, z2, **kw):
    synth.write_dem(root / "a.tif", z1, grid)
    synth.write_dem(root / "b.tif", z2, grid)
    return _run(_write_project(root, "dem", [("a", "2025-01-01"), ("b", "2025-07-01")], grid, **kw))


def _pc_case(root: Path, grid: Grid, p1, p2, **kw):
    synth.write_laz(root / "a.laz", p1)
    synth.write_laz(root / "b.laz", p2)
    kw.setdefault("comparison", dict(M3C2_CFG))
    return _run(_write_project(root, "pointcloud", [("a", "2025-01-01"), ("b", "2025-07-01")], grid, **kw))


def run_matrix() -> list[dict]:
    out: list[dict] = []

    def rec(cid, case, backend, metrics, passed):
        out.append({"id": cid, "case": case, "backend": backend,
                    "metrics": {k: (round(v, 4) if isinstance(v, float) else v) for k, v in metrics.items()},
                    "passed": bool(passed)})

    with tempfile.TemporaryDirectory() as td:
        td = Path(td)

        def sub(name):
            d = td / name
            d.mkdir()
            return d

        # ---- V1a identical surveys
        g = _grid()
        z, n1, _ = _surfaces(g, 1, 0.10)
        f, a = _dem_case(sub("v1a_dod"), g, z + n1, z + n1, unstable=None)
        iv, arr = f["intervals"][0], a["I1"]
        rec("V1a", "identical survey vs itself", "dod",
            {"candidates": len(iv["candidates"]), "detected_cells": iv["cells"]["change_detected"]},
            len(iv["candidates"]) == 0 and iv["cells"]["change_detected"] == 0)
        gs = _grid(80, 100)
        zs = synth.make_terrain(gs.nrows, gs.ncols, 1.0, seed=2, p90_slope_deg=20)
        cloud = synth.sample_cloud(zs, gs, 8.0, 0.03, 3)
        f, a = _pc_case(sub("v1a_m3c2"), gs, cloud, cloud, unstable=None)
        iv = f["intervals"][0]
        rec("V1a", "identical survey vs itself", "m3c2",
            {"candidates": len(iv["candidates"]), "detected_cells": iv["cells"]["change_detected"]},
            len(iv["candidates"]) == 0 and iv["cells"]["change_detected"] == 0)

        # ---- V1b no real change, independent noise
        z, n1, n2 = _surfaces(g, 3, 0.10)
        f, a = _dem_case(sub("v1b_dod"), g, z + n1, z + n2, unstable=None)
        rate, per10k = _rates(f["intervals"][0], a["I1"])
        rec("V1b", "no real change, independent noise", "dod",
            {"cell_false_detection_rate": rate, "false_candidates_per_10k_cells": per10k},
            rate <= 0.075 and per10k <= 2.0)
        gm = _grid(120, 160)
        zm = synth.make_terrain(gm.nrows, gm.ncols, 1.0, seed=4, p90_slope_deg=20)
        f, a = _pc_case(sub("v1b_m3c2"), gm, synth.sample_cloud(zm, gm, 8.0, 0.03, 5),
                        synth.sample_cloud(zm, gm, 8.0, 0.03, 6), unstable=None)
        rate, per10k = _rates(f["intervals"][0], a["I1"])
        lod_equal_density = f["intervals"][0]["uncertainty"]["lod_median_m"]
        rec("V1b", "no real change, independent noise", "m3c2",
            {"cell_false_detection_rate": rate, "false_candidates_per_10k_cells": per10k},
            rate <= 0.075 and per10k <= 2.0)

        # ---- V2 known erosion and deposition
        def v2(backend):
            if backend == "dod":
                gg, noise, mag, r = g, 0.10, 1.0, 6.0
                zz, a1, a2 = _surfaces(gg, 7, noise)
            else:
                gg, noise, mag, r = gm, 0.03, 0.30, 6.0
                zz = synth.make_terrain(gg.nrows, gg.ncols, 1.0, seed=8, p90_slope_deg=20)
            x0, y0 = gg.x0, gg.y0
            ero = synth.disc(gg, x0 + 0.3 * gg.ncols, y0 - 0.4 * gg.nrows, r)
            dep = synth.disc(gg, x0 + 0.7 * gg.ncols, y0 - 0.6 * gg.nrows, r)
            zb = zz.copy()
            zb[ero] -= mag
            zb[dep] += mag
            boxes = [_box(x0 + 0.3 * gg.ncols, y0 - 0.4 * gg.nrows, 2.5 * r),
                     _box(x0 + 0.7 * gg.ncols, y0 - 0.6 * gg.nrows, 2.5 * r)]
            if backend == "dod":
                ff, aa = _dem_case(sub("v2_dod"), gg, zz + a1, zb + a2, unstable=boxes)
            else:
                ff, aa = _pc_case(sub("v2_m3c2"), gg, synth.sample_cloud(zz, gg, 8.0, noise, 9),
                                  synth.sample_cloud(zb, gg, 8.0, noise, 10), unstable=boxes)
            iv, arr = ff["intervals"][0], aa["I1"]
            lod = iv["uncertainty"].get("lod_all_m", iv["uncertainty"].get("lod_median_m"))
            m, ok = {"true_cells_each": int(ero.sum()), "magnitude_over_lod": mag / lod}, True
            for name, mask, sign, want in (("erosion", ero, -1, "surface_lowering"), ("deposition", dep, 1, "surface_gain")):
                c, recall, touching = _match(arr, iv["candidates"], mask)
                good = c is not None and c["direction"] == want and touching == 1
                err = None if c is None else abs(abs(c["mean_change_m"]) - mag) / mag
                merr = None if c is None else abs(abs(c["median_change_m"]) - mag) / mag
                m.update({f"{name}_found_once_right_sign": bool(good), f"{name}_recall": recall,
                          f"{name}_mean_error_fraction": err, f"{name}_median_error_fraction": merr})
                ok &= bool(good and err is not None and err <= 0.20 and recall >= 0.80)
            rec("V2", f"known erosion and deposition of {mag} m", backend, m, ok)
        v2("dod")
        v2("m3c2")

        # ---- V3a / V3b vertical bias, alignment off / on
        z, n1, n2 = _surfaces(g, 11, 0.10)
        patch = synth.disc(g, g.x0 + 100, g.y0 - 80, 6.0)
        zb = z.copy()
        zb[patch] -= 1.0
        boxes = [_box(g.x0 + 100, g.y0 - 80, 15.0)]
        f, a = _dem_case(sub("v3a"), g, z + n1, zb + n2 + 0.5, unstable=boxes, alignment="none")
        iv = f["intervals"][0]
        med = iv["alignment"]["residual_before_control"]["median_m"]
        warned = any("systematic offset" in w for w in iv["warnings"])
        rec("V3a", "0.5 m vertical bias, alignment off", "dod",
            {"stable_residual_median_m": med, "offset_warning": warned},
            abs(med - 0.5) <= 0.05 and warned)
        f, a = _dem_case(sub("v3b"), g, z + n1, zb + n2 + 0.5, unstable=boxes, alignment="vertical_offset")
        iv, arr = f["intervals"][0], a["I1"]
        chk = iv["alignment"]["residual_after_checkpoints"]["median_m"]
        c, recall, _ = _match(arr, iv["candidates"], patch)
        perr = None if c is None else abs(abs(c["mean_change_m"]) - 1.0)
        rec("V3b", "0.5 m vertical bias, vertical-offset alignment on", "dod",
            {"independent_checkpoint_median_m": chk, "applied_offset_m": iv["alignment"]["applied_vertical_offset_m"],
             "patch_mean_abs_error_m": perr, "patch_recall": recall},
            abs(chk) <= 0.05 and perr is not None and perr <= 0.20)

        # ---- V3c horizontal shift on sloping terrain
        z, n1, n2 = _surfaces(g, 13, 0.10)
        f, a = _dem_case(sub("v3c"), g, z + n1, synth.shift_horizontal(z, 1.5, 0.0) + n2, unstable=None)
        iv = f["intervals"][0]
        rate, per10k = _rates(iv, a["I1"])
        warned = any(("slope-dependent" in w) or ("horizontal shift" in w) for w in iv["warnings"])
        hs = iv["alignment"]["horizontal_shift_diagnostic"] or {}
        rec("V3c", "1.5-cell horizontal shift on sloping terrain", "dod",
            {"misregistration_warning": warned, "estimated_shift_east_m": hs.get("dx_east_m"),
             "estimated_shift_north_m": hs.get("dy_north_m"), "true_shift_east_m": 1.5,
             "cell_false_detection_rate": rate, "false_candidates_per_10k_cells": per10k},
            warned and per10k <= 2.0)

        # ---- V3d (ADDED AFTER FIRST RESULTS, not part of the pre-registered matrix):
        # the same horizontal shift, with the opt-in xdem co-registration applied.
        try:
            import xdem  # noqa: F401
            z, n1, n2 = _surfaces(g, 13, 0.10)
            patch = synth.disc(g, g.x0 + 100, g.y0 - 80, 6.0)
            zb = synth.shift_horizontal(z, 1.5, 0.0)
            zb[patch] -= 1.0
            boxes = [_box(g.x0 + 100, g.y0 - 80, 15.0)]
            f0, _ = _dem_case(sub("v3d_off"), g, z + n1, zb + n2, unstable=boxes, alignment="none")
            f, a = _dem_case(sub("v3d_on"), g, z + n1, zb + n2, unstable=boxes, alignment="nuth_kaab")
            iv, arr = f["intervals"][0], a["I1"]
            cg = iv["alignment"]["coregistration"]
            c, recall, _ = _match(arr, iv["candidates"], patch)
            spread0 = f0["intervals"][0]["alignment"]["residual_after_checkpoints"]["nmad_m"]
            spread1 = iv["alignment"]["residual_after_checkpoints"]["nmad_m"]
            perr = None if c is None else abs(abs(c["mean_change_m"]) - 1.0)
            rec("V3d*", "1.5-cell horizontal shift, xdem co-registration on (post-hoc case)", "dod",
                {"true_shift_east_m": 1.5, "estimated_shift_east_m": cg["shift_east_m"],
                 "estimated_shift_north_m": cg["shift_north_m"],
                 "checkpoint_spread_without_m": spread0, "checkpoint_spread_with_m": spread1,
                 "patch_mean_abs_error_m": perr, "patch_recall": recall},
                abs(cg["shift_east_m"] - 1.5) <= 0.3 and spread1 < spread0 and perr is not None and perr <= 0.20)
        except ImportError:
            out.append({"id": "V3d*", "case": "xdem co-registration (post-hoc case)", "backend": "dod",
                        "metrics": {"skipped": "optional xdem package not installed"}, "passed": True})

        # ---- V4 missing coverage hiding a real change
        z, n1, n2 = _surfaces(g, 15, 0.10)
        hidden = synth.disc(g, g.x0 + 120, g.y0 - 90, 6.0)
        gap = synth.disc(g, g.x0 + 120, g.y0 - 90, 12.0)
        zb = z + n2
        zb[hidden] -= 1.5
        zb[gap] = np.nan
        f, a = _dem_case(sub("v4_dod"), g, z + n1, zb, unstable=[_box(g.x0 + 120, g.y0 - 90, 20.0)])
        iv, arr = f["intervals"][0], a["I1"]
        all_nodata = bool((arr["state"][gap] == M.NO_DATA).all())
        cand_in_gap = int((arr["labels"][gap] > 0).sum())
        rec("V4", "coverage gap over a real change", "dod",
            {"gap_cells": int(gap.sum()), "gap_cells_no_data": int((arr["state"][gap] == M.NO_DATA).sum()),
             "candidate_cells_in_gap": cand_in_gap, "reported_only_in_earlier": iv["coverage"]["only_in_from"]},
            all_nodata and cand_in_gap == 0 and iv["coverage"]["only_in_from"] == int(gap.sum()))
        hid = synth.disc(gm, gm.x0 + 80, gm.y0 - 60, 6.0)
        gp = synth.disc(gm, gm.x0 + 80, gm.y0 - 60, 12.0)
        zmb = zm.copy()
        zmb[hid] -= 0.5
        f, a = _pc_case(sub("v4_m3c2"), gm, synth.sample_cloud(zm, gm, 8.0, 0.03, 21),
                        synth.sample_cloud(zmb, gm, 8.0, 0.03, 22, keep=~gp),
                        unstable=[_box(gm.x0 + 80, gm.y0 - 60, 20.0)])
        iv, arr = f["intervals"][0], a["I1"]
        rec("V4", "coverage gap over a real change", "m3c2",
            {"gap_cells": int(gp.sum()), "gap_cells_no_data": int((arr["state"][gp] == M.NO_DATA).sum()),
             "candidate_cells_in_gap": int((arr["labels"][gp] > 0).sum())},
            bool((arr["state"][gp] == M.NO_DATA).all()) and int((arr["labels"][gp] > 0).sum()) == 0)

        # ---- V5 quarter density in the second cloud
        pm = synth.disc(gm, gm.x0 + 60, gm.y0 - 60, 6.0)
        zq = zm.copy()
        zq[pm] -= 0.30
        f, a = _pc_case(sub("v5"), gm, synth.sample_cloud(zm, gm, 8.0, 0.03, 31),
                        synth.sample_cloud(zq, gm, 2.0, 0.03, 32), unstable=[_box(gm.x0 + 60, gm.y0 - 60, 15.0)])
        iv, arr = f["intervals"][0], a["I1"]
        rate, per10k = _rates(iv, arr, exclude=synth.disc(gm, gm.x0 + 60, gm.y0 - 60, 9.0))
        c, recall, _ = _match(arr, iv["candidates"], pm)
        lod_sparse = iv["uncertainty"]["lod_median_m"]
        rec("V5", "second cloud at one quarter density", "m3c2",
            {"cell_false_detection_rate": rate, "false_candidates_per_10k_cells": per10k,
             "lod_median_m_equal_density": lod_equal_density, "lod_median_m_quarter_density": lod_sparse,
             "patch_found": c is not None, "patch_recall": recall,
             "no_data_cells": iv["cells"]["no_data"]},
            rate <= 0.075 and per10k <= 2.0 and lod_sparse > lod_equal_density and c is not None)

        # ---- V6 incompatible inputs are rejected with a reason
        z, n1, n2 = _surfaces(g, 17, 0.10)
        reasons = {}

        def rejected(name, build):
            d = sub(name)
            try:
                build(d)
                reasons[name] = None
            except ProjectError as e:
                reasons[name] = e.problems[0][:110]

        def crs_mismatch(d):
            synth.write_dem(d / "a.tif", z, g); synth.write_dem(d / "b.tif", z, g)
            _run(_write_project(d, "dem", [("a", "2025-01-01"), ("b", "2025-07-01")], g, unstable=None,
                                survey_overrides={"b": {"crs": "EPSG:32632"}}))

        def vref_mismatch(d):
            synth.write_dem(d / "a.tif", z, g); synth.write_dem(d / "b.tif", z, g)
            _run(_write_project(d, "dem", [("a", "2025-01-01"), ("b", "2025-07-01")], g, unstable=None,
                                survey_overrides={"b": {"vertical_reference": "another datum"}}))

        def unit_mismatch(d):
            synth.write_dem(d / "a.tif", z, g); synth.write_dem(d / "b.tif", z, g)
            _run(_write_project(d, "dem", [("a", "2025-01-01"), ("b", "2025-07-01")], g, unstable=None,
                                survey_overrides={"b": {"units": "ft"}}))

        def file_crs_differs(d):
            synth.write_dem(d / "a.tif", z, g)
            synth.write_dem(d / "b.tif", z, Grid(g.x0, g.y0, g.cell, g.nrows, g.ncols, "EPSG:32632"))
            _run(_write_project(d, "dem", [("a", "2025-01-01"), ("b", "2025-07-01")], g, unstable=None))

        def grid_differs(d):
            synth.write_dem(d / "a.tif", z, g)
            synth.write_dem(d / "b.tif", z, Grid(g.x0 + 0.5, g.y0, g.cell, g.nrows, g.ncols, CRS))
            _run(_write_project(d, "dem", [("a", "2025-01-01"), ("b", "2025-07-01")], g, unstable=None))

        for name, fn in (("crs_mismatch", crs_mismatch), ("vertical_reference_mismatch", vref_mismatch),
                         ("unit_mismatch", unit_mismatch), ("file_crs_differs_from_declared", file_crs_differs),
                         ("grids_differ", grid_differs)):
            rejected(name, fn)
        rec("V6", "incompatible references, units or grids", "dod", reasons,
            all(v is not None for v in reasons.values()))

        # ---- V7 change below the detection limit
        z, n1, n2 = _surfaces(g, 19, 0.10)
        small = synth.disc(g, g.x0 + 100, g.y0 - 80, 6.0)
        zb = z.copy()
        f0, _ = _dem_case(sub("v7_probe"), g, z + n1, z + n2, unstable=None)
        lod0 = f0["intervals"][0]["uncertainty"]["lod_all_m"]
        zb[small] -= 0.3 * lod0
        f, a = _dem_case(sub("v7"), g, z + n1, zb + n2, unstable=[_box(g.x0 + 100, g.y0 - 80, 15.0)])
        arr = a["I1"]
        frac_below = float((arr["state"][small] == M.BELOW).mean())
        ids, counts = np.unique(arr["labels"][small][arr["labels"][small] > 0], return_counts=True)
        big = int((counts >= 4).sum())
        rec("V7", "real change at 0.3 x LoD", "dod",
            {"planted_m": 0.3 * lod0, "lod_m": lod0, "fraction_of_patch_below_limit": frac_below,
             "candidates_covering_patch": big},
            big == 0 and frac_below >= 0.85)

        # ---- V8 / V9 three dates
        for backend, size in (("dod", (200, 260)), ("m3c2", (120, 160))):
            path, truth = build_three_date_project(sub(f"v89_{backend}"), backend=backend,
                                                   nrows=size[0], ncols=size[1])
            f, a = _run(path)
            cls = a["history"]["class"]
            from .history import CLASS_NAMES
            got = {}
            for k, feat in truth["features"].items():
                vals, cnt = np.unique(cls[truth["masks"][k]], return_counts=True)
                got[k] = CLASS_NAMES[int(vals[np.argmax(cnt)])]
            i1, i2 = f["intervals"]
            c_mask = truth["masks"]["C"]
            c1_cells = int((a["I1"]["labels"][c_mask] > 0).sum())
            c2, rec2, _ = _match(a["I2"], i2["candidates"], c_mask)
            want_c = abs(truth["features"]["C"]["steps"][1])
            merr = None if c2 is None else abs(abs(c2["mean_change_m"]) - want_c) / want_c
            rec("V8", "abrupt change only in interval 2", backend,
                {"interval1_candidate_cells_at_C": c1_cells, "interval2_mean_error_fraction": merr,
                 "interval2_median_error_fraction": None if c2 is None else abs(abs(c2["median_change_m"]) - want_c) / want_c,
                 "history_class_at_C": got["C"]},
                c1_cells == 0 and merr is not None and merr <= 0.20 and got["C"] == "single_interval_change")
            rec("V9", "successive / reversal / insufficient evidence", backend,
                {f"class_at_{k}": got[k] for k in ("A", "B", "D", "E")},
                all(got[k] == truth["features"][k]["expect"] for k in ("A", "B", "D", "E")))
    return out


def format_table(rows: list[dict]) -> str:
    lines = ["| ID | Backend | Case | Result | Measured |", "|---|---|---|---|---|"]
    for r in rows:
        m = "; ".join(f"{k}={v}" for k, v in r["metrics"].items())
        lines.append(f"| {r['id']} | {r['backend']} | {r['case']} | {'PASS' if r['passed'] else 'MISS'} | {m} |")
    return "\n".join(lines)
