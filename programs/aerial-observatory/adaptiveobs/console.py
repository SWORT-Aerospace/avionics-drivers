# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 SWORT LLC
"""Experiment console: a self-contained replay page for one recorded run.

The page replays the decision log of a finished simulated mission. The
operator view is built only from what the operational side logged. Simulator
truth is embedded separately and is shown only in the evaluator view.
"""

from __future__ import annotations

import json
from pathlib import Path

TEMPLATE = Path(__file__).with_name("console_template.html")


def build(run: dict, truth: dict | None, protocol: dict) -> str:
    site = protocol["site"]
    op = {"family": run["family"], "seed": run["seed"], "variant": run["variant"], "config": run["config"],
          "label": run["result"]["label"], "site": site, "log": run["result"]["log"],
          "budget_m": run["result"]["budget_m"], "reserve_m": run["result"]["reserve_m"],
          "final_tiles": run["result"]["tiles"], "protocol": protocol["id"],
          "requirement": protocol["requirement"], "nav_requirement": protocol["nav_requirement"],
          "nav_provenance": (truth or {}).get("nav_provenance", "simulation"),
          "nav_source": (truth or {}).get("nav_source", "")}
    ev = None
    if truth is not None:
        ev = {"passes": truth["passes"], "scenario": truth["scenario"], "metrics": run["metrics"]}
    html = TEMPLATE.read_text(encoding="utf-8")
    return (html.replace("/*__OPERATIONAL__*/null", json.dumps(op, separators=(",", ":")).replace("</", "<\\/"))
                .replace("/*__EVALUATOR__*/null", json.dumps(ev, separators=(",", ":")).replace("</", "<\\/")))
