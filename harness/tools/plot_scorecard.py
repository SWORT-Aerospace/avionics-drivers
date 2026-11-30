#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 SWORT LLC
"""Draw the figures for a resilience run from its flight records.

Reproducible: point it at a records directory produced by ``srk test`` and it
regenerates every figure. Needs matplotlib (``pip install
'gnss-fault-harness[report]'``).

    python harness/tools/plot_scorecard.py RECORDS_DIR --out FIG_DIR
"""

from __future__ import annotations

import argparse
import statistics
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from gnss_fault_harness.geo import horizontal_m  # noqa: E402
from gnss_fault_harness.record import iter_flights  # noqa: E402
from gnss_fault_harness.response import _hold_ref, score_response  # noqa: E402
from gnss_fault_harness.scenarios import (FAULT_CLEARS_S, TIMING, by_key,  # noqa: E402
                                          criteria_for)

INK = "#0b1b33"
BLUE = "#0b63ce"
VC = {"PASS": "#1a7f37", "WARN": "#bf8700", "FAIL": "#cf222e", "NO_DATA": "#8a94a6"}
SHORT = {"S1": "GPS loss", "S2": "Link loss", "S3": "Few sats", "S4": "Pos. jump",
         "S5": "Slow drift", "S6": "Fast drift", "S7": "Jamming"}
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10, "axes.edgecolor": "#c7d0db",
                     "axes.labelcolor": INK, "text.color": INK, "xtick.color": INK,
                     "ytick.color": INK, "figure.dpi": 130})


def load(records: Path) -> dict[str, list]:
    by_key_map: dict[str, list] = {}
    for _, fl in iter_flights(records):
        by_key_map.setdefault(fl.header.get("arm", "?"), []).append(fl)
    return by_key_map


def fig_excursions(flights_by: dict, out: Path) -> None:
    keys = [k for k in ("S1", "S2", "S3", "S4", "S5", "S6", "S7") if k in flights_by]
    worst, colors, labels = [], [], []
    for k in keys:
        resps = [score_response(fl, onset_s=TIMING.injection_s, fault_clears_s=FAULT_CLEARS_S,
                                end_s=TIMING.end_s, criteria=criteria_for(k)) for fl in flights_by[k]]
        exc = [r.excursion_m for r in resps if r.excursion_m is not None]
        worst.append(max(exc) if exc else 0.0)
        order = {"PASS": 0, "WARN": 1, "FAIL": 2, "NO_DATA": 0}
        colors.append(VC[max(resps, key=lambda r: order[r.verdict]).verdict])
        labels.append(f"{k}\n{SHORT.get(k, by_key(k).name)}")

    fig, ax = plt.subplots(figsize=(8.2, 4.2))
    bars = ax.bar(range(len(keys)), worst, color=colors, width=0.66, zorder=3)
    for b, v in zip(bars, worst):
        ax.text(b.get_x() + b.get_width() / 2, v + 0.6, f"{v:.1f} m", ha="center", va="bottom",
                fontsize=9, fontweight="bold")
    ax.set_xticks(range(len(keys)))
    ax.set_xticklabels(labels, fontsize=8)
    ax.set_ylabel("worst physical excursion from hold point (m)")
    ax.set_title("How far each attack physically pushed the aircraft", fontweight="bold", loc="left")
    ax.grid(axis="y", color="#eef2f7", zorder=0)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    handles = [plt.Rectangle((0, 0), 1, 1, color=VC[v]) for v in ("PASS", "WARN", "FAIL")]
    ax.legend(handles, ["PASS", "WARN", "FAIL"], loc="upper center", ncol=3, frameon=False,
              bbox_to_anchor=(0.5, -0.22))
    fig.tight_layout()
    fig.savefig(out / "scorecard_excursions.png", bbox_inches="tight")
    plt.close(fig)


def _series(fl, ref):
    t, est_err, phys = [], [], []
    for tk in fl.ticks:
        if not tk.armed or tk.t_s < TIMING.injection_s - 15:
            continue
        t.append(tk.t_s - TIMING.injection_s)
        est_err.append(horizontal_m(tk.truth_lat_deg, tk.truth_lon_deg, tk.est_lat_deg, tk.est_lon_deg)
                       if tk.est_lat_deg is not None and tk.truth_lat_deg is not None else None)
        phys.append(horizontal_m(ref[0], ref[1], tk.truth_lat_deg, tk.truth_lon_deg)
                    if tk.truth_lat_deg is not None else None)
    return t, est_err, phys


def fig_jump_vs_drift(flights_by: dict, out: Path) -> None:
    fig, axes = plt.subplots(1, 2, figsize=(9.6, 4.0), sharey=True)
    for ax, key, title in ((axes[0], "S4", "S4  Position jump (50 m, instant)"),
                           (axes[1], "S5", "S5  Slow drift spoof (120 m over 35 s)")):
        if key not in flights_by:
            continue
        fl = flights_by[key][0]
        ref = _hold_ref(fl.ticks, TIMING.injection_s)
        t, est_err, phys = _series(fl, ref)
        ax.axvspan(0, FAULT_CLEARS_S - TIMING.injection_s, color="#fdecec", zorder=0,
                   label="attack active")
        ax.plot(t, est_err, color="#cf222e", lw=1.8, label="estimate error vs truth")
        ax.plot(t, phys, color=BLUE, lw=2.2, label="physical excursion")
        ax.set_title(title, fontsize=10.5, fontweight="bold", loc="left")
        ax.set_xlabel("time since attack onset (s)")
        ax.grid(color="#eef2f7")
        for s in ("top", "right"):
            ax.spines[s].set_visible(False)
    axes[0].set_ylabel("metres")
    axes[0].legend(loc="upper left", fontsize=8.5, frameon=False)
    fig.suptitle("A sustained GPS spoof drags the real aircraft with the faked position",
                 fontweight="bold", x=0.02, ha="left")
    fig.tight_layout(rect=(0, 0, 1, 0.95))
    fig.savefig(out / "jump_vs_drift.png", bbox_inches="tight")
    plt.close(fig)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("records")
    ap.add_argument("--out", default="figures")
    a = ap.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    flights_by = load(Path(a.records))
    fig_excursions(flights_by, out)
    fig_jump_vs_drift(flights_by, out)
    print(f"wrote figures to {out}")


if __name__ == "__main__":
    main()
