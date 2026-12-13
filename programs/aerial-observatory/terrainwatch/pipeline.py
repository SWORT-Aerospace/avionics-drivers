# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 SWORT LLC
"""Run a project end to end and assemble the findings.

Order of work, each step recorded in the output:

1. load the surveys read-only and check they are compatible;
2. report coverage and overlap;
3. split declared stable areas into alignment controls and independent
   checkpoints, and record residuals on both before any alignment;
4. apply an alignment only if the project asks for one, estimated only from the
   controls;
5. compare with the backend that suits the data;
6. derive the level of detection from the independent checkpoints, or from a
   provider-stated uncertainty, or withhold significance;
7. group detected cells into candidates, attach asset proximity;
8. relate intervals across dates without smoothing or prediction.
"""

from __future__ import annotations

import datetime as _dt
import json
import time
from pathlib import Path

import numpy as np
from scipy import ndimage

from . import PROCESSING_VERSION, __version__
from . import history as H
from . import measure as M
from .io import Grid, bin_points, grid_for_points, rasterize, read_dem, read_geometries, read_pointcloud
from .project import Project, ProjectError, Survey

FINDINGS_SCHEMA = "swort.terrain_findings/1"
REVIEW_SCHEMA = "swort.terrain_review/1"
REVIEW_STATES = ("unreviewed", "confirmed", "rejected", "needs_data")

DISCLAIMERS = [
    "Candidates are measured differences between surveys. They are not a diagnosis of cause.",
    "A cell below the detection limit is not 'no change', and an unobserved area is not 'stable' or 'safe'.",
    "Proximity to an asset is horizontal distance only. It is not an assessment of engineering risk.",
    "Nothing here predicts failure or certifies anything. A qualified engineer decides what to inspect.",
]


def _survey_record(s: Survey) -> dict:
    return {"id": s.id, "kind": s.kind, "file": s.path.name, "sha256": s.sha256,
            "acquisition_date": s.acquisition_date, "source": s.source, "license": s.license,
            "crs": s.crs, "vertical_reference": s.vertical_reference, "units": s.units,
            "vertical_uncertainty_m": s.vertical_uncertainty_m,
            "registration_error_m": s.registration_error_m, "notes": s.notes}


def _load_surveys(p: Project) -> tuple[Grid, dict]:
    """Returns the common grid and per-survey data: {'z', 'covered', 'points'?}."""
    data: dict = {}
    if p.surveys[0].kind == "dem":
        grid = None
        for s in p.surveys:
            z, g = read_dem(s.path, s.crs)
            if grid is None:
                grid = g
            elif g != grid:
                raise ProjectError([f"survey {s.id}: grid differs from the first survey "
                                    f"({g.to_dict()} vs {grid.to_dict()}); resampling surveys onto a "
                                    "common grid is not implemented, and is not done silently"])
            data[s.id] = {"z": z, "covered": np.isfinite(z)}
        return grid, data
    clouds = {}
    problems = []
    for s in p.surveys:
        pts, file_crs = read_pointcloud(s.path)
        if file_crs is not None:
            from .io import _same_crs
            if not _same_crs(s.crs, file_crs):
                problems.append(f"survey {s.id}: file CRS {file_crs} differs from declared {s.crs}")
        clouds[s.id] = (pts, file_crs)
    if problems:
        raise ProjectError(problems)
    spacing = float(p.comparison.get("core_spacing_m", 1.0))
    grid = grid_for_points([c[0] for c in clouds.values()], spacing, p.crs)
    min_pts = int(p.comparison.get("min_points_per_cell", 1))
    for sid, (pts, file_crs) in clouds.items():
        count, zmed = bin_points(pts, grid)
        data[sid] = {"points": pts, "z": zmed, "count": count, "covered": count >= min_pts,
                     "crs_in_file": file_crs, "n_points": int(len(pts))}
    return grid, data


def _stable_masks(p: Project, grid: Grid):
    sa = p.stable_areas
    if sa.get("mode", "none") == "none":
        return None, None, None, {"mode": "none", "note": "no stable areas declared"}
    feats, layers = [], []
    for rel in sa.get("paths", []):
        f, info = read_geometries(p.root / rel, p.crs, bounds=grid.bounds())
        feats += f
        layers.append(info)
    inside = rasterize(feats, grid, all_touched=True)
    buf = float(sa.get("buffer_m", 0.0))
    if sa["mode"] == "outside_polygons":
        if buf > 0:
            inside = ndimage.binary_dilation(inside, iterations=max(1, int(round(buf / grid.cell))))
        stable = ~inside
    else:
        if buf > 0:
            inside = ndimage.binary_erosion(inside, iterations=max(1, int(round(buf / grid.cell))))
        stable = inside
    split = sa.get("split") or {}
    block = float(split.get("block_m", 50 * grid.cell))
    cb = M.checkerboard(grid, block)
    # Optional third role: a contiguous region held out of every decision. It is
    # separated from the rest by a guard band, because neighbouring cells of an
    # elevation model share error and an interleaved split is not independent.
    heldout, hold_info = None, None
    ho = split.get("holdout")
    if ho:
        side, frac = ho.get("side", "east"), float(ho.get("fraction", 0.25))
        guard = float(ho.get("guard_m", block))
        rows, cols = np.indices(stable.shape)
        n_axis = grid.ncols if side in ("east", "west") else grid.nrows
        pos = cols if side in ("east", "west") else rows
        width, g_cells = int(round(frac * n_axis)), int(round(guard / grid.cell))
        far = side in ("east", "south")                       # rows increase southward
        region = pos >= n_axis - width if far else pos < width
        band = ((pos >= n_axis - width - g_cells) & ~region) if far else ((pos < width + g_cells) & ~region)
        heldout = stable & region
        stable_used = stable & ~region & ~band
        hold_info = {"method": "contiguous region", "side": side, "fraction": frac, "guard_m": guard,
                     "held_out_cells": int(heldout.sum()), "guard_band_stable_cells": int((stable & band).sum()),
                     "note": "never used for alignment, for accepting a co-registration, or for the detection limit"}
    else:
        stable_used = stable
    control, check = stable_used & cb, stable_used & ~cb
    info = {"mode": sa["mode"], "status": sa.get("status"), "layers": layers, "buffer_m": buf,
            "stable_cells": int(stable.sum()),
            "split": {"method": "checkerboard", "block_m": block,
                      "alignment_control_cells": int(control.sum()),
                      "independent_checkpoint_cells": int(check.sum()),
                      "note": "checkpoints are never used to estimate alignment",
                      "holdout": hold_info},
            "evidence_roles": {
                "calibration": "alignment-control cells: the vertical offset or co-registration is fitted here",
                "validation": ("checkpoint cells: used to ACCEPT OR REJECT a co-registration and to SET the "
                               "detection limit. They are independent of the alignment fit only. Residuals "
                               "and exceedance rates on them are not a held-out evaluation"),
                "held_out": ("a contiguous region behind a guard band, used for no decision; "
                             "results on it are reported after everything else is fixed" if ho else
                             "none declared: this run has no held-out evaluation evidence")}}
    return control, check, heldout, info


def _provider_lod(a: Survey, b: Survey, shape) -> tuple[np.ndarray | None, dict]:
    if a.vertical_uncertainty_m is None or b.vertical_uncertainty_m is None:
        return None, {"source": "none"}
    sig = float(np.hypot(a.vertical_uncertainty_m, b.vertical_uncertainty_m))
    return np.full(shape, M.Z95 * sig), {
        "source": "provider-stated vertical uncertainty, propagated",
        "formula": "LoD95 = 1.96 * sqrt(sigma1^2 + sigma2^2)", "lod_all_m": M.Z95 * sig,
        "assumption": "independent errors, uniform over the site; not verified here"}


def _offset_warning(st: dict | None) -> str | None:
    if st is None or st["n"] < M.MIN_STABLE_CELLS:
        return None
    se = 1.2533 * st["nmad_m"] / np.sqrt(st["n"])
    if abs(st["median_m"]) > 3 * se and abs(st["median_m"]) > 0.1 * st["nmad_m"]:
        return (f"systematic offset of {st['median_m']:+.3f} m on stable control areas before alignment "
                f"(robust spread {st['nmad_m']:.3f} m, n={st['n']})")
    return None


def _run_interval(p: Project, idx: int, a: Survey, b: Survey, grid: Grid, data: dict,
                  control, check, dist_grids, heldout=None) -> tuple[dict, dict]:
    t0 = time.perf_counter()
    A, B = data[a.id], data[b.id]
    backend = p.backend
    cmp_cfg = p.comparison
    min_cells = int(cmp_cfg.get("min_cells", 4))
    warnings: list[str] = []
    align_method = p.alignment.get("method", "none")
    stable_declared = control is not None

    # Residuals on stable areas before any alignment, from cell elevations.
    dz_cells = B["z"] - A["z"]
    before_control = M.stats(dz_cells, control) if stable_declared else None
    before_check = M.stats(dz_cells, check) if stable_declared else None
    w = _offset_warning(before_control)
    if w:
        warnings.append(w)
    if not stable_declared:
        warnings.append("no stable areas declared: alignment quality cannot be assessed from the data")

    hshift = M.horizontal_shift_diagnostic(dz_cells, A["z"], grid.cell, control) if stable_declared else None
    hshift_material = bool(hshift and hshift["magnitude_cells"] >= 0.2 and hshift["variance_explained"] >= 0.10)

    offset, applied, coreg, coreg_rejected, z_from = 0.0, False, None, None, A["z"]
    enough = before_control is not None and before_control["n"] >= M.MIN_STABLE_CELLS
    if align_method == "vertical_offset":
        if not enough:
            warnings.append("vertical-offset alignment requested but not applied: too few control cells")
        else:
            offset, applied = before_control["median_m"], True
    elif align_method == "nuth_kaab":
        if not enough:
            warnings.append("co-registration requested but not applied: too few control cells")
        else:
            # Accept the external solution only if it helps where it was NOT fitted.
            try:
                z_try, est = M.coregister_nuth_kaab(A["z"], B["z"], grid, control)
            except M.CoregistrationFailed as e:
                coreg_rejected = {"reason": f"co-registration failed ({e})"}
            else:
                s0, s1 = M.stats(dz_cells, check), M.stats(B["z"] - z_try, check)
                ok = (s0 is not None and s1 is not None and s1["n"] >= M.MIN_STABLE_CELLS
                      and s1["nmad_m"] < 0.98 * s0["nmad_m"])
                if ok:
                    z_from, coreg, applied = z_try, est, True
                else:
                    coreg_rejected = {**est, "reason": "did not reduce the robust spread on independent checkpoints",
                                      "checkpoint_spread_before_m": None if s0 is None else s0["nmad_m"],
                                      "checkpoint_spread_after_m": None if s1 is None else s1["nmad_m"]}
            if coreg_rejected is not None:
                warnings.append("co-registration was requested but its solution was REJECTED and not applied: "
                                + coreg_rejected["reason"] + ". Surveys are compared as delivered")

    slope = None
    params: dict
    if backend == "dod":
        d = M.compare_dod(z_from, B["z"]) - offset
        slope = M.slope_degrees(B["z"], grid.cell)
        params = {"cell_m": grid.cell, "min_cells": min_cells}
        method = "elevation-grid differencing (later minus earlier), vertical only"
        extra = {}
    else:
        cyl = float(cmp_cfg.get("cyl_radius_m", grid.cell))
        radii = [float(r) for r in cmp_cfg.get("normal_radii_m", [2 * grid.cell, 4 * grid.cell])]
        maxd = float(cmp_cfg.get("max_distance_m", 10.0))
        p2 = B["points"]
        if applied:
            p2 = p2.copy()                     # the original array is never modified
            p2[:, 2] -= offset
        res = M.compare_m3c2(A["points"], p2, grid, A["z"], cyl_radius=cyl, normal_radii=radii,
                             max_distance=maxd, registration_error=0.0)
        # A core cell is compared only where BOTH surveys have points in that
        # cell. M3C2's cylinder could otherwise borrow neighbouring points and
        # report a distance for ground the later survey never observed.
        both = A["covered"] & B["covered"]
        for key in ("d", "lod"):
            res[key][~both] = np.nan
        d = res["d"]
        params = {"core_spacing_m": grid.cell, "cyl_radius_m": cyl, "normal_radii_m": radii,
                  "max_distance_m": maxd, "min_cells": min_cells, "normal_orientation": "upward (+Z)",
                  "implementation": "py4dgeo M3C2"}
        method = "M3C2 distance along the local surface normal (Lague et al. 2013), computed by py4dgeo"
        extra = res

    after_control = M.stats(d, control) if stable_declared else None
    after_check = M.stats(d, check) if stable_declared else None
    hshift_after = (M.horizontal_shift_diagnostic(d, z_from, grid.cell, control)
                    if (stable_declared and backend == "dod" and applied) else None)
    if hshift_material:
        msg = (f"apparent horizontal shift of {hshift['magnitude_m']:.2f} m "
               f"(east {hshift['dx_east_m']:+.2f}, north {hshift['dy_north_m']:+.2f}) between the surveys as "
               f"delivered, explaining {100 * hshift['variance_explained']:.0f}% of the stable-ground residual variance. ")
        if coreg is not None:
            msg += ("Co-registration was applied; the same diagnostic afterwards gives "
                    + ("an unavailable estimate" if hshift_after is None else f"{hshift_after['magnitude_m']:.2f} m"))
        else:
            msg += "It is not corrected; differences on slopes include it"
        warnings.append(msg)

    # Level of detection: independent checkpoints, else provider-stated, else withheld.
    lod, uinfo = (None, {"source": "none"})
    if backend == "dod":
        if stable_declared:
            lod, uinfo = M.empirical_lod(d, check, slope)
        if lod is None:
            lod, uinfo2 = _provider_lod(a, b, d.shape)
            uinfo = uinfo2 if lod is not None else {**uinfo2, **({"reason": uinfo.get("reason")} if uinfo.get("reason") else {})}
    else:
        reg, basis, bias = None, None, 0.0
        stated = [s.registration_error_m for s in (a, b) if s.registration_error_m is not None]
        if after_check is not None and after_check["n"] >= M.MIN_STABLE_CELLS:
            reg, bias = after_check["nmad_m"], abs(after_check["median_m"])
            basis = "empirical: robust spread of M3C2 distances on independent stable checkpoints"
        elif stated:
            reg = float(np.sqrt(sum(v * v for v in stated)))
            basis = "provider-stated registration error"
        if reg is not None:
            lod = extra["lod"] + M.Z95 * reg + bias
            uinfo = {"source": basis, "registration_term_m": reg, "bias_term_m": bias,
                     "formula": "LoD95 = 1.96 * (sqrt(s1^2/n1 + s2^2/n2) + reg) + |median residual|",
                     "note": "local roughness and sampling term from py4dgeo; when reg is empirical it "
                             "already contains some roughness, so the LoD is conservative",
                     "lod_median_m": float(np.nanmedian(lod)),
                     "all_checkpoints": after_check}
    if lod is None:
        uinfo = {**uinfo, "significance": "withheld",
                 "reason": uinfo.get("reason") or "no independent stable checkpoints and no "
                 "provider-stated uncertainty; a difference is reported but not called significant"}
    else:
        uinfo["significance"] = "reported"
        cls = uinfo.get("by_slope_class") or []
        real = [c for c in cls if c.get("basis") == "class checkpoints"]
        if len(real) >= 2 and real[-1]["nmad_m"] >= 2 * real[0]["nmad_m"]:
            warnings.append(
                f"slope-dependent error: robust spread on steep stable ground ({real[-1]['nmad_m']:.2f} m) is "
                f"at least twice that on gentle ground ({real[0]['nmad_m']:.2f} m). This is typical of "
                "horizontal misregistration or slope-dependent sensor error; steep-slope candidates "
                "deserve extra scrutiny")

    state = M.classify(d, lod)
    # Held-out evaluation: computed last, from cells no decision above has seen.
    heldout_eval = None
    if heldout is not None:
        hs = M.stats(d, heldout)
        heldout_eval = {"residual": hs, "cells": 0 if hs is None else hs["n"]}
        if hs is not None and lod is not None:
            m = heldout & np.isfinite(d) & np.isfinite(lod)
            exc = np.abs(d[m]) > lod[m]
            heldout_eval["exceedance_rate"] = float(exc.mean()) if m.any() else None
            heldout_eval["nominal_rate"] = 0.05
            if slope is not None:
                heldout_eval["by_slope_class"] = [
                    {"slope_deg": [lo, min(hi, 90.0)], "cells": int((m & (slope >= lo) & (slope < hi)).sum()),
                     "exceedance_rate": (float((np.abs(d) > lod)[m & (slope >= lo) & (slope < hi)].mean())
                                         if (m & (slope >= lo) & (slope < hi)).any() else None)}
                    for lo, hi in M.SLOPE_CLASSES]
            heldout_eval["note"] = ("share of held-out stable cells that exceed the detection limit set "
                                    "elsewhere; about 5% is expected if the limit transfers to ground it "
                                    "was not derived from")
    cands, labels = M.find_candidates(d, lod, state, grid, min_cells, backend)
    iid = f"I{idx}"
    lim_common = [
        ("Elevation-grid differencing: vertical differences on a "
         f"{grid.cell:g} m grid. Not a 3D surface comparison." if backend == "dod" else
         f"M3C2 distance along the local surface normal, cylinder radius {params['cyl_radius_m']:g} m."),
        f"Detection limit basis: {uinfo['source']}.",
        ("No alignment applied; surveys compared as delivered." if not applied else
         f"Alignment applied: vertical offset of {offset:+.3f} m estimated on declared control areas only."
         if coreg is None else
         f"Alignment applied: {coreg['implementation']} shift of east {coreg['shift_east_m']:+.2f} m, "
         f"north {coreg['shift_north_m']:+.2f} m, up {coreg['shift_up_m']:+.2f} m, fitted on control areas only; "
         "the earlier survey was resampled to apply it."),
    ]
    if p.data_status == "synthetic":
        lim_common.append("SYNTHETIC data: not a real survey result.")
    for n, c in enumerate(cands, start=1):
        c["id"] = f"{iid}-C{n:03d}"
        c["interval"] = iid
        c["limitations"] = list(lim_common)
    if dist_grids is not None:
        M.associate_assets(cands, labels, dist_grids, (p.assets or {}).get("buffer_m"),
                           p.assets["status"], Path(p.assets["path"]).name)
        for c in cands:
            if c.get("asset"):
                c["asset"]["distance_resolution_m"] = grid.cell
    else:
        for c in cands:
            c["asset"] = None

    overlap = A["covered"] & B["covered"]
    counts = {name: int((state == code).sum()) for code, name in M.STATE_NAMES.items()}
    result = {
        "interval_id": iid, "from_survey": a.id, "to_survey": b.id,
        "from_date": a.acquisition_date, "to_date": b.acquisition_date,
        "backend": backend, "method": method, "parameters": params,
        "coverage": {
            "grid_cells": int(state.size), "cell_area_m2": grid.cell_area,
            "covered_from": int(A["covered"].sum()), "covered_to": int(B["covered"].sum()),
            "overlap_cells": int(overlap.sum()),
            "overlap_fraction_of_union": float(overlap.sum() / max(1, (A["covered"] | B["covered"]).sum())),
            "only_in_from": int((A["covered"] & ~B["covered"]).sum()),
            "only_in_to": int((~A["covered"] & B["covered"]).sum()),
            "compared_cells": int(np.isfinite(d).sum()),
            "note": "cells outside the overlap are no_data; they are not assessed"},
        "alignment": {
            "method": align_method, "applied": applied,
            "applied_vertical_offset_m": offset if (applied and coreg is None) else None,
            "coregistration": coreg, "coregistration_rejected": coreg_rejected,
            "estimated_from": "declared alignment-control cells only" if applied else None,
            "residual_before_control": before_control, "residual_before_checkpoints": before_check,
            "residual_after_control": after_control, "residual_after_checkpoints": after_check,
            "horizontal_shift_diagnostic": hshift,
            "horizontal_shift_diagnostic_after": hshift_after,
            "horizontal_alignment": ("applied by co-registration (see coregistration)" if coreg else
                                     "not applied; horizontal misregistration is diagnosed, not corrected")},
        "uncertainty": uinfo, "held_out_evaluation": heldout_eval, "warnings": warnings, "cells": counts,
        "candidates": cands,
        "sensitivity": M.sensitivity(d, lod, grid, min_cells, backend),
        "timing": {"compute_seconds": round(time.perf_counter() - t0, 3)},
    }
    arrays = {"d": d.astype("float32"), "state": state, "labels": labels,
              "lod": (lod if lod is not None else np.full(d.shape, np.nan)).astype("float32"),
              "z_from": z_from.astype("float32"),
              "z_to": (B["z"] - (offset if (applied and coreg is None) else 0.0)).astype("float32")}
    return result, arrays


def _priority(c: dict, rules: dict | None) -> dict:
    if not rules or not rules.get("rules"):
        return {"label": "not_set", "source": "no customer rules supplied"}
    for i, r in enumerate(rules["rules"]):
        if r.get("direction") and r["direction"] != c["direction"]:
            continue
        if r.get("min_abs_change_m") is not None and abs(c["mean_change_m"]) < r["min_abs_change_m"]:
            continue
        if r.get("max_distance_to_asset_m") is not None:
            if not c.get("asset") or c["asset"]["distance_m"] > r["max_distance_to_asset_m"]:
                continue
        return {"label": r["label"], "source": rules.get("source", "customer rules"), "rule_index": i}
    return {"label": rules.get("default", "not_set"), "source": rules.get("source", "customer rules"),
            "rule_index": None}


def run_project(p: Project, out_dir: str | Path | None = None) -> tuple[dict, dict]:
    """Run every interval of a project. Returns (findings, arrays-by-interval)."""
    t_all = time.perf_counter()
    grid, data = _load_surveys(p)
    control, check, heldout, stable_info = _stable_masks(p, grid)

    dist_grids, asset_info, asset_geoms = None, None, []
    if p.assets:
        feats, ainfo = read_geometries(p.root / p.assets["path"], p.crs, bounds=None)
        asset_geoms = [f["geometry"] for f in feats]
        dist_grids = M.asset_distance_grids(feats, grid)
        asset_info = {**ainfo, "status": p.assets["status"], "buffer_m": p.assets.get("buffer_m"),
                      "assets": len(feats),
                      "note": ("SYNTHETIC asset geometry: illustrative only, not real infrastructure"
                               if p.assets["status"] == "synthetic" else "customer-supplied asset geometry")}

    intervals, arrays = [], {}
    for k, (a, b) in enumerate(p.intervals(), start=1):
        res, arr = _run_interval(p, k, a, b, grid, data, control, check, dist_grids, heldout)
        for c in res["candidates"]:
            c["customer_priority"] = _priority(c, p.priority_rules)
            c["review_state"] = "unreviewed"
        intervals.append(res)
        arrays[res["interval_id"]] = arr

    hist = None
    if len(intervals) >= 2:
        cls = H.classify_history([arrays[i["interval_id"]]["state"] for i in intervals],
                                 [arrays[i["interval_id"]]["d"] for i in intervals],
                                 [arrays[i["interval_id"]]["labels"] for i in intervals])
        links = []
        for x, y in zip(intervals, intervals[1:]):
            links += H.link_candidates(arrays[x["interval_id"]]["labels"], x["candidates"],
                                       arrays[y["interval_id"]]["labels"], y["candidates"])
        for i in intervals:
            for c, h in zip(i["candidates"], H.candidate_history(
                    cls, arrays[i["interval_id"]]["labels"], len(i["candidates"]))):
                c["history"] = h
        hist = {"classes": H.summarize_history(cls, grid.cell_area), "candidate_links": links,
                "note": "pairwise results linked across dates; no smoothing, interpolation, rates or forecasts"}
        arrays["history"] = {"class": cls}

    findings = {
        "schema": FINDINGS_SCHEMA,
        "generated_at": _dt.datetime.now(_dt.timezone.utc).isoformat(timespec="seconds"),
        "tool": f"terrainwatch {__version__}", "processing_version": PROCESSING_VERSION,
        "project": {"project_id": p.project_id, "title": p.title, "data_status": p.data_status,
                    "crs": p.crs, "vertical_reference": p.vertical_reference, "units": p.units},
        "data_status": p.data_status,
        "grid": grid.to_dict(),
        "surveys": [_survey_record(s) for s in sorted(p.surveys, key=lambda s: s.sort_key)],
        "stable_areas": stable_info, "assets": asset_info, "assets_geometry": asset_geoms,
        "priority_rules": ({"source": p.priority_rules.get("source")} if p.priority_rules else None),
        "intervals": intervals, "history": hist,
        "disclaimers": DISCLAIMERS,
        "timing": {"total_seconds": round(time.perf_counter() - t_all, 3)},
    }
    if p.surveys[0].kind == "pointcloud":
        findings["point_counts"] = {sid: d["n_points"] for sid, d in data.items()}
    if out_dir is not None:
        write_outputs(findings, arrays, Path(out_dir))
    return findings, arrays


# ---- outputs, review, export -------------------------------------------------

def all_candidates(findings: dict) -> list[dict]:
    return [c for i in findings["intervals"] for c in i["candidates"]]


def new_review(findings: dict) -> dict:
    return {"schema": REVIEW_SCHEMA, "project_id": findings["project"]["project_id"],
            "candidates": {c["id"]: {"review_state": "unreviewed", "note": "", "reviewer": None,
                                     "reviewed_at": None} for c in all_candidates(findings)}}


def apply_review(findings: dict, review: dict) -> dict:
    """Copy review states into the findings. Unknown ids and states are refused."""
    ids = {c["id"]: c for c in all_candidates(findings)}
    problems = []
    for cid, r in (review.get("candidates") or {}).items():
        if cid not in ids:
            problems.append(f"review names unknown candidate {cid}")
        elif r.get("review_state") not in REVIEW_STATES:
            problems.append(f"{cid}: review_state must be one of {REVIEW_STATES}")
    if problems:
        raise ProjectError(problems)
    for cid, r in (review.get("candidates") or {}).items():
        ids[cid]["review_state"] = r["review_state"]
        ids[cid]["review"] = {k: r.get(k) for k in ("note", "reviewer", "reviewed_at")}
    return findings


def write_outputs(findings: dict, arrays: dict, out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    (out / "findings.json").write_text(json.dumps(findings, indent=2) + "\n", encoding="utf-8")
    for iid, arr in arrays.items():
        np.savez_compressed(out / f"arrays_{iid}.npz", **arr)
    rv = out / "review.json"
    if not rv.exists():
        rv.write_text(json.dumps(new_review(findings), indent=2) + "\n", encoding="utf-8")


CSV_FIELDS = ["id", "interval", "from_date", "to_date", "direction", "measurement_state", "review_state",
              "customer_priority", "area_m2", "mean_change_m", "max_abs_change_m", "mean_lod_m",
              "centroid_x", "centroid_y", "asset_id", "asset_distance_m", "asset_status", "history"]


def export_csv(findings: dict, path: Path) -> None:
    import csv
    dates = {i["interval_id"]: (i["from_date"], i["to_date"]) for i in findings["intervals"]}
    with Path(path).open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=CSV_FIELDS)
        w.writeheader()
        for c in all_candidates(findings):
            a = c.get("asset") or {}
            w.writerow({
                "id": c["id"], "interval": c["interval"], "from_date": dates[c["interval"]][0],
                "to_date": dates[c["interval"]][1], "direction": c["direction"],
                "measurement_state": c["measurement_state"], "review_state": c["review_state"],
                "customer_priority": c["customer_priority"]["label"], "area_m2": round(c["area_m2"], 2),
                "mean_change_m": round(c["mean_change_m"], 3),
                "max_abs_change_m": round(c["max_abs_change_m"], 3),
                "mean_lod_m": None if c["mean_lod_m"] is None else round(c["mean_lod_m"], 3),
                "centroid_x": round(c["centroid"]["x"], 2), "centroid_y": round(c["centroid"]["y"], 2),
                "asset_id": a.get("asset_id"), "asset_distance_m": a.get("distance_m"),
                "asset_status": a.get("asset_status"),
                "history": (c.get("history") or {}).get("dominant")})


def export_geojson(findings: dict, path: Path) -> None:
    feats = []
    for c in all_candidates(findings):
        b = c["bbox"]
        ring = [[b["xmin"], b["ymin"]], [b["xmax"], b["ymin"]], [b["xmax"], b["ymax"]],
                [b["xmin"], b["ymax"]], [b["xmin"], b["ymin"]]]
        feats.append({"type": "Feature", "geometry": {"type": "Polygon", "coordinates": [ring]},
                      "properties": {"id": c["id"], "direction": c["direction"],
                                     "measurement_state": c["measurement_state"],
                                     "review_state": c["review_state"],
                                     "customer_priority": c["customer_priority"]["label"],
                                     "mean_change_m": c["mean_change_m"], "area_m2": c["area_m2"],
                                     "geometry_note": "bounding box of the candidate's cells"}})
    doc = {"type": "FeatureCollection", "swort_crs": findings["project"]["crs"],
           "data_status": findings["data_status"], "features": feats}
    Path(path).write_text(json.dumps(doc) + "\n", encoding="utf-8")
