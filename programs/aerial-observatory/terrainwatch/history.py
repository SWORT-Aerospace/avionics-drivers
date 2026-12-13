# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 SWORT LLC
"""Observation history across survey dates: linked pairwise results, no predictions.

Each interval (date k to date k+1) is measured on its own. This module only
relates those independent results; it does not smooth, interpolate, fit a rate,
or forecast. Three dates give two intervals, which is enough to say whether a
change was seen once, seen again in the same direction, or reversed, and not
enough to say anything about acceleration or failure.

Per cell, across all intervals:

* ``insufficient_evidence``   -- at least one interval has no data or withheld
  significance there. Nothing is filled in.
* ``reversal``                -- detected change of opposite sign in different intervals.
* ``successive_change``       -- detected change of the same sign in two or more intervals.
* ``single_interval_change``  -- detected in exactly one interval, below the
  detection limit in the others.
* ``no_candidate_in_any_interval`` -- no candidate here in any interval: below
  the detection limit, or isolated detections smaller than the minimum
  candidate size. This is not "stable".

"Detected" here means *part of a candidate*, not merely a cell over the
detection limit. Consecutive intervals share a survey, and that survey's noise
enters the two differences with opposite signs; counted cell by cell, that
noise imitates reversal. Requiring candidate membership (the minimum-size
filter) removes most of it, but a small feature near the detection limit can
still show a spurious reversal for the same reason, which is why reversals are
a prompt for review and not a finding.
"""

from __future__ import annotations

import numpy as np

from .measure import NO_DATA, WITHHELD

INSUFFICIENT, BELOW_ALL, SINGLE, SUCCESSIVE, REVERSAL = 0, 1, 2, 3, 4
CLASS_NAMES = {INSUFFICIENT: "insufficient_evidence", BELOW_ALL: "no_candidate_in_any_interval",
               SINGLE: "single_interval_change", SUCCESSIVE: "successive_change",
               REVERSAL: "reversal"}


def classify_history(states: list[np.ndarray], ds: list[np.ndarray],
                     labels: list[np.ndarray]) -> np.ndarray:
    """Per-cell history class from each interval's states, differences and candidate labels."""
    shape = states[0].shape
    insufficient = np.zeros(shape, dtype=bool)
    n_pos = np.zeros(shape, dtype=np.int16)
    n_neg = np.zeros(shape, dtype=np.int16)
    for st, d, lab in zip(states, ds, labels):
        insufficient |= (st == NO_DATA) | (st == WITHHELD)
        det = lab > 0
        dd = np.nan_to_num(d)
        n_pos += (det & (dd > 0)).astype(np.int16)
        n_neg += (det & (dd < 0)).astype(np.int16)
    out = np.full(shape, BELOW_ALL, dtype=np.uint8)
    n_det = n_pos + n_neg
    out[n_det == 1] = SINGLE
    out[(n_det >= 2) & ((n_pos == 0) | (n_neg == 0))] = SUCCESSIVE
    out[(n_pos > 0) & (n_neg > 0)] = REVERSAL
    out[insufficient] = INSUFFICIENT
    return out


def summarize_history(cls: np.ndarray, cell_area: float) -> dict:
    return {CLASS_NAMES[k]: {"cells": int((cls == k).sum()), "area_m2": float((cls == k).sum() * cell_area)}
            for k in CLASS_NAMES}


def candidate_history(cls: np.ndarray, labels: np.ndarray, n_cands: int) -> list[dict]:
    """For each candidate of one interval, the history classes of its cells."""
    out = []
    for i in range(1, n_cands + 1):
        cells = cls[labels == i]
        if cells.size == 0:
            out.append({"dominant": None, "fractions": {}})
            continue
        counts = {CLASS_NAMES[k]: int((cells == k).sum()) for k in CLASS_NAMES}
        fr = {k: round(v / cells.size, 3) for k, v in counts.items() if v}
        out.append({"dominant": max(fr, key=fr.get), "fractions": fr})
    return out


def link_candidates(labels_a: np.ndarray, cands_a: list[dict],
                    labels_b: np.ndarray, cands_b: list[dict]) -> list[dict]:
    """Candidates of two successive intervals that share cells."""
    both = (labels_a > 0) & (labels_b > 0)
    if not both.any():
        return []
    pairs, counts = np.unique(np.stack([labels_a[both], labels_b[both]]), axis=1, return_counts=True)
    links = []
    for (ia, ib), n in zip(pairs.T, counts):
        a, b = cands_a[ia - 1], cands_b[ib - 1]
        links.append({"earlier": a["id"], "later": b["id"], "shared_cells": int(n),
                      "relation": "same_direction" if a["direction"] == b["direction"] else "opposite_direction"})
    return sorted(links, key=lambda x: -x["shared_cells"])
