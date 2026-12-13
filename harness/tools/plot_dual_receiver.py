# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 SWORT LLC
"""Draw the dual-receiver figure from the stored experiment summary.

    python harness/tools/plot_dual_receiver.py \
        results/experiments/dual-receiver-2026-12-13.json \
        docs/figures/dual_receiver.png

Needs matplotlib. Plots stored worst-case displacements only; nothing is flown here.
"""
import json
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

INK, INK2, GRID = "#191919", "#666666", "#e6e6e6"
SERIES = (("baseline", "One receiver (stock)", "#9a9a9a"),
          ("gps2_affinity", "Two receivers, fault on one", "#257de0"),
          ("gps2_affinity_all", "Two receivers, fault on both", "#f47230"))
THREATS = ("S1", "S2", "S4", "S5", "S6", "S7")


def main(src, dst):
    with open(src) as fh:
        runs = json.load(fh)["runs"]
    by = {k: {s["key"]: s for s in runs[k]["scenarios"]} for k, _, _ in SERIES}
    names = {k: by["baseline"][k]["name"] for k in THREATS}
    fig, ax = plt.subplots(figsize=(9.6, 5.4), dpi=200)
    h = 0.25
    for i, key in enumerate(THREATS):
        for j, (run, _, col) in enumerate(SERIES):
            y = i + (j - 1) * (h + 0.03)
            v = by[run][key]["worst_excursion_m"]
            ax.barh(y, max(v, 0.6), height=h, color=col, zorder=3)
            ax.text(max(v, 0.6) + 1.5, y, f"{v:.0f} m" if v >= 1 else f"{v:.1f} m",
                    va="center", ha="left", fontsize=9, color=INK)
    ax.set_yticks(range(len(THREATS)), [f"{k}  {names[k]}" for k in THREATS], fontsize=10.5, color=INK)
    ax.invert_yaxis()
    ax.set_xlim(0, 140)
    ax.set_xlabel("Worst displacement from the hold point over three flights, metres",
                  fontsize=10, color=INK2)
    ax.tick_params(axis="x", colors=INK2, length=0, labelsize=9.5)
    ax.tick_params(axis="y", length=0)
    ax.grid(axis="x", color=GRID, linewidth=0.8, zorder=0)
    for s in ax.spines.values():
        s.set_visible(False)
    handles = [plt.Rectangle((0, 0), 1, 1, color=col) for _, _, col in SERIES]
    labels = [f"{lab}: grade {runs[run]['grade']}" for run, lab, _ in SERIES]
    ax.legend(handles, labels, loc="lower center", bbox_to_anchor=(0.5, 1.0), ncol=3,
              frameon=False, fontsize=10, labelcolor=INK2, handlelength=1.1)
    fig.suptitle("A second receiver helps only when the fault misses it",
                 x=0.012, ha="left", fontsize=13, fontweight="bold", color=INK)
    fig.text(0.012, 0.012, "SIMULATION ONLY. ArduCopter 4.7.3 software in the loop, EKF lane affinity on for "
             "both two-receiver runs. No flight, no hardware.", fontsize=8.5, color=INK2)
    fig.tight_layout(rect=(0, 0.04, 1, 0.97))
    fig.savefig(dst, facecolor="white")


if __name__ == "__main__":
    main(*sys.argv[1:3])
