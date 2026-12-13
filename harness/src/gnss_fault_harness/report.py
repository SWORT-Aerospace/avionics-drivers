# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 SWORT LLC
"""Render a resilience scorecard as a self-contained HTML report.

No templating engine and no external assets: the report is one HTML file a
club can email or print. Figures, if supplied, are embedded as base64 so the
file stands alone.
"""

from __future__ import annotations

import base64
import datetime
import html
from pathlib import Path

from .scorecard import Scorecard

GRADE_COLOR = {"A": "#1a7f37", "B": "#2da44e", "C": "#bf8700", "D": "#cf5500", "F": "#cf222e",
               "withheld": "#636c76", "incomplete": "#636c76"}
VERDICT_COLOR = {"PASS": "#1a7f37", "WARN": "#bf8700", "FAIL": "#cf222e", "NO_DATA": "#636c76"}

LOGO_SVG = """<svg width="150" height="34" viewBox="0 0 150 34" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="SWORT Aerospace">
<path d="M4 7 L16 3 L28 7 L28 19 Q28 27 16 31 Q4 27 4 19 Z" fill="none" stroke="#0b63ce" stroke-width="2.2"/>
<path d="M10 16 L15 21 L23 10" fill="none" stroke="#0b63ce" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"/>
<text x="38" y="16" font-family="-apple-system,Segoe UI,Roboto,sans-serif" font-size="15" font-weight="700" fill="#0b1b33">SWORT</text>
<text x="38" y="29" font-family="-apple-system,Segoe UI,Roboto,sans-serif" font-size="9.5" letter-spacing="2.4" fill="#5b6b82">AEROSPACE</text>
</svg>"""


def _embed(path: Path) -> str:
    data = base64.b64encode(path.read_bytes()).decode()
    return f"data:image/png;base64,{data}"


def render(card: Scorecard, *, figures: dict[str, Path] | None = None) -> str:
    e = html.escape
    g = card.grade
    gcolor = GRADE_COLOR.get(g, "#636c76")
    date = datetime.date.today().isoformat()
    ap = card.autopilot
    ap_line = e(f"{ap.get('firmware', ap.get('binary', 'unknown'))}  ·  "
                f"parameter family {ap.get('family', '?')}")
    headline = ("not measured" if card.headline_excursion_m is None
                else f"{card.headline_excursion_m:.0f} m")

    rows = []
    for s in card.scenarios:
        vc = VERDICT_COLOR.get(s.verdict, "#636c76")
        exc = "n/a" if s.worst_excursion_m is None else f"{s.worst_excursion_m:.1f} m"
        rows.append(f"""<tr>
  <td class="k">{e(s.key)}</td>
  <td><b>{e(s.name)}</b><div class="thr">{e(s.threat)}</div></td>
  <td><span class="badge" style="background:{vc}">{e(s.verdict)}</span></td>
  <td class="num">{e(exc)}</td>
  <td class="num">{e(s.recovery_rate)}</td>
  <td class="sum">{e(s.summary)}</td>
</tr>""")

    figs = ""
    if figures:
        cards = "".join(
            f'<figure><img alt="{e(name)}" src="{_embed(p)}"><figcaption>{e(name)}</figcaption></figure>'
            for name, p in figures.items() if p.exists())
        if cards:
            figs = f'<h2>Figures</h2><div class="figs">{cards}</div>'

    if card.grade == "withheld":
        items = "".join(f"<li>{e(r)}</li>" for r in card.withheld_reasons)
        status_banner = (
            '<div class="invalid"><b>Grade withheld.</b> This run does not meet the conditions '
            'for a dependable grade, so no letter grade is issued (a withheld grade is not an F). '
            f'Reasons:<ul>{items}</ul>Resolve these and re-run before reading a grade.</div>')
    elif not card.valid:
        status_banner = (
            '<div class="invalid"><b>Baseline not clean.</b> The vehicle did not hold station '
            'cleanly with no fault, so the scenario results are not a valid grade. '
            'Re-run with a stable vehicle before reading them.</div>')
    else:
        status_banner = ""
    if card.scope_notes:
        status_banner += ('<div class="invalid"><b>What this grade covers.</b><ul>'
                          + "".join(f"<li>{e(n)}</li>" for n in card.scope_notes) + "</ul></div>")

    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>GNSS Resilience Scorecard, {e(card.vehicle)}</title>
<style>
  :root {{ --ink:#0b1b33; --muted:#5b6b82; --line:#e3e8ef; --bg:#f6f8fb; }}
  * {{ box-sizing:border-box; }}
  body {{ margin:0; font-family:-apple-system,Segoe UI,Roboto,Helvetica,Arial,sans-serif;
         color:var(--ink); background:var(--bg); line-height:1.5; }}
  .wrap {{ max-width:960px; margin:0 auto; padding:24px 16px 64px; }}
  header {{ display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:12px;
           padding-bottom:16px; border-bottom:2px solid var(--line); }}
  .title {{ font-size:13px; letter-spacing:3px; color:var(--muted); text-transform:uppercase; }}
  .hero {{ display:flex; gap:24px; align-items:center; flex-wrap:wrap; background:#fff;
          border:1px solid var(--line); border-radius:14px; padding:24px; margin:24px 0; }}
  .grade {{ width:120px; height:120px; border-radius:16px; display:flex; align-items:center;
           justify-content:center; font-size:68px; font-weight:800; color:#fff; flex:none; }}
  .hmeta h1 {{ font-size:22px; margin:0 0 4px; }}
  .hmeta .sub {{ color:var(--muted); font-size:14px; }}
  .headline {{ margin-top:12px; font-size:15px; }}
  .headline b {{ font-size:19px; }}
  table {{ width:100%; border-collapse:collapse; background:#fff; border:1px solid var(--line);
          border-radius:12px; overflow:hidden; font-size:14px; }}
  th,td {{ text-align:left; padding:11px 12px; border-bottom:1px solid var(--line); vertical-align:top; }}
  th {{ background:#eef2f7; font-size:12px; letter-spacing:.4px; color:var(--muted); text-transform:uppercase; }}
  td.k {{ font-weight:700; color:var(--muted); }}
  td.num {{ text-align:right; font-variant-numeric:tabular-nums; white-space:nowrap; }}
  .thr {{ color:var(--muted); font-size:12px; }}
  .sum {{ color:#33425c; font-size:13px; }}
  .badge {{ color:#fff; padding:3px 10px; border-radius:20px; font-size:12px; font-weight:700; white-space:nowrap; }}
  h2 {{ margin:32px 0 12px; font-size:16px; }}
  .figs {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(280px,1fr)); gap:16px; }}
  figure {{ margin:0; background:#fff; border:1px solid var(--line); border-radius:12px; padding:12px; }}
  figure img {{ width:100%; height:auto; display:block; }}
  figcaption {{ color:var(--muted); font-size:12px; margin-top:8px; }}
  .invalid {{ background:#fff4e5; border:1px solid #ffd8a8; color:#8a5200; padding:12px 14px;
             border-radius:10px; margin:16px 0; font-size:14px; }}
  footer {{ margin-top:40px; color:var(--muted); font-size:12px; border-top:1px solid var(--line); padding-top:16px; }}
  code {{ background:#eef2f7; padding:1px 5px; border-radius:5px; font-size:12px; }}
</style></head>
<body><div class="wrap">
<header>
  {LOGO_SVG}
  <div class="title">GNSS Resilience Scorecard</div>
</header>

{status_banner}

<div class="hero">
  <div class="grade" style="background:{gcolor}{'' if len(g)==1 else ';font-size:26px'}">{e(g if len(g)==1 else 'n/a')}</div>
  <div class="hmeta">
    <h1>{e(card.vehicle)}</h1>
    <div class="sub">{ap_line}</div>
    <div class="sub">Suite <code>{e(card.suite)}</code> · {e(card.suite_sha256[:12])} · {date}
       · score {card.score_points}/{card.max_points}</div>
    <div class="headline">Under the worst attack in this suite, the aircraft was pushed
       <b>up to {e(headline)}</b> from the point it was told to hold.</div>
  </div>
</div>

<table>
<thead><tr><th>#</th><th>Scenario</th><th>Result</th><th>Worst excursion</th><th>Recovery</th><th>What happened</th></tr></thead>
<tbody>
{"".join(rows)}
</tbody></table>

{figs}

<footer>
  <p><b>What this is.</b> A controlled test of how this aircraft's own autopilot responds when its GNSS
  input is degraded or spoofed. Every scenario runs in software-in-the-loop (or on a bench interposer):
  the GNSS signal is altered only in the data fed to the flight controller under test. No radio is
  transmitted. This measures the vehicle, not any add-on monitor.</p>
  <p><b>Limits.</b> Simulation uses the autopilot's own fault models; real-world degradation is richer.
  A grade is a comparative resilience indicator, not a safety certification or an airworthiness
  statement. The suite SHA above pins the exact scenarios used.</p>
  <p>Generated by the SWORT Resilience Kit · harness {e(card.harness_version)} ·
  <a href="https://github.com/SWORT-Aerospace/avionics-drivers">github.com/SWORT-Aerospace/avionics-drivers</a></p>
</footer>
</div></body></html>"""


def write_report(card: Scorecard, out: str | Path, figures: dict[str, Path] | None = None) -> Path:
    out = Path(out)
    out.write_text(render(card, figures=figures), encoding="utf-8")
    return out
