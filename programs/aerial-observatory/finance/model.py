#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 SWORT LLC
"""Transparent, editable unit-economics model for the observation service.

It computes the contribution per *accepted* survey and the break-even number of
surveys per year, from the editable assumptions in ``assumptions.csv``. Every
input is labelled sourced / quote / illustrative; at present they are ALL
illustrative placeholders, so the outputs are structure, not a forecast.

    python finance/model.py                 # print the model from assumptions.csv
    python finance/model.py --json out.json  # also write a machine-readable copy

The model is deliberately simple and auditable: no hidden constants, no
fabricated customers, margins or market size.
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


def compute(a: dict) -> dict:
    v = {k: a[k]["value"] for k in a}
    # Each delivered survey needs more than one acquisition attempt because some
    # abort for weather or fail quality: expected attempts = 1 / (1 - abort_rate).
    abort = min(max(v["weather_abort_rate"], 0.0), 0.95)
    attempts_per_delivered = 1.0 / (1.0 - abort)
    acquisition = v["acquisition_cost_per_attempt"] * attempts_per_delivered
    review = v["analyst_review_hours"] * v["analyst_hourly_rate"]
    variable = (acquisition + v["data_processing_cost_per_survey"] + review
                + v["travel_mobilisation_per_survey"])
    contribution = v["survey_price"] - variable
    fixed = sum(val for k, val in v.items() if k.startswith("fixed_"))
    breakeven = (fixed / contribution) if contribution > 0 else None
    return {
        "attempts_per_delivered_survey": round(attempts_per_delivered, 3),
        "variable_cost_per_survey": round(variable, 2),
        "components": {"acquisition_amortised": round(acquisition, 2),
                       "data_processing": v["data_processing_cost_per_survey"],
                       "analyst_review": round(review, 2),
                       "travel_mobilisation": v["travel_mobilisation_per_survey"]},
        "contribution_per_survey": round(contribution, 2),
        "contribution_margin": round(contribution / v["survey_price"], 3) if v["survey_price"] else None,
        "annual_fixed_cost": round(fixed, 2),
        "breakeven_surveys_per_year": None if breakeven is None else round(breakeven, 1),
    }


def sensitivity(a: dict) -> list:
    """Break-even under +/-20% moves on the three biggest drivers, one at a time."""
    out = []
    for key in ("survey_price", "acquisition_cost_per_attempt", "weather_abort_rate"):
        for mult, label in ((0.8, "-20%"), (1.2, "+20%")):
            b = {k: dict(x) for k, x in a.items()}
            b[key]["value"] = a[key]["value"] * mult
            r = compute(b)
            out.append({"driver": key, "move": label,
                        "contribution_per_survey": r["contribution_per_survey"],
                        "breakeven_surveys_per_year": r["breakeven_surveys_per_year"]})
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--assumptions", default=str(HERE / "assumptions.csv"))
    ap.add_argument("--json")
    args = ap.parse_args()

    a = load_assumptions(Path(args.assumptions))
    r = compute(a)
    cats = {x["category"] for x in a.values()}
    result = {"schema": "swort.finance_model/1", "assumptions_file": Path(args.assumptions).name,
              "assumption_categories_present": sorted(cats), "result": r, "sensitivity": sensitivity(a)}

    if cats == {"illustrative"}:
        print("  NOTE: every assumption is ILLUSTRATIVE. These numbers show structure, not a forecast.\n")
    print(f"  variable cost / delivered survey : {r['variable_cost_per_survey']:>10.2f}")
    for k, val in r["components"].items():
        print(f"      {k:<22}: {val:>10.2f}")
    print(f"  contribution / survey            : {r['contribution_per_survey']:>10.2f}  "
          f"(margin {r['contribution_margin']})")
    print(f"  annual fixed cost                : {r['annual_fixed_cost']:>10.2f}")
    print(f"  break-even surveys / year        : {r['breakeven_surveys_per_year']}")
    print("\n  sensitivity (one driver at a time, break-even surveys/year):")
    for s in result["sensitivity"]:
        print(f"      {s['driver']:<28} {s['move']:>5}: contribution {s['contribution_per_survey']:>8.2f}, "
              f"break-even {s['breakeven_surveys_per_year']}")
    if args.json:
        Path(args.json).write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        print(f"\n  wrote {args.json}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
