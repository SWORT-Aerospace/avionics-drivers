# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 SWORT LLC
"""Measurement core: comparison backends, alignment, level of detection, states.

Every compared cell ends in exactly one measurement state:

* ``no_data``                -- not observed in one or both surveys. Never "no change".
* ``significance_withheld``  -- a difference was computed but no defensible
  uncertainty exists, so it is not called significant or insignificant.
* ``below_detection_limit``  -- |difference| <= level of detection. Not "stable".
* ``change_detected``        -- |difference| > level of detection.

The level of detection (LoD, 95%) comes from evidence: residuals on declared
stable areas that were NOT used for alignment, or an uncertainty the data
provider stated. It is never inferred from point count alone, and when neither
source exists significance is withheld.
"""

from __future__ import annotations

import logging

import numpy as np
from scipy import ndimage

from .io import Grid

NO_DATA, WITHHELD, BELOW, DETECTED = 0, 1, 2, 3
STATE_NAMES = {NO_DATA: "no_data", WITHHELD: "significance_withheld",
               BELOW: "below_detection_limit", DETECTED: "change_detected"}
MIN_STABLE_CELLS = 30
SLOPE_CLASSES = ((0.0, 10.0), (10.0, 30.0), (30.0, 90.01))
Z95 = 1.96


# ---- statistics -------------------------------------------------------------

def nmad(x: np.ndarray) -> float:
    """Normalised median absolute deviation: a robust stand-in for sigma."""
    med = np.median(x)
    return float(1.4826 * np.median(np.abs(x - med)))


def stats(d: np.ndarray, mask: np.ndarray) -> dict | None:
    v = d[mask & np.isfinite(d)]
    if v.size == 0:
        return None
    return {"n": int(v.size), "median_m": float(np.median(v)), "mean_m": float(v.mean()),
            "std_m": float(v.std()), "nmad_m": nmad(v),
            "p95_abs_m": float(np.percentile(np.abs(v), 95))}


def checkerboard(grid: Grid, block_m: float) -> np.ndarray:
    """True on 'alignment control' blocks, False on 'independent checkpoint' blocks."""
    b = max(1, int(round(block_m / grid.cell)))
    r = (np.arange(grid.nrows) // b)[:, None]
    c = (np.arange(grid.ncols) // b)[None, :]
    return ((r + c) % 2) == 0


def slope_degrees(z: np.ndarray, cell: float) -> np.ndarray:
    gy, gx = np.gradient(z, cell)
    return np.degrees(np.arctan(np.hypot(gx, gy)))


def horizontal_shift_diagnostic(dz: np.ndarray, z_ref: np.ndarray, cell: float,
                                control: np.ndarray) -> dict | None:
    """Estimate the apparent horizontal shift between two surveys. Diagnostic only.

    If the later survey is displaced by (dx, dy), then on unchanged ground the
    elevation difference is approximately -(dx * dz/dx + dy * dz/dy). A least-
    squares fit of the stable-control differences on the terrain gradient gives
    (dx, dy) and the share of the residual variance the shift explains. Nothing
    is corrected with it: a first-order estimate on sloping stable ground is
    enough to warn a reviewer, not enough to move a survey.
    """
    g_row, g_col = np.gradient(z_ref, cell)
    g_east, g_north = g_col, -g_row
    m = control & np.isfinite(dz) & np.isfinite(g_east) & np.isfinite(g_north)
    if int(m.sum()) < 10 * MIN_STABLE_CELLS:
        return None
    y = dz[m]
    a = np.column_stack([g_east[m], g_north[m], np.ones(int(m.sum()))])
    coef, *_ = np.linalg.lstsq(a, y, rcond=None)
    var = float(np.var(y))
    r2 = 0.0 if var == 0 else float(1.0 - np.var(y - a @ coef) / var)
    dx, dy = float(-coef[0]), float(-coef[1])
    return {"dx_east_m": dx, "dy_north_m": dy, "magnitude_m": float(np.hypot(dx, dy)),
            "magnitude_cells": float(np.hypot(dx, dy) / cell), "variance_explained": r2,
            "control_cells": int(m.sum()),
            "note": "first-order estimate on stable control cells; reported, never applied"}


class CoregistrationFailed(RuntimeError):
    """The external co-registration did not produce a usable solution."""


def coregister_nuth_kaab(z_moving: np.ndarray, z_ref: np.ndarray, grid: Grid,
                         control: np.ndarray) -> tuple[np.ndarray, dict]:
    """Co-register one elevation grid to another with xdem's Nuth and Kaab (2011) method.

    This is an adapter around the open-source **xdem** package; the algorithm is
    not reimplemented here. The fit uses only the declared alignment-control
    cells, so ground that may really have moved cannot pull the solution. The
    moving grid is returned as a shifted, resampled COPY; the input array and
    the file it came from are untouched.

    The estimate is NOT trusted on its own: on small or smooth sites the
    iteration can converge poorly or diverge. The pipeline accepts the result
    only if it reduces the residual spread on the independent checkpoints.
    """
    try:
        import xdem
    except ImportError as e:                                   # pragma: no cover
        from .project import ProjectError
        raise ProjectError(["alignment 'nuth_kaab' needs the optional xdem package "
                            "(pip install 'swort-observatory[coreg]')"]) from e
    import warnings
    from rasterio.crs import CRS
    crs, tr = CRS.from_user_input(grid.crs), grid.affine()
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        ref = xdem.DEM.from_array(np.ma.masked_invalid(z_ref).astype("float32"), transform=tr, crs=crs, nodata=-9999.0)
        mov = xdem.DEM.from_array(np.ma.masked_invalid(z_moving).astype("float32"), transform=tr, crs=crs, nodata=-9999.0)
        nk = xdem.coreg.NuthKaab()
        try:
            nk.fit(ref, mov, inlier_mask=control, random_state=0)
            aligned = nk.apply(mov)
        except Exception as e:      # the iteration can diverge; the caller decides what to do
            raise CoregistrationFailed(f"{type(e).__name__}: {str(e).splitlines()[0][:160]}") from e
    aff = nk.meta["outputs"]["affine"]
    z = np.ma.filled(aligned.data.astype("float64"), np.nan)
    return z, {"shift_east_m": float(aff["shift_x"]), "shift_north_m": float(aff["shift_y"]),
               "shift_up_m": float(aff["shift_z"]),
               "implementation": f"xdem {xdem.__version__} coreg.NuthKaab",
               "applied_to": "a resampled copy of the earlier survey; the original is untouched",
               "fitted_on": "declared alignment-control cells only"}


# ---- comparison backends ----------------------------------------------------

def compare_dod(z1: np.ndarray, z2: np.ndarray) -> np.ndarray:
    """Elevation-grid differencing: later minus earlier. NaN where either is missing."""
    return z2 - z1


def compare_m3c2(p1: np.ndarray, p2: np.ndarray, grid: Grid, zmed1: np.ndarray, *,
                 cyl_radius: float, normal_radii: list[float], max_distance: float,
                 registration_error: float = 0.0) -> dict:
    """M3C2 distances at grid core points, computed by py4dgeo.

    Core points are grid-cell centres at the first survey's median elevation.
    Normals are oriented upward, so a positive distance means the later surface
    lies outward of the earlier one (surface gain) and negative means loss.
    """
    import py4dgeo
    logging.getLogger("py4dgeo").setLevel(logging.WARNING)
    rr, cc = np.nonzero(np.isfinite(zmed1))
    out = {k: np.full(grid.shape, np.nan) for k in ("d", "lod", "spread1", "spread2", "n1", "n2")}
    if rr.size == 0:
        return out
    core = np.ascontiguousarray(np.column_stack(
        [grid.x_centers()[cc], grid.y_centers()[rr], zmed1[rr, cc]]))
    alg = py4dgeo.M3C2(
        epochs=(py4dgeo.Epoch(np.ascontiguousarray(p1)), py4dgeo.Epoch(np.ascontiguousarray(p2))),
        corepoints=core, cyl_radius=float(cyl_radius), normal_radii=[float(r) for r in normal_radii],
        max_distance=float(max_distance), registration_error=float(registration_error))
    dist, unc = alg.run()
    out["d"][rr, cc] = dist
    out["lod"][rr, cc] = unc["lodetection"]
    out["spread1"][rr, cc] = unc["spread1"]
    out["spread2"][rr, cc] = unc["spread2"]
    out["n1"][rr, cc] = unc["num_samples1"]
    out["n2"][rr, cc] = unc["num_samples2"]
    # py4dgeo reports a distance of NaN where a cylinder found no points; a LoD
    # of 0 with no samples is not a measurement either.
    empty = (out["n1"] == 0) | (out["n2"] == 0)
    out["d"][empty] = np.nan
    out["lod"][~np.isfinite(out["d"])] = np.nan
    return out


# ---- level of detection -----------------------------------------------------

def _lod_from(st: dict) -> tuple[float, float, float]:
    """(LoD used, distribution-free percentile, Gaussian-equivalent) for one set of checkpoints."""
    pct = st["p95_abs_m"]
    gauss = Z95 * st["nmad_m"] + abs(st["median_m"])
    return max(pct, gauss), pct, gauss


def empirical_lod(d: np.ndarray, check: np.ndarray, slope: np.ndarray | None) -> tuple[np.ndarray | None, dict]:
    """LoD from residuals on independent stable checkpoints.

    Two estimates of the 95% limit are computed and the LARGER is used:

    * the empirical 95th percentile of |residual|, which assumes no
      distribution and is the right one when errors are heavy-tailed, as real
      elevation-model errors are;
    * 1.96 x NMAD + |median residual|, which is larger when errors are
      light-tailed but spatially structured, as with a pure horizontal shift.

    Both are reported. The limit is set per slope class where a class has
    enough checkpoints, otherwise from all checkpoints.
    """
    s_all = stats(d, check)
    if s_all is None or s_all["n"] < MIN_STABLE_CELLS:
        return None, {"source": "none", "reason": "too few independent stable checkpoints "
                      f"({0 if s_all is None else s_all['n']} < {MIN_STABLE_CELLS})"}
    base, pct_all, gauss_all = _lod_from(s_all)
    lod = np.full(d.shape, base)
    classes = []
    if slope is not None:
        for lo, hi in SLOPE_CLASSES:
            sel = (slope >= lo) & (slope < hi)
            st = stats(d, check & sel)
            if st is not None and st["n"] >= MIN_STABLE_CELLS:
                val, pct, gauss = _lod_from(st)
                lod[sel] = val
                classes.append({"slope_deg": [lo, min(hi, 90.0)], "checkpoints": st["n"],
                                "nmad_m": st["nmad_m"], "median_m": st["median_m"], "lod_m": val,
                                "percentile_95_m": pct, "gaussian_equivalent_m": gauss,
                                "basis": "class checkpoints"})
            else:
                classes.append({"slope_deg": [lo, min(hi, 90.0)],
                                "checkpoints": 0 if st is None else st["n"],
                                "lod_m": base, "basis": "all-checkpoint fallback (too few in class)"})
    return lod, {"source": "empirical: residuals on independent stable checkpoints",
                 "formula": "LoD95 = max(95th percentile of |residual|, 1.96 * NMAD + |median residual|)",
                 "all_checkpoints": s_all, "lod_all_m": base, "percentile_95_all_m": pct_all,
                 "gaussian_equivalent_all_m": gauss_all, "by_slope_class": classes}


def classify(d: np.ndarray, lod: np.ndarray | None) -> np.ndarray:
    state = np.full(d.shape, NO_DATA, dtype=np.uint8)
    valid = np.isfinite(d)
    if lod is None:
        state[valid] = WITHHELD
        return state
    has = valid & np.isfinite(lod)
    state[valid & ~has] = WITHHELD
    state[has & (np.abs(d) <= lod)] = BELOW
    state[has & (np.abs(d) > lod)] = DETECTED
    return state


# ---- candidates -------------------------------------------------------------

_EIGHT = np.ones((3, 3), dtype=bool)
DIRECTIONS = ((-1, "surface_lowering"), (1, "surface_gain"))


def find_candidates(d: np.ndarray, lod: np.ndarray | None, state: np.ndarray, grid: Grid,
                    min_cells: int, backend: str) -> tuple[list[dict], np.ndarray]:
    """Group connected detected cells of one sign into candidates.

    Returns the candidates (largest first) and an int32 label grid whose values
    index into that list (1-based; 0 = not part of a candidate).
    """
    labels = np.zeros(d.shape, dtype=np.int32)
    found: list[tuple[int, dict, tuple, np.ndarray]] = []
    xs, ys = grid.x_centers(), grid.y_centers()
    for sign, name in DIRECTIONS:
        m = (state == DETECTED) & (np.sign(np.nan_to_num(d)) == sign)
        lab, n = ndimage.label(m, structure=_EIGHT)
        for k, sl in enumerate(ndimage.find_objects(lab), start=1):
            if sl is None:
                continue
            part = lab[sl] == k
            ncell = int(part.sum())
            if ncell < min_cells:
                continue
            dd = d[sl][part]
            ll = lod[sl][part] if lod is not None else np.full(dd.shape, np.nan)
            rr, cc = np.nonzero(part)
            rr = rr + sl[0].start
            cc = cc + sl[1].start
            cand = {
                "direction": name, "n_cells": ncell, "area_m2": ncell * grid.cell_area,
                "mean_change_m": float(dd.mean()), "median_change_m": float(np.median(dd)),
                "max_abs_change_m": float(np.abs(dd).max()),
                "mean_lod_m": float(np.nanmean(ll)) if np.isfinite(ll).any() else None,
                "centroid": {"x": float(xs[cc].mean()), "y": float(ys[rr].mean())},
                "bbox": {"xmin": float(xs[cc].min() - grid.cell / 2), "xmax": float(xs[cc].max() + grid.cell / 2),
                         "ymin": float(ys[rr].min() - grid.cell / 2), "ymax": float(ys[rr].max() + grid.cell / 2)},
                "measurement_state": STATE_NAMES[DETECTED],
            }
            if backend == "dod":
                vol = float(dd.sum() * grid.cell_area)
                cand["net_volume_m3"] = vol
                cand["volume_bound_m3"] = (float(np.nanmean(ll)) * cand["area_m2"]
                                           if cand["mean_lod_m"] is not None else None)
            found.append((ncell, cand, sl, part))
    found.sort(key=lambda t: -t[0])
    out = []
    for i, (_, cand, sl, part) in enumerate(found, start=1):
        labels[sl][part] = i
        out.append(cand)
    return out, labels


def sensitivity(d: np.ndarray, lod: np.ndarray | None, grid: Grid, min_cells: int, backend: str) -> list[dict]:
    """How the candidate count moves with the two processing choices that matter most."""
    if lod is None:
        return []
    rows = []
    for k in (0.75, 1.0, 1.5):
        st = classify(d, lod * k)
        for mc in sorted({1, min_cells, 2 * min_cells}):
            cands, _ = find_candidates(d, lod * k, st, grid, mc, backend)
            rows.append({"lod_multiplier": k, "min_cells": mc, "candidates": len(cands),
                         "candidate_area_m2": float(sum(c["area_m2"] for c in cands)),
                         "detected_cells": int((st == DETECTED).sum())})
    return rows


# ---- asset proximity --------------------------------------------------------

def asset_distance_grids(assets: list[dict], grid: Grid) -> list[tuple[dict, np.ndarray]]:
    """For each asset, the horizontal distance (m) from every cell to it.

    Resolution is one cell. This is proximity, not engineering risk.
    """
    from .io import rasterize
    out = []
    for a in assets:
        m = rasterize([a], grid, all_touched=True)
        if not m.any():
            out.append((a, None))
            continue
        out.append((a, ndimage.distance_transform_edt(~m) * grid.cell))
    return out


def associate_assets(cands: list[dict], labels: np.ndarray, dist_grids: list, buffer_m: float | None,
                     asset_status: str, asset_file: str) -> None:
    for i, c in enumerate(cands, start=1):
        best = None
        cells = labels == i
        for a, dist in dist_grids:
            if dist is None:
                continue
            dmin = float(dist[cells].min())
            if best is None or dmin < best[1]:
                best = (a, dmin)
        if best is None:
            c["asset"] = None
            continue
        props = best[0].get("properties") or {}
        c["asset"] = {
            "asset_id": str(props.get("asset_id", props.get("id", "unnamed"))),
            "asset_name": props.get("name"),
            "distance_m": round(best[1], 1),
            "distance_resolution_m": None,
            "within_buffer": None if buffer_m is None else bool(best[1] <= buffer_m),
            "buffer_m": buffer_m,
            "asset_source": asset_file, "asset_status": asset_status,
            "meaning": "horizontal proximity only; not an assessment of engineering risk",
        }
