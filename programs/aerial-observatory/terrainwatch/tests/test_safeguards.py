# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 SWORT LLC
"""Unit tests for the required safeguards: provenance, originals, uncertainty, review."""

from __future__ import annotations

import csv
import json
from pathlib import Path

import numpy as np
import pytest

from terrainwatch import measure as M
from terrainwatch import synth
from terrainwatch.cli import main as cli
from terrainwatch.demo import build_three_date_project
from terrainwatch.io import Grid, bin_points, grid_for_points, read_geometries
from terrainwatch.pipeline import apply_review, export_csv, new_review, run_project
from terrainwatch.project import ProjectError, file_sha256, load_project
from terrainwatch.report import build_report

CRS = synth.SYNTH_CRS
REAL_PROJECT = Path(__file__).resolve().parents[2] / "examples" / "longyearbyen" / "project.json"
REAL_DATA = Path(__file__).resolve().parents[2] / "data" / "longyearbyen" / "DEM_1990.tif"


def _two_dems(tmp: Path, *, stable=True, alignment="none", sigma=None, bias=0.0):
    g = Grid(100000.0, 5000000.0, 1.0, 120, 150, CRS)
    z = synth.make_terrain(g.nrows, g.ncols, 1.0, seed=5)
    rng = np.random.default_rng(6)
    synth.write_dem(tmp / "a.tif", z + rng.normal(0, 0.1, z.shape), g)
    synth.write_dem(tmp / "b.tif", z + rng.normal(0, 0.1, z.shape) + bias, g)
    x0, y0, x1, y1 = g.bounds()
    (tmp / "stable.geojson").write_text(json.dumps({"type": "FeatureCollection", "swort_crs": CRS, "features": [
        {"type": "Feature", "properties": {}, "geometry": {"type": "Polygon", "coordinates": [
            [[x0, y0], [x1, y0], [x1, y1], [x0, y1], [x0, y0]]]}}]}))

    def sv(i, d):
        s = {"id": i, "kind": "dem", "path": f"{i}.tif", "acquisition_date": d, "source": synth.SYNTH_SOURCE,
             "crs": CRS, "vertical_reference": "synthetic datum", "units": "m"}
        if sigma is not None:
            s["vertical_uncertainty_m"] = sigma
        return s
    doc = {"schema": "swort.terrain_project/1", "project_id": "T", "data_status": "synthetic", "crs": CRS,
           "vertical_reference": "synthetic datum", "units": "m",
           "surveys": [sv("a", "2025-01-01"), sv("b", "2025-06-01")],
           "stable_areas": ({"mode": "polygons", "paths": ["stable.geojson"], "split": {"block_m": 20}}
                            if stable else {"mode": "none"}),
           "alignment": {"method": alignment}}
    (tmp / "project.json").write_text(json.dumps(doc))
    return tmp / "project.json", doc


# ---- uncertainty is evidence-based or withheld ------------------------------

def test_significance_is_withheld_without_stable_areas_or_stated_uncertainty(tmp_path):
    path, _ = _two_dems(tmp_path, stable=False)
    f, arr = run_project(load_project(path))
    iv = f["intervals"][0]
    assert iv["uncertainty"]["significance"] == "withheld"
    assert iv["candidates"] == [] and iv["cells"]["change_detected"] == 0
    assert iv["cells"]["significance_withheld"] == iv["coverage"]["compared_cells"]
    assert np.isfinite(arr["I1"]["d"]).all()          # the difference is still reported


def test_provider_stated_uncertainty_is_propagated(tmp_path):
    path, _ = _two_dems(tmp_path, stable=False, sigma=0.3)
    f, _ = run_project(load_project(path))
    u = f["intervals"][0]["uncertainty"]
    assert u["significance"] == "reported" and "provider-stated" in u["source"]
    assert u["lod_all_m"] == pytest.approx(1.96 * np.hypot(0.3, 0.3), rel=1e-6)


def test_empirical_limit_takes_the_more_conservative_estimate():
    rng = np.random.default_rng(0)
    heavy = rng.standard_t(2.5, size=(200, 200))            # heavy-tailed: percentile wins
    lod, info = M.empirical_lod(heavy, np.ones_like(heavy, dtype=bool), None)
    assert info["lod_all_m"] == pytest.approx(max(info["percentile_95_all_m"], info["gaussian_equivalent_all_m"]))
    assert info["percentile_95_all_m"] > info["gaussian_equivalent_all_m"]
    assert (lod == info["lod_all_m"]).all()


def test_m3c2_limit_matches_py4dgeo_own_registration_error_term():
    """Adding 1.96 * reg to py4dgeo's zero-registration LoD equals running it with reg."""
    g = Grid(0.0, 60.0, 1.0, 60, 80, CRS)
    z = synth.make_terrain(60, 80, 1.0, seed=2, p90_slope_deg=18)
    p1, p2 = synth.sample_cloud(z, g, 8.0, 0.03, 1), synth.sample_cloud(z, g, 8.0, 0.03, 2)
    _, zmed = bin_points(p1, g)
    kw = dict(cyl_radius=1.0, normal_radii=[2.0, 4.0], max_distance=5.0)
    a = M.compare_m3c2(p1, p2, g, zmed, registration_error=0.0, **kw)
    b = M.compare_m3c2(p1, p2, g, zmed, registration_error=0.05, **kw)
    ok = np.isfinite(a["lod"]) & np.isfinite(b["lod"])
    assert ok.sum() > 1000
    assert np.allclose(a["lod"][ok] + 1.96 * 0.05, b["lod"][ok], atol=1e-6)
    assert np.allclose(a["d"][ok], b["d"][ok])


# ---- originals are preserved; alignment needs controls -----------------------

def test_inputs_are_not_modified_and_are_hashed(tmp_path):
    path, _ = _two_dems(tmp_path, alignment="vertical_offset", bias=0.4)
    before = {n: file_sha256(tmp_path / n) for n in ("a.tif", "b.tif")}
    f, _ = run_project(load_project(path), tmp_path / "out")
    assert {n: file_sha256(tmp_path / n) for n in before} == before
    assert [s["sha256"] for s in f["surveys"]] == [before["a.tif"], before["b.tif"]]
    al = f["intervals"][0]["alignment"]
    assert al["applied"] and al["applied_vertical_offset_m"] == pytest.approx(0.4, abs=0.03)
    assert abs(al["residual_after_checkpoints"]["median_m"]) < 0.03


def test_alignment_is_refused_without_declared_stable_areas(tmp_path):
    path, doc = _two_dems(tmp_path, stable=False)
    doc["alignment"] = {"method": "vertical_offset"}
    path.write_text(json.dumps(doc))
    with pytest.raises(ProjectError) as e:
        load_project(path)
    assert "stable areas" in str(e.value)


def test_control_and_checkpoint_cells_are_disjoint():
    g = Grid(0.0, 100.0, 1.0, 100, 100, CRS)
    cb = M.checkerboard(g, 20.0)
    assert cb.any() and (~cb).any() and not (cb & ~cb).any()
    assert abs(cb.mean() - 0.5) < 0.05


def _shifted_pair(tmp: Path, noise: float):
    g = Grid(0.0, 160.0, 1.0, 160, 200, CRS)
    z = synth.make_terrain(160, 200, 1.0, seed=9)
    rng = np.random.default_rng(9)
    synth.write_dem(tmp / "a.tif", z + rng.normal(0, noise, z.shape), g)
    synth.write_dem(tmp / "b.tif", synth.shift_horizontal(z, 1.5, 0.0) + rng.normal(0, noise, z.shape), g)
    x0, y0, x1, y1 = g.bounds()
    (tmp / "stable.geojson").write_text(json.dumps({"type": "FeatureCollection", "swort_crs": CRS, "features": [
        {"type": "Feature", "properties": {}, "geometry": {"type": "Polygon", "coordinates": [
            [[x0, y0], [x1, y0], [x1, y1], [x0, y1], [x0, y0]]]}}]}))
    sv = lambda i, d: {"id": i, "kind": "dem", "path": f"{i}.tif", "acquisition_date": d,
                       "source": synth.SYNTH_SOURCE, "crs": CRS, "vertical_reference": "synthetic datum", "units": "m"}
    (tmp / "project.json").write_text(json.dumps({
        "schema": "swort.terrain_project/1", "project_id": "T", "data_status": "synthetic", "crs": CRS,
        "vertical_reference": "synthetic datum", "units": "m",
        "surveys": [sv("a", "2025-01-01"), sv("b", "2025-06-01")],
        "stable_areas": {"mode": "polygons", "paths": ["stable.geojson"], "split": {"block_m": 20}},
        "alignment": {"method": "nuth_kaab"}}))
    return tmp / "project.json"


def test_coregistration_is_applied_when_it_helps_independent_checkpoints(tmp_path):
    pytest.importorskip("xdem")
    f, _ = run_project(load_project(_shifted_pair(tmp_path, noise=0.1)))
    al = f["intervals"][0]["alignment"]
    assert al["applied"] and al["coregistration_rejected"] is None
    assert al["coregistration"]["shift_east_m"] == pytest.approx(1.5, abs=0.3)
    assert al["residual_after_checkpoints"]["nmad_m"] < al["residual_before_checkpoints"]["nmad_m"]
    assert al["horizontal_shift_diagnostic_after"]["magnitude_m"] < al["horizontal_shift_diagnostic"]["magnitude_m"]


def test_a_co_registration_that_does_not_help_is_rejected(tmp_path, monkeypatch):
    """The external solution is not trusted: a bad one is discarded, loudly."""
    def bad(z_moving, z_ref, grid, control):
        worse = synth.shift_horizontal(z_moving, -6.0, 4.0)      # moves the wrong way
        return worse, {"shift_east_m": -6.0, "shift_north_m": 4.0, "shift_up_m": 0.0,
                       "implementation": "deliberately wrong test double", "applied_to": "", "fitted_on": ""}
    monkeypatch.setattr(M, "coregister_nuth_kaab", bad)
    f, arr = run_project(load_project(_shifted_pair(tmp_path, noise=0.1)))
    al = f["intervals"][0]["alignment"]
    assert not al["applied"] and al["coregistration"] is None
    assert "did not reduce" in al["coregistration_rejected"]["reason"]
    assert any("REJECTED" in w for w in f["intervals"][0]["warnings"])


def test_a_diverging_co_registration_is_rejected(tmp_path, monkeypatch):
    def boom(*a, **k):
        raise M.CoregistrationFailed("ValueError: diverged")
    monkeypatch.setattr(M, "coregister_nuth_kaab", boom)
    f, _ = run_project(load_project(_shifted_pair(tmp_path, noise=0.1)))
    al = f["intervals"][0]["alignment"]
    assert not al["applied"] and "failed" in al["coregistration_rejected"]["reason"]


# ---- import validation -------------------------------------------------------

def test_project_validation_lists_every_problem(tmp_path):
    path, doc = _two_dems(tmp_path)
    doc["surveys"][1]["acquisition_date"] = doc["surveys"][0]["acquisition_date"]
    del doc["surveys"][0]["source"]
    doc["units"] = "ft"
    path.write_text(json.dumps(doc))
    with pytest.raises(ProjectError) as e:
        load_project(path)
    msg = "\n".join(e.value.problems)
    assert "'source' is required" in msg and "duplicates another survey" in msg and "not supported" in msg


def test_one_survey_is_not_a_comparison(tmp_path):
    path, doc = _two_dems(tmp_path)
    doc["surveys"] = doc["surveys"][:1]
    path.write_text(json.dumps(doc))
    with pytest.raises(ProjectError) as e:
        load_project(path)
    assert "at least two surveys" in str(e.value)


def test_asset_geojson_must_declare_its_crs(tmp_path):
    p = tmp_path / "a.geojson"
    p.write_text(json.dumps({"type": "FeatureCollection", "features": []}))
    with pytest.raises(ProjectError) as e:
        read_geometries(p, CRS)
    assert "swort_crs" in str(e.value)


def test_gridding_keeps_medians_and_tolerates_edge_quantisation():
    pts = np.array([[0.2, 0.8, 1.0], [0.4, 0.6, 3.0], [0.6, 0.4, 100.0], [1.5, 0.5, 7.0], [2.0004, 0.5, 9.0]])
    g = grid_for_points([pts], 1.0, CRS)
    assert (g.nrows, g.ncols) == (1, 2)                    # the 0.4 mm overshoot adds no column
    count, zmed = bin_points(pts, g)
    assert count.tolist() == [[3, 2]]
    assert zmed[0, 0] == 3.0 and zmed[0, 1] == 8.0         # medians, not means


# ---- review, the three separate fields, export, report ------------------------

@pytest.fixture(scope="module")
def demo_run(tmp_path_factory):
    root = tmp_path_factory.mktemp("demo")
    manifest, truth = build_three_date_project(root / "project", backend="dod", nrows=160, ncols=200)
    findings, arrays = run_project(load_project(manifest), root / "run")
    return root, findings, arrays


def test_three_fields_are_separate_and_default_honestly(demo_run):
    _, f, _ = demo_run
    for iv in f["intervals"]:
        for c in iv["candidates"]:
            assert c["measurement_state"] == "change_detected"
            assert c["review_state"] == "unreviewed"
            assert c["customer_priority"]["source"].startswith("EXAMPLE rule set")
            assert c["asset"]["asset_status"] == "synthetic"
            assert "not an assessment of engineering risk" in c["asset"]["meaning"]
            assert any("SYNTHETIC" in line for line in c["limitations"])


def test_review_changes_only_the_review_field(demo_run):
    _, f, _ = demo_run
    f2 = json.loads(json.dumps(f))
    cid = f2["intervals"][0]["candidates"][0]["id"]
    rv = new_review(f2)
    rv["candidates"][cid] = {"review_state": "rejected", "note": "noise", "reviewer": "r", "reviewed_at": "t"}
    apply_review(f2, rv)
    c = f2["intervals"][0]["candidates"][0]
    assert c["review_state"] == "rejected" and c["measurement_state"] == "change_detected"
    assert c["customer_priority"] == f["intervals"][0]["candidates"][0]["customer_priority"]
    with pytest.raises(ProjectError):
        apply_review(f2, {"candidates": {"NOPE": {"review_state": "confirmed"}}})
    with pytest.raises(ProjectError):
        apply_review(f2, {"candidates": {cid: {"review_state": "probably fine"}}})


def test_csv_export_carries_all_three_fields(demo_run, tmp_path):
    _, f, _ = demo_run
    export_csv(f, tmp_path / "f.csv")
    rows = list(csv.DictReader((tmp_path / "f.csv").open()))
    assert len(rows) == sum(len(i["candidates"]) for i in f["intervals"])
    assert {"measurement_state", "review_state", "customer_priority", "asset_status", "history"} <= set(rows[0])


def test_report_states_what_it_is_and_never_calls_ground_safe(demo_run, tmp_path):
    _, f, arrays = demo_run
    html = build_report(f, arrays, tmp_path / "r.html").read_text()
    assert "SYNTHETIC DATA" in html and "SYNTHETIC ASSET GEOMETRY" in html
    assert "not observed" in html and "below detection limit" in html
    labels = html.lower()
    for bad in ("trust score", "confidence:", "% confidence", "nasa approved", "certified safe"):
        assert bad not in labels


def test_cli_demo_and_review_round_trip(tmp_path, capsys):
    assert cli(["demo-synthetic", "--out", str(tmp_path)]) == 0
    run = tmp_path / "run"
    for name in ("findings.json", "findings.csv", "candidates.geojson", "review.json", "report.html"):
        assert (run / name).is_file()
    f = json.loads((run / "findings.json").read_text())
    cid = f["intervals"][0]["candidates"][0]["id"]
    assert cli(["review", str(run), "--set", f"{cid}=confirmed", "--note", "checked", "--reviewer", "t"]) == 0
    f2 = json.loads((run / "findings.json").read_text())
    assert f2["intervals"][0]["candidates"][0]["review_state"] == "confirmed"
    assert cli(["review", str(run), "--set", f"{cid}=maybe"]) == 1
    assert cli(["validate", str(tmp_path / "project" / "project.json")]) == 0
    capsys.readouterr()


# ---- the real example (skipped when the data has not been fetched) -------------

@pytest.mark.skipif(not REAL_DATA.is_file(), reason="real data not fetched: run tools/fetch_longyearbyen.py")
def test_real_example_runs_with_provenance_and_plausible_evidence():
    f, arrays = run_project(load_project(REAL_PROJECT))
    assert f["data_status"] == "real" and f["assets"]["status"] == "synthetic"
    assert all(len(s["sha256"]) == 64 and "CC BY 4.0" in s["license"] for s in f["surveys"])
    iv = f["intervals"][0]
    assert iv["coverage"]["overlap_fraction_of_union"] == 1.0
    assert abs(iv["alignment"]["residual_after_checkpoints"]["median_m"]) < 0.2
    assert iv["alignment"]["horizontal_shift_diagnostic"]["magnitude_m"] > 5.0     # diagnosed, not corrected
    assert any("horizontal shift" in w for w in iv["warnings"])
    assert iv["uncertainty"]["significance"] == "reported"
    top = iv["candidates"][0]
    assert top["direction"] == "surface_lowering" and top["mean_change_m"] < -5.0   # glacier thinning


# ---- evidence roles: calibration, validation, held-out ------------------------

def test_a_declared_holdout_region_is_used_for_no_decision_and_is_reported(tmp_path):
    pj = build_three_date_project(tmp_path, backend="dod")[0]
    raw = json.loads(Path(pj).read_text())
    raw["stable_areas"]["split"]["holdout"] = {"side": "east", "fraction": 0.25}
    Path(pj).write_text(json.dumps(raw))
    with_hold, _ = run_project(load_project(pj))
    raw["stable_areas"]["split"].pop("holdout")
    Path(pj).write_text(json.dumps(raw))
    without, _ = run_project(load_project(pj))

    sp, sp0 = with_hold["stable_areas"]["split"], without["stable_areas"]["split"]
    ho = sp["holdout"]
    assert ho["held_out_cells"] > 0 and sp0["holdout"] is None
    # held-out and guard-band cells were removed from both decision roles
    used = sp["alignment_control_cells"] + sp["independent_checkpoint_cells"]
    assert used + ho["held_out_cells"] + ho["guard_band_stable_cells"] == with_hold["stable_areas"]["stable_cells"]
    assert used < sp0["alignment_control_cells"] + sp0["independent_checkpoint_cells"]
    ev = with_hold["intervals"][0]["held_out_evaluation"]
    assert ev["cells"] > 0 and 0.0 <= ev["exceedance_rate"] <= 0.15     # stationary synthetic noise
    assert without["intervals"][0]["held_out_evaluation"] is None
    roles = with_hold["stable_areas"]["evidence_roles"]
    assert "ACCEPT OR REJECT" in roles["validation"] and "no held-out" in without["stable_areas"]["evidence_roles"]["held_out"]
