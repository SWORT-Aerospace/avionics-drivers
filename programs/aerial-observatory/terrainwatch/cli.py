# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 SWORT LLC
"""``terrain`` -- the SWORT Terrain Watch command line (provisional).

    terrain validate PROJECT.json            check the manifest and the input files
    terrain run PROJECT.json --out DIR       compare, write findings + review page
    terrain review DIR --set ID=STATE        record a reviewer decision
    terrain review DIR --apply review.json   apply decisions exported from the page
    terrain export DIR                       rewrite CSV / GeoJSON / review page
    terrain demo-synthetic --out DIR         build and run the SYNTHETIC 3-date example
    terrain bench                            measure processing time against data size
    terrain matrix                           run the SYNTHETIC acceptance matrix (docs/terrain-watch/VALIDATION.md)

A run writes: findings.json (everything, machine-readable), findings.csv,
candidates.geojson, review.json (reviewer decisions) and report.html (the
self-contained review page).
"""

from __future__ import annotations

import argparse
import datetime as _dt
import json
import sys
import time
from pathlib import Path

from . import __version__


def _load_arrays(out: Path, findings: dict) -> dict:
    import numpy as np
    arrays = {}
    for iv in findings["intervals"]:
        with np.load(out / f"arrays_{iv['interval_id']}.npz") as z:
            arrays[iv["interval_id"]] = {k: z[k] for k in z.files}
    return arrays


def _write_views(findings: dict, arrays: dict, out: Path) -> None:
    from .pipeline import export_csv, export_geojson
    from .report import build_report
    (out / "findings.json").write_text(json.dumps(findings, indent=2) + "\n", encoding="utf-8")
    export_csv(findings, out / "findings.csv")
    export_geojson(findings, out / "candidates.geojson")
    build_report(findings, arrays, out / "report.html")


def _summary(f: dict) -> None:
    tag = "REAL survey data" if f["data_status"] == "real" else "SYNTHETIC data (not a survey result)"
    print(f"\n  {f['project']['title']}\n  {tag}; backend {f['intervals'][0]['backend']}; "
          f"{len(f['surveys'])} survey(s), {len(f['intervals'])} interval(s)")
    if f.get("assets") and f["assets"]["status"] == "synthetic":
        print("  asset geometry: SYNTHETIC (illustrative, not real infrastructure)")
    for iv in f["intervals"]:
        c, u, a = iv["coverage"], iv["uncertainty"], iv["alignment"]
        print(f"\n  interval {iv['from_date']} -> {iv['to_date']}  ({iv['timing']['compute_seconds']} s)")
        print(f"    coverage: compared {c['compared_cells']}/{c['grid_cells']} cells; "
              f"overlap {100 * c['overlap_fraction_of_union']:.1f}% of union; no data {iv['cells']['no_data']}")
        chk = a["residual_after_checkpoints"]
        cg = a.get("coregistration")
        how = "" if not a["applied"] else (
            f", offset {a['applied_vertical_offset_m']:+.3f} m" if not cg else
            f", shift east {cg['shift_east_m']:+.2f} north {cg['shift_north_m']:+.2f} up {cg['shift_up_m']:+.2f} m ({cg['implementation']})")
        print(f"    alignment: {a['method']}" + how
              + ("" if chk is None else f"; independent checkpoints: median {chk['median_m']:+.3f} m, "
                                         f"robust spread {chk['nmad_m']:.3f} m (n={chk['n']})"))
        lod = u.get("lod_all_m", u.get("lod_median_m"))
        print(f"    detection limit: {u['significance']}"
              + ("" if lod is None else f", about {lod:.3f} m") + f"; basis: {u['source']}")
        print(f"    cells: detected {iv['cells']['change_detected']}, below limit "
              f"{iv['cells']['below_detection_limit']}, withheld {iv['cells']['significance_withheld']}")
        print(f"    candidates: {len(iv['candidates'])}")
        for k in iv["candidates"][:5]:
            asset = "" if not k.get("asset") else f"; {k['asset']['distance_m']:.0f} m from {k['asset']['asset_id']}"
            print(f"      {k['id']}  {k['direction']:16} area {k['area_m2']:>10.0f} m2  "
                  f"mean {k['mean_change_m']:+.2f} m{asset}")
        for w in iv["warnings"]:
            print(f"    WARNING: {w}")
    if f.get("history"):
        print("\n  history across dates (cells): " + ", ".join(
            f"{k}={v['cells']}" for k, v in f["history"]["classes"].items()))


def cmd_validate(a) -> int:
    from .pipeline import _load_surveys
    from .project import ProjectError, load_project
    try:
        p = load_project(a.project)
        grid, data = _load_surveys(p)
    except ProjectError as e:
        print(f"REJECTED: {a.project}\n{e}", file=sys.stderr)
        return 1
    print(f"OK: {p.project_id} ({p.data_status}); {len(p.surveys)} {p.surveys[0].kind} survey(s); "
          f"backend {p.backend}; grid {grid.nrows} x {grid.ncols} at {grid.cell:g} m; CRS {p.crs}")
    return 0


def cmd_run(a) -> int:
    from .pipeline import run_project
    from .project import ProjectError, load_project
    out = Path(a.out)
    try:
        p = load_project(a.project)
        findings, arrays = run_project(p, out)
    except ProjectError as e:
        print(f"REJECTED: {a.project}\n{e}", file=sys.stderr)
        return 1
    _write_views(findings, arrays, out)
    _summary(findings)
    print(f"\n  wrote {out}/findings.json, findings.csv, candidates.geojson, review.json, report.html")
    return 0


def cmd_review(a) -> int:
    from .pipeline import REVIEW_STATES, apply_review, new_review
    from .project import ProjectError
    out = Path(a.dir)
    findings = json.loads((out / "findings.json").read_text())
    rv_path = out / "review.json"
    review = json.loads(rv_path.read_text()) if rv_path.exists() else new_review(findings)
    if a.apply:
        incoming = json.loads(Path(a.apply).read_text())
        review["candidates"].update(incoming.get("candidates") or {})
    now = _dt.datetime.now(_dt.timezone.utc).isoformat(timespec="seconds")
    for item in a.set or []:
        cid, _, state = item.partition("=")
        if state not in REVIEW_STATES:
            print(f"review state must be one of {REVIEW_STATES}", file=sys.stderr)
            return 1
        review["candidates"][cid] = {"review_state": state, "note": a.note or "",
                                     "reviewer": a.reviewer, "reviewed_at": now}
    try:
        apply_review(findings, review)
    except ProjectError as e:
        print(str(e), file=sys.stderr)
        return 1
    rv_path.write_text(json.dumps(review, indent=2) + "\n")
    _write_views(findings, _load_arrays(out, findings), out)
    done = sum(1 for r in review["candidates"].values() if r["review_state"] != "unreviewed")
    print(f"  {done} of {len(review['candidates'])} candidate(s) reviewed; outputs rewritten in {out}")
    return 0


def cmd_export(a) -> int:
    out = Path(a.dir)
    findings = json.loads((out / "findings.json").read_text())
    _write_views(findings, _load_arrays(out, findings), out)
    print(f"  rewrote findings.csv, candidates.geojson and report.html in {out}")
    return 0


def cmd_demo(a) -> int:
    from .demo import build_three_date_project
    out = Path(a.out)
    manifest, _ = build_three_date_project(out / "project", backend=a.backend)
    print("SWORT Terrain Watch: SYNTHETIC three-date example (not a survey result)")
    a.project, a.out = str(manifest), str(out / "run")
    return cmd_run(a)


def cmd_bench(a) -> int:
    """Measure wall time and peak memory against data size, on this machine."""
    import os
    import resource
    import tempfile
    import numpy as np
    from . import measure as M
    from . import synth
    from .io import Grid, bin_points, read_pointcloud

    rows = []
    for side in a.dod_sides:
        g = Grid(0.0, float(side), 1.0, side, side, synth.SYNTH_CRS)
        z = synth.make_terrain(side, side, 1.0, seed=1)
        z2 = z + np.random.default_rng(2).normal(0, 0.1, z.shape)
        t = time.perf_counter()
        d = M.compare_dod(z, z2)
        check = ~M.checkerboard(g, 50.0)
        lod, _ = M.empirical_lod(d, check, M.slope_degrees(z2, 1.0))
        st = M.classify(d, lod)
        M.find_candidates(d, lod, st, g, 4, "dod")
        rows.append({"backend": "dod", "cells": side * side, "points_per_survey": None,
                     "compare_seconds": round(time.perf_counter() - t, 2)})
    for n_pts in a.m3c2_points:
        density = 8.0
        side = int(np.sqrt(n_pts / density))
        g = Grid(0.0, float(side), 1.0, side, side, synth.SYNTH_CRS)
        z = synth.make_terrain(side, side, 1.0, seed=1, p90_slope_deg=20)
        p1 = synth.sample_cloud(z, g, density, 0.03, 1)
        p2 = synth.sample_cloud(z, g, density, 0.03, 2)
        with tempfile.TemporaryDirectory() as td:
            f = synth.write_laz(Path(td) / "a.laz", p1)
            laz_mb = os.path.getsize(f) / 1e6
            t = time.perf_counter()
            read_pointcloud(f)
            read_s = time.perf_counter() - t
        t = time.perf_counter()
        _, zmed = bin_points(p1, g)
        M.compare_m3c2(p1, p2, g, zmed, cyl_radius=1.0, normal_radii=[2.0, 4.0], max_distance=5.0)
        rows.append({"backend": "m3c2", "cells": side * side, "points_per_survey": int(len(p1)),
                     "laz_megabytes_per_survey": round(laz_mb, 1), "read_seconds_per_survey": round(read_s, 2),
                     "compare_seconds": round(time.perf_counter() - t, 2)})
        del p1, p2
    peak_gb = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1e6
    result = {"schema": "swort.terrain_bench/1", "cpu_count": os.cpu_count(),
              "peak_memory_gb_whole_run": round(peak_gb, 2), "rows": rows,
              "note": "synthetic inputs; times are for this machine only and exclude report writing"}
    for r in rows:
        print("  " + ", ".join(f"{k}={v}" for k, v in r.items() if v is not None))
    print(f"  cpu_count={result['cpu_count']}, peak memory over the whole benchmark {result['peak_memory_gb_whole_run']} GB")
    if a.json:
        Path(a.json).write_text(json.dumps(result, indent=2) + "\n")
    return 0


def cmd_matrix(a) -> int:
    """Run the acceptance matrix on SYNTHETIC inputs and report every case, passed or missed."""
    import importlib.metadata as md
    import os
    import platform
    from .validation import format_table, run_matrix

    rows = run_matrix()
    print(format_table(rows))
    missed = [f"{r['id']} ({r['backend']})" for r in rows if not r["passed"]]
    pre = [r for r in rows if not r["id"].endswith("*")]
    print(f"\n  {sum(1 for r in pre if r['passed'])} of {len(pre)} pre-registered cases meet their criterion"
          + (f"; missed: {', '.join(missed)}" if missed else ""))
    if a.json:
        env = {"python": platform.python_version(), "cpu_count": os.cpu_count()}
        for pkg in ("py4dgeo", "numpy", "scipy", "rasterio", "laspy", "xdem"):
            try:
                env[pkg] = md.version(pkg)
            except md.PackageNotFoundError:
                env[pkg] = None
        Path(a.json).write_text(json.dumps({
            "schema": "swort.terrain_validation/1", "environment": env, "data": "SYNTHETIC",
            "note": "V3d* was added after first results and is not part of the pre-registered matrix",
            "rows": rows}, indent=2, default=str) + "\n")
    # A miss is a recorded result, not a crash: the exit status reports only that the matrix ran.
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="terrain", description=__doc__.splitlines()[0])
    p.add_argument("--version", action="version", version=f"terrainwatch {__version__}")
    sub = p.add_subparsers(dest="cmd", required=True)

    sp = sub.add_parser("validate", help="check a project manifest and its input files")
    sp.add_argument("project")
    sp.set_defaults(fn=cmd_validate)

    sp = sub.add_parser("run", help="compare the surveys and write findings and the review page")
    sp.add_argument("project")
    sp.add_argument("--out", required=True)
    sp.set_defaults(fn=cmd_run)

    sp = sub.add_parser("review", help="record reviewer decisions")
    sp.add_argument("dir")
    sp.add_argument("--set", action="append", metavar="ID=STATE")
    sp.add_argument("--note")
    sp.add_argument("--reviewer")
    sp.add_argument("--apply", metavar="review.json")
    sp.set_defaults(fn=cmd_review)

    sp = sub.add_parser("export", help="rewrite CSV, GeoJSON and the review page from findings.json")
    sp.add_argument("dir")
    sp.set_defaults(fn=cmd_export)

    sp = sub.add_parser("demo-synthetic", help="build and run the SYNTHETIC three-date example")
    sp.add_argument("--out", required=True)
    sp.add_argument("--backend", choices=("dod", "m3c2"), default="dod")
    sp.set_defaults(fn=cmd_demo)

    sp = sub.add_parser("bench", help="measure processing time against data size")
    sp.add_argument("--dod-sides", type=int, nargs="*", default=[1000, 2000, 3000])
    sp.add_argument("--m3c2-points", type=int, nargs="*", default=[250_000, 1_000_000, 4_000_000])
    sp.add_argument("--json")
    sp.set_defaults(fn=cmd_bench)

    sp = sub.add_parser("matrix", help="run the SYNTHETIC acceptance matrix and print every case")
    sp.add_argument("--json")
    sp.set_defaults(fn=cmd_matrix)

    a = p.parse_args(argv)
    try:
        return a.fn(a)
    except BrokenPipeError:
        return 0


if __name__ == "__main__":
    sys.exit(main())
