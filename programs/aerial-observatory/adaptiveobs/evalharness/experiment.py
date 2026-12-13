# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 SWORT LLC
"""Run configurations against scenarios, on matched worlds, and aggregate."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np

from ..coordinator import CONFIGS, Coordinator
from ..pod import Pod
from . import scenarios
from .evaluate import score
from .world import World

PROTOCOL_DIR = Path(__file__).resolve().parent.parent / "protocols"
METRICS = ("verified_tiles", "incorrectly_accepted_tiles", "unresolved_tiles", "unobserved_tiles",
           "rejected_but_good_tiles", "changed_tiles_missed", "followup_tiles", "unnecessary_followup_tiles",
           "followup_s_outside_nav_requirement", "flight_s_with_true_nav_error_over_limit",
           "requests_rejected", "recovery_requests", "energy_used_m", "mission_time_s")


def load_protocol(name: str = "adaptive-observation-v1") -> dict:
    path = PROTOCOL_DIR / f"{name}.json"
    raw = path.read_bytes()
    p = json.loads(raw)
    p["_sha256"] = hashlib.sha256(raw).hexdigest()
    return p


def run_one(protocol: dict, family: str, seed: int, config: str, keep_log: bool = False) -> dict:
    sc = scenarios.make(family, seed, protocol)
    world = World(protocol, sc)                       # every configuration gets an identical world
    pod = Pod(world.site, world, protocol["limits"]["max_recovery_attempts"])
    co = Coordinator(CONFIGS[config], protocol, world, pod, world.nav_source, world.nav_provenance,
                     control=world.control_points())
    result = co.run()
    out = {"family": family, "seed": seed, "variant": sc["variant"], "config": config,
           "metrics": score(result, world, protocol)}
    if keep_log:
        out["result"] = result
        out["truth"] = {
            "scenario": json.loads(json.dumps(sc, default=list)),
            "passes": {k: {**v, "tile": list(v["tile"])} for k, v in world.pass_truth.items()},
            "nav_source": world.nav_source, "nav_provenance": world.nav_provenance}
    return out


def _boot(d: np.ndarray, seed: int = 0, n: int = 4000) -> tuple[float, float]:
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(d), size=(n, len(d)))
    m = d[idx].mean(axis=1)
    return float(np.percentile(m, 2.5)), float(np.percentile(m, 97.5))


def run_matrix(protocol: dict, families: list[str], seeds: list[int], configs: list[str]) -> dict:
    rows = [run_one(protocol, f, s, c) for f in families for s in seeds for c in configs]
    agg, paired = {}, {}
    for f in families + ["ALL"]:
        agg[f] = {}
        for c in configs:
            sel = [r["metrics"] for r in rows if r["config"] == c and (f == "ALL" or r["family"] == f)]
            a = {m: round(float(np.mean([x[m] for x in sel])), 3) for m in METRICS}
            a["base_plan_completed_fraction"] = round(float(np.mean([x["base_plan_completed"] for x in sel])), 3)
            a["reserve_violations"] = int(sum(x["reserve_violated"] for x in sel))
            a["latency_ms_max"] = max((x["planner_latency_ms_max"] or 0.0) for x in sel)
            a["n"] = len(sel)
            agg[f][c] = a
        paired[f] = {}
        for a_, b_ in (("D", "A"), ("D", "B"), ("D", "C"), ("D", "E"), ("C", "E"), ("D", "F"), ("D", "G"), ("D", "H"), ("B", "A"),
                       ("I", "D"), ("I", "C"), ("J", "I"), ("J", "C"), ("K", "C"), ("J", "A")):
            if a_ not in configs or b_ not in configs:
                continue
            for metric in ("verified_tiles", "incorrectly_accepted_tiles"):
                key = lambda r: (r["family"], r["seed"])
                va = {key(r): r["metrics"][metric] for r in rows if r["config"] == a_ and (f == "ALL" or r["family"] == f)}
                vb = {key(r): r["metrics"][metric] for r in rows if r["config"] == b_ and (f == "ALL" or r["family"] == f)}
                d = np.array([va[k] - vb[k] for k in sorted(va)], dtype=float)
                lo, hi = _boot(d)
                paired[f].setdefault(f"{a_}-{b_}", {})[metric] = {
                    "mean_difference": round(float(d.mean()), 3), "ci95": [round(lo, 3), round(hi, 3)],
                    "wins": int((d > 0).sum()), "ties": int((d == 0).sum()), "losses": int((d < 0).sum())}
    return {"protocol": protocol["id"], "protocol_sha256": protocol["_sha256"], "families": families,
            "seeds": seeds, "configs": configs, "aggregate": agg, "paired": paired,
            "runs": [{k: r[k] for k in ("family", "seed", "variant", "config", "metrics")} for r in rows]}
