# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 SWORT LLC
"""Print the tables used in docs/adaptive-observatory/RESULTS.md from a results file.

    python tools/adaptive_summary.py docs/adaptive-observatory/results/evaluation_synthetic.json.gz
"""
import gzip
import json
import sys

import numpy as np


def boot(d, n=4000):
    rng = np.random.default_rng(0)
    m = d[rng.integers(0, len(d), size=(n, len(d)))].mean(axis=1)
    return np.percentile(m, 2.5), np.percentile(m, 97.5)


def main(path):
    opener = gzip.open if str(path).endswith('.gz') else open
    with opener(path, 'rt') as fh:
        res = json.load(fh)
    cfgs, runs = res["configs"], res["runs"]
    by = {(r["family"], r["seed"], r["config"]): r["metrics"] for r in runs}
    keys = sorted({(r["family"], r["seed"]) for r in runs})
    early = {k for k in keys if any(by[(*k, c)]["ended_by"] for c in cfgs)}
    print(f"{res['protocol']} sha256 {res['protocol_sha256'][:12]} | {res.get('kind')} | {res.get('split')} | "
          f"{len(res['seeds'])} seeds x {len(res['families'])} families | missions ended early in any configuration: "
          f"{len(early)} of {len(keys)}")
    cols = [("verified_tiles", "verified"), ("incorrectly_accepted_tiles", "wrong"), ("unresolved_tiles", "unresolved"),
            ("unobserved_tiles", "unobserved"), ("rejected_but_good_tiles", "rejected-good"),
            ("changed_tiles_missed", "changes-missed"), ("followup_tiles", "followups"),
            ("unnecessary_followup_tiles", "unnecessary"), ("flight_s_with_true_nav_error_over_limit", "s-true-nav-bad"),
            ("followup_s_outside_nav_requirement", "followup-s-nav-bad"), ("energy_used_m", "energy-m"),
            ("mission_time_s", "time-s")]
    print("\nALL families, mean per mission\nconfig " + " ".join(f"{n:>14}" for _, n in cols) + "  completed")
    for c in cfgs:
        a = res["aggregate"]["ALL"][c]
        print(f"{c:<6} " + " ".join(f"{a[m]:14.2f}" for m, _ in cols) + f"  {a['base_plan_completed_fraction']:.2f}")
    print("\nmax planner decision time, ms (this host):",
          max(res["aggregate"]["ALL"][c]["latency_ms_max"] for c in cfgs),
          "| reserve violations:", sum(res["aggregate"]["ALL"][c]["reserve_violations"] for c in cfgs))
    for name, sel in (("no early end", [k for k in keys if k not in early]), ("ended early", sorted(early))):
        if not sel:
            continue
        print(f"\nstratum: {name} (n={len(sel)})")
        print("  mean verified/wrong: " + "  ".join(
            f"{c}:{np.mean([by[(*k, c)]['verified_tiles'] for k in sel]):.1f}/"
            f"{np.mean([by[(*k, c)]['incorrectly_accepted_tiles'] for k in sel]):.1f}" for c in cfgs))
        for a, b in (("D", "C"), ("D", "B"), ("D", "A"), ("D", "E"), ("C", "E")):
            for metric in ("verified_tiles", "incorrectly_accepted_tiles"):
                d = np.array([by[(*k, a)][metric] - by[(*k, b)][metric] for k in sel], dtype=float)
                lo, hi = boot(d)
                print(f"  {a}-{b} {metric:<27} {d.mean():+.2f} [{lo:+.2f}, {hi:+.2f}]")
    print("\nnet tiles (verified minus incorrectly accepted), ALL: " + "  ".join(
        f"{c}:{res['aggregate']['ALL'][c]['verified_tiles'] - res['aggregate']['ALL'][c]['incorrectly_accepted_tiles']:.1f}"
        for c in cfgs))


if __name__ == "__main__":
    main(sys.argv[1])
