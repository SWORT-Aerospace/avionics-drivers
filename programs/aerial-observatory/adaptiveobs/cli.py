# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 SWORT LLC
"""``adaptobs``: run the adaptive-observation demonstrator. Simulation and replay only."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


def _seeds(protocol: dict, split: str, n: int | None) -> list[int]:
    lo, hi = protocol["seeds"][split]
    s = list(range(lo, hi + 1))
    return s if n is None else s[:n]


def cmd_protocol(a) -> int:
    from .evalharness.experiment import load_protocol
    p = load_protocol(a.protocol)
    print(f"{p['id']}  sha256 {p['_sha256']}\n{p['status']}")
    return 0


def cmd_run(a) -> int:
    from .evalharness.experiment import load_protocol, run_one
    from . import console
    p = load_protocol(a.protocol)
    r = run_one(p, a.family, a.seed, a.config, keep_log=True)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    truth = r.pop("truth")
    (out / "run.json").write_text(json.dumps(r, indent=1), encoding="utf-8")
    (out / "evaluator_truth.json").write_text(json.dumps(truth, indent=1), encoding="utf-8")
    (out / "console.html").write_text(console.build(r, truth, p), encoding="utf-8")
    m = r["metrics"]
    print(f"SIMULATION. {a.family} seed {a.seed} configuration {a.config} ({r['result']['label']})")
    print(f"  verified against truth: {m['verified_tiles']} tiles ({m['verified_area_ha']} ha); "
          f"incorrectly accepted: {m['incorrectly_accepted_tiles']}; unresolved: {m['unresolved_tiles']}; "
          f"never recorded: {m['unobserved_tiles']}")
    print(f"  follow-up tiles flown: {m['followup_tiles']} ({m['unnecessary_followup_tiles']} unnecessary); "
          f"requests {m['requests']}, rejected {m['requests_rejected']}; ended by: {m['ended_by'] or 'normal landing'}")
    print(f"  wrote {out / 'run.json'}, {out / 'evaluator_truth.json'}, {out / 'console.html'}")
    return 0


def cmd_matrix(a) -> int:
    from .evalharness.experiment import load_protocol, run_matrix
    p = load_protocol(a.protocol)
    fams = p["replay_families"] if a.replay else p["families"]
    res = run_matrix(p, a.family or fams, _seeds(p, a.split, a.n), a.config or p["configs"])
    res["split"], res["kind"] = a.split, "replay" if a.replay else "synthetic"
    if a.out:
        Path(a.out).parent.mkdir(parents=True, exist_ok=True)
        Path(a.out).write_text(json.dumps(res, indent=1) + "\n", encoding="utf-8")
    cfgs = res["configs"]
    print(f"SIMULATION. {res['protocol']} ({res['protocol_sha256'][:12]}), {a.split} seeds, n={len(res['seeds'])} per family")
    print("mean verified tiles / incorrectly accepted tiles, of 96")
    print("family  " + "  ".join(f"{c:>10}" for c in cfgs))
    for f in res["families"] + ["ALL"]:
        row = res["aggregate"][f]
        print(f"{f:<7} " + "  ".join(f"{row[c]['verified_tiles']:5.1f}/{row[c]['incorrectly_accepted_tiles']:4.1f}" for c in cfgs))
    for k, v in res["paired"]["ALL"].items():
        d = v["verified_tiles"]
        print(f"  {k}: verified {d['mean_difference']:+.2f} [{d['ci95'][0]:+.2f}, {d['ci95'][1]:+.2f}]  "
              f"incorrectly accepted {v['incorrectly_accepted_tiles']['mean_difference']:+.2f}")
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="adaptobs", description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)
    ap.add_argument("--protocol", default="adaptive-observation-v1",
                    help="protocol file name without .json (adaptive-observation-v1 or adaptive-observation-v2)")
    sub.add_parser("protocol", help="print the frozen protocol id and hash").set_defaults(fn=cmd_protocol)
    sp = sub.add_parser("run", help="run one mission and write its log, truth file and console page")
    sp.add_argument("--family", default="F4")
    sp.add_argument("--seed", type=int, default=1000)
    sp.add_argument("--config", default="D")
    sp.add_argument("--out", required=True)
    sp.set_defaults(fn=cmd_run)
    sp = sub.add_parser("matrix", help="run the comparison matrix on matched worlds")
    sp.add_argument("--split", choices=("development", "evaluation"), default="development")
    sp.add_argument("--replay", action="store_true", help="recorded-flight replay families instead of synthetic")
    sp.add_argument("--family", action="append")
    sp.add_argument("--config", action="append")
    sp.add_argument("-n", type=int, help="first n seeds of the split only")
    sp.add_argument("--out")
    sp.set_defaults(fn=cmd_matrix)
    a = ap.parse_args(argv)
    return a.fn(a)


if __name__ == "__main__":
    sys.exit(main())
