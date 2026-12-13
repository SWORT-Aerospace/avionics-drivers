# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 SWORT LLC
"""Scenario families. A scenario is drawn from (family, seed) and is truth-side data."""

from __future__ import annotations

import numpy as np

FAMILIES = {
    "F1": "Nominal collection",
    "F2": "Sensor-quality degradation only",
    "F3": "Navigation-quality degradation only (reported by the estimator)",
    "F4": "Sensor and navigation degradation together",
    "F5": "Persistent unobservable region",
    "F6": "Temporary communications loss",
    "F7": "Payload-computer interruption and restart",
    "F8": "Misleading quality proxy (onboard metrics look good, reference accuracy is poor)",
    "F9": "Benign navigation alarm (reported quality drops, true error does not)",
}
REPLAY_FAMILIES = {
    "R1": ("S1", "Replay: sudden GPS loss (recorded ArduCopter SITL)"),
    "R4": ("S4", "Replay: 50 m position jump (recorded ArduCopter SITL)"),
    "R5": ("S5", "Replay: slow drift (recorded ArduCopter SITL)"),
    "R6": ("S6", "Replay: fast drift (recorded ArduCopter SITL)"),
}


def _run(rng, lines, tiles, lo, hi, taken):
    for _ in range(50):
        n = int(rng.integers(lo, hi + 1))
        line, start = int(rng.integers(0, lines)), int(rng.integers(0, tiles - n + 1))
        cells = [(line, start + k) for k in range(n)]
        if not any(c in taken for c in cells):
            taken.update(cells)
            return cells
    return []


def make(family: str, seed: int, protocol: dict) -> dict:
    s = protocol["site"]
    lines, tiles = s["lines"], s["tiles"]
    base_s = (lines * tiles * s["tile_len_m"] + (lines - 1) * s["line_spacing_m"]) / s["speed_m_s"]
    fam_no = int(family[1:]) + (100 if family.startswith("R") else 0)
    rng = np.random.default_rng([seed, fam_no])
    taken: set = set()
    sc = {"family": family, "seed": seed, "variant": "", "rough": [], "geom": [], "persistent": [],
          "changed": [], "events": {}}
    all_tiles = [(l, i) for l in range(lines) for i in range(tiles)]
    pick = rng.choice(len(all_tiles), size=4 + 4, replace=False)
    sc["rough"] = [all_tiles[k] for k in pick[:4]]
    sc["changed"] = [all_tiles[k] for k in pick[4:]]
    taken.update(sc["rough"])
    ev = sc["events"]

    def window(lo, hi, dlo, dhi):
        t0 = float(rng.uniform(lo, hi) * base_s)
        return t0, t0 + float(rng.uniform(dlo, dhi))

    def sensor_noise():
        t0, t1 = window(0.1, 0.6, 60, 200)
        ev["sensor_noise"] = {"t0": t0, "t1": t1, "mult": float(rng.uniform(3.5, 5.5)), "rf": 0.85}

    def nav(reported):
        t0, t1 = window(0.1, 0.6, 60, 250)
        ev["nav"] = {"t0": t0, "t1": t1, "peak_m": float(rng.uniform(3, 10)),
                     "bearing": float(rng.uniform(0, 2 * np.pi)), "reported": reported,
                     "report_gain": float(rng.uniform(0.7, 1.2)), "alarm_sigma_m": float(rng.uniform(2, 4))}

    if family == "F2":
        sensor_noise()
        sc["geom"] = _run(rng, lines, tiles, 3, 5, taken)
        if rng.random() < 0.5:
            sc["variant"] = "with persistent timing fault"
            ev["timing_fault"] = {"t0": float(rng.uniform(0.25, 0.7) * base_s)}
    elif family == "F3":
        nav("tracks")
        if rng.random() < 0.2:
            sc["variant"] = "with loss of fix"
            t0 = ev["nav"]["t0"] + 10
            ev["nav"]["loss"] = {"t0": t0, "t1": t0 + float(rng.uniform(15, 60))}
    elif family == "F4":
        sensor_noise()
        nav("tracks")
        sc["geom"] = _run(rng, lines, tiles, 3, 4, taken)
    elif family == "F5":
        sc["persistent"] = _run(rng, lines, tiles, 3, 4, taken) + _run(rng, lines, tiles, 3, 4, taken)
        sc["geom"] = _run(rng, lines, tiles, 3, 5, taken)
    elif family == "F6":
        t0, t1 = window(0.1, 0.45, 200, 500)
        ev["comms"] = {"t0": t0, "t1": t1}
        sensor_noise()
        sc["geom"] = _run(rng, lines, tiles, 3, 5, taken)
    elif family == "F7":
        t0, t1 = window(0.15, 0.7, 20, 50)
        ev["outage"] = {"t0": t0, "t1": t1}
    elif family == "F8":
        if seed % 2 == 0:
            sc["variant"] = "constant range bias"
            ev["range_bias_m"] = float(rng.uniform(0.2, 0.35))
        else:
            sc["variant"] = "navigation error with nominal reported quality"
            nav("nominal")
    elif family == "F9":
        nav("alarm_only")
        sensor_noise()
    elif family.startswith("R"):
        ev["nav_replay"] = {"scenario": REPLAY_FAMILIES[family][0], "flight": seed % 3,
                            "t_ep": float(rng.uniform(0.15, 0.6) * base_s)}
        sc["variant"] = f"record {REPLAY_FAMILIES[family][0]}/flight_{seed % 3}"
    return sc
