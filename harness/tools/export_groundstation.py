#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 SWORT LLC
"""Export flight records into compact data for the SWORT Ground Station.

The ground station (`groundstation/index.html`) replays a flight: the true
track, the autopilot's estimated track, telemetry and the attack timeline.
This turns `srk` JSON-Lines records into the small per-flight bundles it
reads, with positions already resolved to metres north/east of the hold
point so the viewer needs no geometry.

    python harness/tools/export_groundstation.py RECORDS_DIR --out groundstation/flights.js

Writes a `window.SWORT_FLIGHTS = [...]` script (loads under file:// where a
fetch would be blocked). Downsamples to ~5 Hz to stay small.
"""

from __future__ import annotations

import argparse
import json
import math
import statistics
from pathlib import Path

from gnss_fault_harness.geo import offset_ne_m
from gnss_fault_harness.record import iter_flights
from gnss_fault_harness.response import score_response
from gnss_fault_harness.scenarios import (FAULT_CLEARS_S, TIMING, by_key, criteria_for)
from gnss_fault_harness.scorecard import build_scorecard

STRIDE = 2  # 10 Hz -> 5 Hz


def _hold_ref(ticks, onset_s):
    w = [t for t in ticks if onset_s - 10.0 <= t.t_s < onset_s and t.truth_lat_deg is not None and t.armed]
    if len(w) < 3:
        w = [t for t in ticks if t.truth_lat_deg is not None]
    if not w:
        return None
    return (statistics.median(t.truth_lat_deg for t in w),
            statistics.median(t.truth_lon_deg for t in w))


def export_flight(fl, key: str) -> dict | None:
    ticks = [t for t in fl.ticks if t.armed]
    if not ticks:
        return None
    ref = _hold_ref(fl.ticks, TIMING.injection_s)
    if ref is None:
        return None
    sc = by_key(key)
    resp = score_response(fl, onset_s=TIMING.injection_s, fault_clears_s=FAULT_CLEARS_S,
                          end_s=TIMING.end_s, criteria=criteria_for(key))
    cols = {k: [] for k in ("t", "tn", "te", "en", "ee", "alt", "sats", "fix", "ekf", "fault", "mode")}
    t0 = ticks[0].t_s
    for i, tk in enumerate(ticks):
        if i % STRIDE and tk.t_s < TIMING.injection_s - 0.5:
            continue  # thin the quiet pre-attack part harder
        if i % STRIDE:
            continue
        tn = te = en = ee = None
        if tk.truth_lat_deg is not None:
            tn, te = offset_ne_m(ref[0], ref[1], tk.truth_lat_deg, tk.truth_lon_deg)
        if tk.est_lat_deg is not None:
            en, ee = offset_ne_m(ref[0], ref[1], tk.est_lat_deg, tk.est_lon_deg)
        cols["t"].append(round(tk.t_s - t0, 1))
        cols["tn"].append(None if tn is None else round(tn, 2))
        cols["te"].append(None if te is None else round(te, 2))
        cols["en"].append(None if en is None else round(en, 2))
        cols["ee"].append(None if ee is None else round(ee, 2))
        cols["alt"].append(None if tk.est_rel_alt_m is None else round(tk.est_rel_alt_m, 1))
        cols["sats"].append(tk.num_sv)
        cols["fix"].append(tk.fix_type)
        cols["ekf"].append(None if tk.ekf_pos_horiz_variance is None else round(tk.ekf_pos_horiz_variance, 2))
        cols["fault"].append(1 if tk.fault_active else 0)
        cols["mode"].append(tk.mode)
    f = by_key(key).fault
    camp = (fl.header.get("campaign") or {}).get("sha256") or ""
    ap = fl.header.get("autopilot") or {}
    return {
        "key": key, "name": sc.name, "threat": sc.threat,
        "verdict": resp.verdict, "evidence": resp.evidence, "excursion_m": resp.excursion_m,
        "mode_changed": resp.mode_changed, "mode_after": resp.mode_after,
        "mode_change_latency_s": resp.mode_change_latency_s,
        "entered_recovery": resp.entered_recovery,
        "onset_s": round(TIMING.injection_s - t0, 1), "clears_s": round(FAULT_CLEARS_S - t0, 1),
        "home": fl.header.get("flight", {}).get("home", ""),
        "fault_desc": "" if f is None else f.description,
        # Provenance and identity, carried from the record so the viewer states
        # it rather than inventing it.
        "run_id": camp[:12], "replicate_id": (fl.header.get("flight") or {}).get("id"),
        "evidence_source": "simulator-in-the-loop",
        "reference_source": "simulator truth",
        "autopilot_family": ap.get("family"),
        "autopilot_sha6": (ap.get("binary_sha256") or "")[:12],
        **cols,
    }


def compact_scorecard(all_flights: list, require_replicates: int | None) -> dict:
    """The authoritative grade, as a small object the viewer only displays.

    The browser never recomputes a grade. It reads this. The per-flight replay
    arrays are stripped, since the viewer already has the flight data; what is
    kept is the grade, the reasons it was withheld if it was, and the
    per-scenario verdict the Python scorer reached.
    """
    autopilot = next((fl.header.get("autopilot") or {} for fl in all_flights
                      if fl.header.get("autopilot")), {})
    card = build_scorecard(all_flights, vehicle="", autopilot=autopilot,
                           require_replicates=require_replicates)
    return {
        "grade": card.grade,
        "grading_version": card.grading_version,
        "valid": card.valid,
        "withheld_reasons": card.withheld_reasons,
        "suite": card.suite,
        "suite_sha256": card.suite_sha256,
        "score_points": card.score_points,
        "max_points": card.max_points,
        "headline_excursion_m": card.headline_excursion_m,
        "scenarios": [{"key": s.key, "name": s.name, "verdict": s.verdict,
                       "worst_excursion_m": s.worst_excursion_m,
                       "recovery_rate": s.recovery_rate, "summary": s.summary}
                      for s in card.scenarios],
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("records")
    ap.add_argument("--out", default="groundstation/flights.js")
    ap.add_argument("--only", action="append", help="scenario keys to include (default: all)")
    ap.add_argument("--one-per-scenario", action="store_true", help="first flight of each scenario only")
    ap.add_argument("--require-replicates", type=int, default=None,
                    help="withhold the grade unless every scenario has this many replicates")
    a = ap.parse_args()

    all_flights = []       # every matching flight, for the authoritative grade
    render = []            # the subset shown in the viewer
    seen = set()
    for _, fl in iter_flights(Path(a.records)):
        key = fl.header.get("arm", "?")
        if a.only and key not in a.only:
            continue
        try:
            by_key(key)
        except KeyError:
            continue
        all_flights.append(fl)
        if a.one_per_scenario and key in seen:
            continue
        ex = export_flight(fl, key)
        if ex:
            render.append(ex)
            seen.add(key)
    render.sort(key=lambda f: f["key"])
    card = compact_scorecard(all_flights, a.require_replicates)

    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    flights_payload = json.dumps(render, separators=(",", ":"))
    card_payload = json.dumps(card, separators=(",", ":"))
    # Scorecard first, flights last: the flights array stays the final
    # assignment in the file, which keeps the simple consumers unambiguous.
    out.write_text("// SPDX-License-Identifier: Apache-2.0\n"
                   "// GENERATED by harness/tools/export_groundstation.py, do not edit.\n"
                   "window.SWORT_SCORECARD = " + card_payload + ";\n"
                   "window.SWORT_FLIGHTS = " + flights_payload + ";\n", encoding="utf-8")
    kb = len(flights_payload) / 1024
    print(f"wrote {len(render)} flights to {out} ({kb:.0f} KB): {[f['key'] for f in render]}")
    print(f"authoritative grade: {card['grade']}"
          + (f" (withheld: {'; '.join(card['withheld_reasons'])})" if card["grade"] == "withheld" else ""))


if __name__ == "__main__":
    main()
