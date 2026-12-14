# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 SWORT LLC
"""Compare two graded campaigns: a vehicle before and after a change.

The comparison is the deliverable of a mitigation study. It is deliberately
strict about when two campaigns may be compared at all: the same suite, the
same grading version, and a grade issued for both. When any of those fails the
report says "not comparable" and gives the reasons; it never prints a change
in grade that the evidence does not support.
"""

from __future__ import annotations

import datetime
import html
from pathlib import Path

from .report import GRADE_COLOR, LOGO_SVG, VERDICT_COLOR
from .scorecard import Scorecard

ORDER = {"FAIL": 0, "WARN": 1, "PASS": 2}


def _receivers(card: Scorecard) -> str:
    ap = card.autopilot
    if not ap.get("second_receiver"):
        return "one receiver"
    return "two receivers, faults on " + ("both" if ap.get("fault_receivers") == "all" else "receiver 1 only")


def compare(before: Scorecard, after: Scorecard) -> dict:
    """A plain record of what changed between two scorecards, and whether it may be read."""
    blockers, cautions = [], []
    if before.suite_sha256 != after.suite_sha256 or before.suite != after.suite:
        blockers.append("the two campaigns flew different suite definitions")
    if before.grading_version != after.grading_version:
        blockers.append("the two campaigns were graded with different grading versions")
    for label, c in (("before", before), ("after", after)):
        if c.grade == "withheld":
            blockers.append(f"the {label} grade was withheld: " + "; ".join(c.withheld_reasons))
    if before.autopilot.get("binary_sha256") != after.autopilot.get("binary_sha256"):
        cautions.append("the autopilot binary differs: this compares two builds, "
                        "not one change to one build")
    if _receivers(before) != _receivers(after):
        cautions.append(f"receiver coverage differs: before had {_receivers(before)}, "
                        f"after had {_receivers(after)}")
    for label, c in (("before", before), ("after", after)):
        cautions.extend(f"{label}: {n}" for n in c.scope_notes)

    b_by = {s.key: s for s in before.scenarios}
    rows = []
    for s in after.scenarios:
        b = b_by.get(s.key)
        if b is None:
            continue
        if b.verdict in ORDER and s.verdict in ORDER:
            step = ORDER[s.verdict] - ORDER[b.verdict]
            change = "improved" if step > 0 else "worse" if step < 0 else "same"
        else:
            change = "not scored"
        delta = (None if b.worst_excursion_m is None or s.worst_excursion_m is None
                 else round(s.worst_excursion_m - b.worst_excursion_m, 2))
        rows.append({"key": s.key, "name": s.name, "before": b.verdict, "after": s.verdict,
                     "before_excursion_m": b.worst_excursion_m, "after_excursion_m": s.worst_excursion_m,
                     "excursion_change_m": delta, "change": change})
    return {
        "schema": "srk.comparison/1",
        "comparable": not blockers,
        "not_comparable_reasons": blockers,
        "cautions": cautions,
        "suite": after.suite, "suite_sha256": after.suite_sha256,
        "grading_version": after.grading_version,
        "before": {"vehicle": before.vehicle, "grade": before.grade,
                   "score_points": before.score_points, "max_points": before.max_points,
                   "binary_sha256": before.autopilot.get("binary_sha256"), "receivers": _receivers(before)},
        "after": {"vehicle": after.vehicle, "grade": after.grade,
                  "score_points": after.score_points, "max_points": after.max_points,
                  "binary_sha256": after.autopilot.get("binary_sha256"), "receivers": _receivers(after)},
        "scenarios": rows,
        "improved": [r["key"] for r in rows if r["change"] == "improved"],
        "worse": [r["key"] for r in rows if r["change"] == "worse"],
    }


def summary_line(c: dict) -> str:
    if not c["comparable"]:
        return "NOT COMPARABLE: " + "; ".join(c["not_comparable_reasons"])
    b, a = c["before"], c["after"]
    return (f"grade {b['grade']} ({b['score_points']}/{b['max_points']}) -> "
            f"{a['grade']} ({a['score_points']}/{a['max_points']}); "
            f"{len(c['improved'])} scenarios improved, {len(c['worse'])} worse")


def render(c: dict) -> str:
    e = html.escape
    date = datetime.date.today().isoformat()

    def grade_box(side: dict) -> str:
        g = side["grade"]
        col = GRADE_COLOR.get(g, "#636c76")
        return (f'<div class="side"><div class="grade" style="background:{col}'
                f'{"" if len(g) == 1 else ";font-size:20px"}">{e(g if len(g) == 1 else "n/a")}</div>'
                f'<div><b>{e(side["vehicle"])}</b><div class="sub">{side["score_points"]}/{side["max_points"]} points'
                f' · {e(side["receivers"])}</div>'
                f'<div class="sub">binary {e((side["binary_sha256"] or "unknown")[:12])}</div></div></div>')

    banner = ""
    if not c["comparable"]:
        banner += ('<div class="warn"><b>Not comparable.</b> No change in grade is stated. Reasons:<ul>'
                   + "".join(f"<li>{e(r)}</li>" for r in c["not_comparable_reasons"]) + "</ul></div>")
    if c["cautions"]:
        banner += ('<div class="warn"><b>Read with these limits.</b><ul>'
                   + "".join(f"<li>{e(r)}</li>" for r in c["cautions"]) + "</ul></div>")

    def num(v):
        return "n/a" if v is None else f"{v:.1f} m"

    mark = {"improved": "#1a7f37", "worse": "#cf222e", "same": "#636c76", "not scored": "#636c76"}
    rows = "".join(
        f'<tr><td class="k">{e(r["key"])}</td><td><b>{e(r["name"])}</b></td>'
        f'<td><span class="badge" style="background:{VERDICT_COLOR.get(r["before"], "#636c76")}">{e(r["before"])}</span></td>'
        f'<td class="num">{num(r["before_excursion_m"])}</td>'
        f'<td><span class="badge" style="background:{VERDICT_COLOR.get(r["after"], "#636c76")}">{e(r["after"])}</span></td>'
        f'<td class="num">{num(r["after_excursion_m"])}</td>'
        f'<td style="color:{mark[r["change"]]};font-weight:700">{e(r["change"])}</td></tr>'
        for r in c["scenarios"])
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>GNSS Resilience Comparison</title>
<style>
  :root {{ --ink:#0b1b33; --muted:#5b6b82; --line:#e3e8ef; --bg:#f6f8fb; }}
  * {{ box-sizing:border-box; }}
  body {{ margin:0; font-family:-apple-system,Segoe UI,Roboto,Helvetica,Arial,sans-serif;
         color:var(--ink); background:var(--bg); line-height:1.5; }}
  .wrap {{ max-width:960px; margin:0 auto; padding:24px 16px 64px; }}
  header {{ display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:12px;
           padding-bottom:16px; border-bottom:2px solid var(--line); }}
  .title {{ font-size:13px; letter-spacing:3px; color:var(--muted); text-transform:uppercase; }}
  .hero {{ display:flex; gap:20px; align-items:center; flex-wrap:wrap; background:#fff;
          border:1px solid var(--line); border-radius:14px; padding:20px; margin:24px 0; }}
  .side {{ display:flex; gap:14px; align-items:center; flex:1 1 300px; }}
  .arrow {{ font-size:28px; color:var(--muted); }}
  .grade {{ width:84px; height:84px; border-radius:14px; display:flex; align-items:center;
           justify-content:center; font-size:48px; font-weight:800; color:#fff; flex:none; }}
  .sub {{ color:var(--muted); font-size:13px; }}
  table {{ width:100%; border-collapse:collapse; background:#fff; border:1px solid var(--line); font-size:14px; }}
  th,td {{ text-align:left; padding:10px 12px; border-bottom:1px solid var(--line); }}
  th {{ background:#eef2f7; font-size:12px; color:var(--muted); text-transform:uppercase; }}
  td.k {{ font-weight:700; color:var(--muted); }}
  td.num {{ text-align:right; font-variant-numeric:tabular-nums; white-space:nowrap; }}
  .badge {{ color:#fff; padding:3px 10px; border-radius:20px; font-size:12px; font-weight:700; }}
  .warn {{ background:#fff4e5; border:1px solid #ffd8a8; color:#8a5200; padding:12px 14px;
          border-radius:10px; margin:16px 0; font-size:14px; }}
  footer {{ margin-top:32px; color:var(--muted); font-size:12px; border-top:1px solid var(--line); padding-top:16px; }}
  code {{ background:#eef2f7; padding:1px 5px; border-radius:5px; font-size:12px; }}
</style></head>
<body><div class="wrap">
<header>{LOGO_SVG}<div class="title">GNSS Resilience Comparison</div></header>
{banner}
<div class="hero">{grade_box(c["before"])}<div class="arrow">&rarr;</div>{grade_box(c["after"])}</div>
<table>
<tr><th>#</th><th>Scenario</th><th>Before</th><th>Worst</th><th>After</th><th>Worst</th><th>Change</th></tr>
{rows}
</table>
<footer>
Suite <code>{e(c["suite"])}</code> · {e(c["suite_sha256"][:12])} · grading <code>{e(c["grading_version"])}</code> · {date}.
"Worst" is the largest displacement from the hold point over the flights of a scenario, against the
simulator reference. Software in the loop: a comparative indicator, not a certification, an airworthiness
statement or a claim about behaviour in real interference.
</footer>
</div></body></html>"""


def write(c: dict, out: Path) -> None:
    out.write_text(render(c), encoding="utf-8")
