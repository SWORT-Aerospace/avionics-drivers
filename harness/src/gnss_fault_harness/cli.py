# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 SWORT LLC
"""``gfh``: plan, fly and score GNSS fault-injection campaigns.

    gfh plan     CAMPAIGN.toml                      what would fly, and each fault's schedule
    gfh run      CAMPAIGN.toml --sitl BIN ...       fly it on a real ArduPilot SITL binary
    gfh probe    --sitl BIN ...                     which fault classes that binary supports
    gfh score    RECORDS_DIR [--detector SPEC]...   four-quantity metrics per detector and arm
    gfh capture  CAPTURE.ubx [--detector SPEC]...   the same metrics on a real receiver capture

A detector SPEC is a built-in name or ``package.module:Class``, optionally
followed by ``@key=value,key=value`` constructor arguments, for example
``ekf_innovation@when_inapplicable=HEALTHY``.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import __version__
from .campaign import load
from .detectors import load_detector, registry
from .metrics import score, score_flight, summarize, assess, monitored_by
from .record import iter_flights

DEFAULT_DETECTORS = ("fix_status", "ekf_innovation", "raw_fused", "receiver_integrity")


def parse_detector(spec: str):
    name, _, args = spec.partition("@")
    kwargs = {}
    for item in filter(None, args.split(",")):
        k, _, v = item.partition("=")
        try:
            kwargs[k] = json.loads(v)
        except json.JSONDecodeError:
            kwargs[k] = v
    det = load_detector(name, **kwargs)
    det.name = spec
    return det


def _fmt(x, nd=1) -> str:
    if x is None:
        return "n/a"
    if isinstance(x, dict):
        x = x.get("mean")
    return f"{x:.{nd}f}"


def _table(rows: list[dict]) -> str:
    cols = ("detector", "arm", "n", "monitored_s", "gap_s", "T_NA_s", "T_UH_s", "fault_s",
            "T_FH_s", "T_SOFH_s", "false_alarm_s", "detected", "latency_med_s")
    lines = [" | ".join(cols), " | ".join("---" for _ in cols)]
    for r in rows:
        s = r["summary"]
        det = s["detected"]
        lat = s["latency_s"]
        lines.append(" | ".join([
            r["detector"], r["arm"], str(s["n_flights"]), _fmt(s["monitored_s"]),
            _fmt(s["gap_s"]), _fmt(s["t_na_s"]), _fmt(s["t_uh_s"]), _fmt(s["fault_s"]), _fmt(s["t_fh_s"]),
            _fmt(s["t_sofh_s"]), _fmt(s["false_alarm_s"]),
            "n/a" if det is None else f"{det['k']}/{det['n']}",
            "n/a" if lat is None else f"{lat['median']:.2f}",
        ]))
    return "\n".join(lines)


def cmd_plan(a) -> int:
    c = load(a.campaign)
    print(f"campaign {c.name}  sha256 {c.sha256[:16]}  seed {c.seed}")
    print(f"timing: monitored from {c.timing.arm_time_s:g} s, injection at "
          f"{c.timing.injection_s:g} s, end {c.timing.end_s:g} s; speedup {c.autopilot.speedup:g}")
    print(f"{len(c.arms)} arms x {len(c.flights)} flights = {len(c.arms) * len(c.flights)} cells")
    for arm in c.arms:
        f = arm.fault
        if f is None:
            print(f"  {arm.name:24s} nominal")
            continue
        end = "end of flight" if f.end_s is None else f"{f.end_s:g} s"
        print(f"  {arm.name:24s} {f.kind}: {f.description}; {f.onset_s:g} s to {end}")
        for t in (f.onset_s, f.onset_s + max(f.slew_s / 2, 0.0), f.onset_s + max(f.slew_s, 1.0)):
            k = f.knobs(t)
            print(f"  {'':24s}   t={t:7.2f}s  gps={'on' if k.gps_enabled else 'OFF'} "
                  f"offset=({k.offset_n_m:.1f} N, {k.offset_e_m:.1f} E) m  loss={k.byte_loss_pct:g}% "
                  f"sats={k.num_sats if k.num_sats is not None else 'default'} jam={int(k.jamming)}")
    for fl in c.flights:
        print(f"  flight {fl.id}: home {fl.home}, wind {fl.wind_speed_m_s:g} m/s from {fl.wind_dir_deg:g} deg")
    return 0


def cmd_run(a) -> int:
    from .runner import run_campaign
    c = load(a.campaign)
    results = run_campaign(c, Path(a.sitl), Path(a.out), defaults=a.defaults and Path(a.defaults),
                           eeprom=a.eeprom and Path(a.eeprom), style=a.style, arms=a.arm,
                           flights=a.flight)
    (Path(a.out) / "run.json").write_text(json.dumps(results, indent=2))
    failed = [r for r in results if r.get("error")]
    print(f"{len(results) - len(failed)}/{len(results)} cells completed; records in {a.out}")
    return 1 if failed else 0


def cmd_probe(a) -> int:
    from .autopilot import Link, SitlProcess
    from .params import ParamMap
    s = SitlProcess(Path(a.sitl), Path(a.workdir), a.home, 1.0, defaults=a.defaults and Path(a.defaults),
                    eeprom=a.eeprom and Path(a.eeprom), style=a.style)
    s.start()
    try:
        link = Link(s.url)
        pmap = ParamMap.probe(link.fetch_params(), float(a.home.split(",")[0]))
        kinds = ["denial", "link_loss", "step", "ramp", "constellation", "jamming"]
        print(json.dumps({**s.identity(), **pmap.describe(),
                          "fault_kinds": {k: pmap.supports(k) for k in kinds}}, indent=2))
    finally:
        s.stop()
    return 0


def cmd_score(a) -> int:
    dets = [parse_detector(d) for d in (a.detector or DEFAULT_DETECTORS)]
    per_flight, grouped = [], {}
    for path, fl in iter_flights(a.records):
        arm_time = (fl.header.get("campaign") or {}).get("timing", {}).get("arm_time_s", 0.0)
        for d in dets:
            s = score(d, fl, arm_time_s=arm_time)
            per_flight.append({"path": str(path), **s.to_dict()})
            grouped.setdefault((d.name, s.arm or "-"), []).append(s)
    if not per_flight:
        print(f"no flight records under {a.records}", file=sys.stderr)
        return 1
    rows = [{"detector": d, "arm": arm, "summary": summarize(v, seed=a.seed)}
            for (d, arm), v in sorted(grouped.items())]
    print(_table(rows))
    if a.json:
        Path(a.json).write_text(json.dumps({"harness_version": __version__, "summary": rows,
                                            "flights": per_flight}, indent=2))
    return 0


def cmd_capture(a) -> int:
    from .capture import UbxLibrary, read_capture
    res = read_capture(a.capture, UbxLibrary(a.lib))
    dets = [parse_detector(d) for d in (a.detector or DEFAULT_DETECTORS)]
    rows = []
    for d in dets:
        s = score_flight(res.ticks, assess(d, res.ticks), detector=d.name,
                         monitored=monitored_by(0.0), arm="capture", flight_id=Path(a.capture).name)
        rows.append({"detector": d.name, "arm": "capture", "summary": summarize([s])})
    print(f"{len(res.ticks)} NAV-PVT epochs; link: {json.dumps(res.link_stats)}")
    print("no ground truth in a capture: T_FH, T_SOFH, false alarms and latency are unavailable")
    print(_table(rows))
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="gfh", description=__doc__.splitlines()[0])
    p.add_argument("--version", action="version", version=f"gfh {__version__}")
    sub = p.add_subparsers(dest="cmd", required=True)

    sp = sub.add_parser("plan", help="show what a campaign would fly")
    sp.add_argument("campaign")
    sp.set_defaults(fn=cmd_plan)

    def sitl_args(sp):
        sp.add_argument("--sitl", required=True, help="ArduCopter SITL binary (built or fetched by you)")
        sp.add_argument("--defaults", help="ArduPilot defaults file (current launch style)")
        sp.add_argument("--eeprom", help="EEPROM image (legacy ArduCopter 3.3 launch style)")
        sp.add_argument("--style", default="auto", choices=("auto", "current", "legacy"))

    sp = sub.add_parser("run", help="fly a campaign on a real ArduPilot SITL binary")
    sp.add_argument("campaign")
    sitl_args(sp)
    sp.add_argument("--out", required=True)
    sp.add_argument("--arm", action="append", help="fly only this arm (repeatable)")
    sp.add_argument("--flight", action="append", type=int, help="fly only this flight id")
    sp.set_defaults(fn=cmd_run)

    sp = sub.add_parser("probe", help="report which fault classes a SITL binary supports")
    sitl_args(sp)
    sp.add_argument("--home", default="-35.363261,149.165230,584,353")
    sp.add_argument("--workdir", default=".gfh-probe")
    sp.set_defaults(fn=cmd_probe)

    sp = sub.add_parser("score", help="score flight records with one or more detectors")
    sp.add_argument("records")
    sp.add_argument("--detector", action="append", help=f"repeatable; built-ins: {sorted(registry())}")
    sp.add_argument("--json", help="write full per-flight results here")
    sp.add_argument("--seed", type=int, default=0, help="bootstrap seed")
    sp.set_defaults(fn=cmd_score)

    sp = sub.add_parser("capture", help="score a raw u-blox capture (no ground truth)")
    sp.add_argument("capture")
    sp.add_argument("--detector", action="append")
    sp.add_argument("--lib", help="path to libswort_avionics shared library")
    sp.set_defaults(fn=cmd_capture)

    a = p.parse_args(argv)
    try:
        return a.fn(a)
    except BrokenPipeError:  # output piped into head, less, ...: stop quietly
        sys.stderr.close()
        return 0


if __name__ == "__main__":
    sys.exit(main())
