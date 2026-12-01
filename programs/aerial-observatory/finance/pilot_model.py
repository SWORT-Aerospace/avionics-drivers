#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 SWORT LLC
"""Existing-data pilot scenario for SWORT Terrain Watch (provisional).

One bounded pilot on survey data the customer already holds: no aircraft, no
acquisition and no sensor hardware. Every input is read from
``pilot_assumptions.csv`` and labelled hypothesis / measured / illustrative.
Nothing here is a quote, a signed price or an observed customer outcome.

    python finance/pilot_model.py
    python finance/pilot_model.py --json out.json

Rules the model keeps, so that nothing is counted twice:

* The rework allowance IS the cost of the one included correction round. Extra
  rounds add hours; the included round never does.
* Support and rework are money allowances, not hours. The specialist-hours line
  is the only place planned specialist time is priced.
* Sample checks and outreach are shown as a separate "loaded" view. They are
  never folded into the direct cost of the pilot they happened to precede.
* Founder labour is shown twice on purpose: a cash view (nothing is paid out)
  and an economic view (the hours still cost what a contractor would). The cash
  view is not profit.
* What the customer gains is not computed. Hours a customer's engineer no
  longer spends are capacity released, not cash saved, unless the customer
  actually reduces a payment. No customer baseline has been measured, so both
  are reported as unknown.
"""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent


def load_assumptions(path: Path) -> dict:
    rows = {}
    with path.open(encoding="utf-8") as f:
        for row in csv.DictReader(r for r in f if not r.lstrip().startswith("#")):
            rows[row["key"]] = {"value": float(row["value"]), "unit": row["unit"],
                                "category": row["category"], "note": row["note"]}
    return rows


def direct_cost(v: dict, extra_hours: float = 0.0) -> dict:
    """Direct cost of one delivered pilot. ``extra_hours`` is specialist time beyond plan."""
    labour = (v["specialist_hours"] + extra_hours) * v["specialist_hourly_rate"]
    parts = {"specialist_labour": labour, "compute_storage": v["compute_storage_cost"],
             "customer_support": v["customer_support_cost"], "included_correction_round": v["rework_allowance"]}
    return {"components": parts, "total": sum(parts.values())}


def outcome(price: float, cost: float) -> dict:
    c = price - cost
    return {"direct_cost": round(cost, 2), "contribution": round(c, 2),
            "contribution_margin": round(c / price, 3) if price else None}


def compute(a: dict) -> dict:
    v = {k: a[k]["value"] for k in a}
    price, rate = v["pilot_price"], v["specialist_hourly_rate"]
    base = direct_cost(v)
    base_out = outcome(price, base["total"])
    down = outcome(price, direct_cost(v, v["downside_additional_hours"])["total"])

    hours = [{"total_specialist_hours": h, **outcome(price, direct_cost(v, h - v["specialist_hours"])["total"])}
             for h in (6, 8, 10, 12, 16, 20)]
    rounds = [{"extra_correction_rounds": n,
               **outcome(price, direct_cost(v, n * v["extra_correction_round_hours"])["total"])}
              for n in (0, 1, 2, 3)]

    # Loaded view: unpaid work that exists only because pilots are being sold.
    def loaded(checks: float, acq_hours: float) -> dict:
        unpaid = checks * v["sample_check_hours"] * rate
        acq = acq_hours * rate
        c = base_out["contribution"] - unpaid - acq
        return {"sample_checks_per_paid_pilot": checks, "acquisition_hours_per_paid_pilot": acq_hours,
                "unpaid_sample_review": round(unpaid, 2), "acquisition": round(acq, 2),
                "loaded_contribution": round(c, 2), "loaded_margin": round(c / price, 3)}

    sample = [loaded(n, 0.0) for n in (1, 2, 3, 5)]
    acquisition = [loaded(v["sample_checks_per_paid_pilot"], h) for h in (0, 4, 6, 8, 16)]
    loaded_base = loaded(v["sample_checks_per_paid_pilot"], v["acquisition_hours_per_paid_pilot"])

    # A refunded pilot returns the price but the cost was already incurred.
    refunds = [{"refund_rate": r, "expected_contribution": round(price * (1 - r) - base["total"], 2)}
               for r in (0.0, 0.10, 0.25, 0.40)]

    # Founder vs contractor labour. Labour-type lines: specialist hours only
    # (support and the correction round are allowances that may be either).
    labour = base["components"]["specialist_labour"]
    labour_views = {
        "contractor": {"cash_out": base["total"], "cash_contribution": base_out["contribution"],
                       "economic_contribution": base_out["contribution"]},
        "founder": {"cash_out": round(base["total"] - labour, 2),
                    "cash_contribution": round(price - (base["total"] - labour), 2),
                    "economic_contribution": base_out["contribution"],
                    "unpaid_founder_hours": v["specialist_hours"],
                    "note": "cash contribution is not profit: it is unpaid founder time"},
    }

    # Payment timing: cash paid out before the final payment arrives.
    def exposure(deposit_fraction: float, cash_out: float) -> float:
        return round(max(0.0, cash_out - price * deposit_fraction), 2)

    timing = [{"deposit_fraction": d, "contractor_cash_exposure": exposure(d, base["total"]),
               "founder_cash_exposure": exposure(d, base["total"] - labour),
               "days_exposed": v["days_to_final_payment"]} for d in (0.0, v["deposit_fraction"], 1.0)]

    # One-time development versus recurring cost.
    dev_cost = v["one_time_development_hours"] * rate
    overhead_per_pilot = v["recurring_overhead_per_month"] / max(v["pilots_per_month"], 1e-9)
    after_overhead = loaded_base["loaded_contribution"] - overhead_per_pilot

    def pilots_to_recover(per_pilot: float):
        return None if per_pilot <= 0 else round(dev_cost / per_pilot, 1)

    return {
        "price": price,
        "base": {**base_out, "components": {k: round(x, 2) for k, x in base["components"].items()}},
        "downside": {**down, "additional_specialist_hours": v["downside_additional_hours"]},
        "breakeven_additional_hours": round(base_out["contribution"] / rate, 2),
        "sensitivity": {"specialist_hours": hours, "extra_correction_rounds": rounds,
                        "rejected_datasets_and_unpaid_sample_review": sample,
                        "acquisition": acquisition, "refunds": refunds,
                        "breakeven_refund_rate": round(base_out["contribution"] / price, 3),
                        "labour_source": labour_views, "payment_timing": timing},
        "loaded_base": loaded_base,
        "one_time_vs_recurring": {
            "one_time_development_cost": round(dev_cost, 2),
            "recurring_overhead_per_pilot": round(overhead_per_pilot, 2),
            "contribution_after_unpaid_work_and_overhead": round(after_overhead, 2),
            "pilots_to_recover_development_at_direct_contribution": pilots_to_recover(base_out["contribution"]),
            "pilots_to_recover_development_after_unpaid_work_and_overhead": pilots_to_recover(after_overhead),
        },
        "customer_value": {"cash_savings": None, "capacity_released_hours": None,
                           "status": "UNKNOWN: no customer baseline has been measured; "
                                     "pilot acceptance is not proof of savings"},
    }


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--assumptions", default=str(HERE / "pilot_assumptions.csv"))
    ap.add_argument("--json")
    args = ap.parse_args()

    a = load_assumptions(Path(args.assumptions))
    r = compute(a)
    cats = sorted({x["category"] for x in a.values()})
    result = {"schema": "swort.pilot_finance/1", "assumptions_file": Path(args.assumptions).name,
              "assumption_categories_present": cats, "result": r}

    def usd(x):
        return "      n/a" if x is None else f"{x:>9,.0f}"

    print("  SWORT Terrain Watch: existing-data pilot scenario")
    print("  NOTE: no input is a quote, a signed price or an observed customer outcome.")
    print(f"        categories present: {', '.join(cats)}\n")
    b, d = r["base"], r["downside"]
    print(f"  price per pilot                    : {usd(r['price'])}")
    for k, x in b["components"].items():
        print(f"      {k:<31}: {usd(x)}")
    print(f"  direct cost                        : {usd(b['direct_cost'])}")
    print(f"  contribution                       : {usd(b['contribution'])}   (margin {b['contribution_margin']:.0%})")
    print(f"\n  downside, +{d['additional_specialist_hours']:g} specialist hours   : direct cost {usd(d['direct_cost']).strip()}, "
          f"contribution {usd(d['contribution']).strip()} (margin {d['contribution_margin']:.0%})")
    print(f"  contribution reaches zero at       : {r['breakeven_additional_hours']:g} additional specialist hours")
    s = r["sensitivity"]
    print("\n  total specialist hours -> contribution")
    for x in s["specialist_hours"]:
        print(f"      {x['total_specialist_hours']:>4g} h : {usd(x['contribution'])}")
    print("  extra correction rounds (beyond the included one) -> contribution")
    for x in s["extra_correction_rounds"]:
        print(f"      {x['extra_correction_rounds']:>4g}   : {usd(x['contribution'])}")
    print("  unpaid sample checks per paid pilot (no outreach cost) -> loaded contribution")
    for x in s["rejected_datasets_and_unpaid_sample_review"]:
        print(f"      {x['sample_checks_per_paid_pilot']:>4g}   : {usd(x['loaded_contribution'])}")
    print("  outreach hours per paid pilot (with the planned sample checks) -> loaded contribution")
    for x in s["acquisition"]:
        print(f"      {x['acquisition_hours_per_paid_pilot']:>4g} h : {usd(x['loaded_contribution'])}")
    print("  full-refund rate -> expected contribution")
    for x in s["refunds"]:
        print(f"      {x['refund_rate']:>4.0%}   : {usd(x['expected_contribution'])}")
    lv = s["labour_source"]
    print("  labour source")
    print(f"      contractor : cash out {usd(lv['contractor']['cash_out']).strip()}, cash contribution "
          f"{usd(lv['contractor']['cash_contribution']).strip()}")
    print(f"      founder    : cash out {usd(lv['founder']['cash_out']).strip()}, cash contribution "
          f"{usd(lv['founder']['cash_contribution']).strip()} (NOT profit: {lv['founder']['unpaid_founder_hours']:g} unpaid hours; "
          f"economic contribution {usd(lv['founder']['economic_contribution']).strip()})")
    print("  payment timing: cash paid out before the final payment arrives")
    for x in s["payment_timing"]:
        print(f"      deposit {x['deposit_fraction']:>4.0%} : contractor {usd(x['contractor_cash_exposure']).strip()}, "
              f"founder {usd(x['founder_cash_exposure']).strip()}, for about {x['days_exposed']:g} days")
    o = r["one_time_vs_recurring"]
    print("\n  one-time development versus recurring cost")
    print(f"      one-time development cost                          : {usd(o['one_time_development_cost'])}")
    print(f"      contribution after unpaid work and monthly overhead: {usd(o['contribution_after_unpaid_work_and_overhead'])}")
    print(f"      pilots to recover development, direct contribution : {o['pilots_to_recover_development_at_direct_contribution']}")
    print(f"      pilots to recover development, after unpaid work   : "
          f"{o['pilots_to_recover_development_after_unpaid_work_and_overhead']}")
    print(f"\n  customer value: {r['customer_value']['status']}")
    if args.json:
        Path(args.json).write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        print(f"\n  wrote {args.json}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
