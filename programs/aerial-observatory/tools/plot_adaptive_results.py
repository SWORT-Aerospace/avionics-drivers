# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 SWORT LLC
"""Draw the headline figure for docs/adaptive-observatory from a frozen results file.

    python tools/plot_adaptive_results.py \
        docs/adaptive-observatory/results/evaluation_synthetic.json.gz \
        docs/adaptive-observatory/figures/evaluation_synthetic.png

Needs matplotlib. Plots the stored aggregate means only; nothing is simulated here.
"""
import gzip
import json
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

NAMES = {"A": "A  Fixed survey plan", "B": "B  Flight-resilience awareness alone",
         "C": "C  Adaptive observation alone", "D": "D  Integrated (navigation-aware adaptive)"}
INK, INK2, GRID = "#191919", "#666666", "#e6e6e6"
SERIES = (("verified_tiles", "Verified against withheld truth", "#257de0"),
          ("incorrectly_accepted_tiles", "Accepted by the system but wrong", "#f47230"))


def main(src, dst):
    opener = gzip.open if src.endswith(".gz") else open
    with opener(src, "rt") as fh:
        res = json.load(fh)
    agg = res["aggregate"]["ALL"]
    n = len({(r["family"], r["seed"]) for r in res["runs"]})
    fig, ax = plt.subplots(figsize=(9.6, 4.2), dpi=200)
    h = 0.34
    for i, c in enumerate("ABCD"):
        for j, (key, _, col) in enumerate(SERIES):
            y = i + (j - 0.5) * (h + 0.04)
            v = agg[c][key]
            ax.barh(y, v, height=h, color=col, zorder=3)
            ax.text(v + 1.2, y, f"{v:.1f}", va="center", ha="left", fontsize=10, color=INK)
    ax.set_yticks(range(4), [NAMES[c] for c in "ABCD"], fontsize=10.5, color=INK)
    ax.invert_yaxis()
    ax.set_xlim(0, 96)
    ax.set_xticks([0, 24, 48, 72, 96])
    ax.set_xlabel("Mean tiles per mission, of 96", fontsize=10, color=INK2)
    ax.tick_params(axis="x", colors=INK2, length=0, labelsize=9.5)
    ax.tick_params(axis="y", length=0)
    ax.grid(axis="x", color=GRID, linewidth=0.8, zorder=0)
    for s in ax.spines.values():
        s.set_visible(False)
    handles = [plt.Rectangle((0, 0), 1, 1, color=col) for _, _, col in SERIES]
    ax.legend(handles, [lab for _, lab, _ in SERIES], loc="lower center", bbox_to_anchor=(0.5, 1.0),
              ncol=2, frameon=False, fontsize=10, labelcolor=INK2, handlelength=1.1)
    fig.suptitle("The integrated design verified fewer tiles than adaptive observation alone",
                 x=0.012, ha="left", fontsize=13, fontweight="bold", color=INK)
    fig.text(0.012, 0.012, f"SIMULATION ONLY. {n} held-out synthetic missions per configuration, protocol "
             f"{res['protocol']} ({res['protocol_sha256'][:12]}). No flight, no hardware.",
             fontsize=8.5, color=INK2)
    fig.tight_layout(rect=(0, 0.04, 1, 0.97))
    fig.savefig(dst, facecolor="white")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
