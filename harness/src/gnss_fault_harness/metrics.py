# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 SWORT LLC
"""Exposure metrics for a GNSS-fault detector.

Let ``A = 1`` when the detector's test has evidence at a tick (its own
``applicable`` report) and ``F = 1`` when the injection schedule says a fault
is truly present. Over the monitored window:

    T_NA    = time{ A = 0 }                              inapplicable
    T_UH    = time{ A = 0  and  HEALTHY }                unsupported healthy
    T_FH    = time{ F = 1  and  HEALTHY }                false healthy
    T_SOFH  = time{ F = 1  and  A = 0  and  HEALTHY }    self-occluded false healthy

plus false-alarm time (``F = 0 and FAULT``), whether the fault was detected,
and detection latency (first FAULT at or after onset while ``F = 1``).

T_NA and T_UH need no ground truth, so they can be measured on field data.
T_FH, T_SOFH, false alarms and latency need ``F``, which only controlled
injection provides; on field data they are reported as unavailable, never as
zero.

These definitions come from the SWORT CSIA research programme (work packages
C6 to C8), where splitting a single "false healthy" figure four ways is what
showed that a denial fault occludes its own detector while a retained-fix
glitch never does.

Time accounting: each tick holds until the next one. An interval longer
than ``max_dt_s`` is a stream outage. It is excluded from every quantity and
reported as ``gap_s``, so an outage is never silently counted as healthy time.
By default ``max_dt_s`` adapts to the record: 2.5 times its median tick
interval, and never less than 0.5 s. A 10 Hz SITL record therefore treats
gaps over 0.5 s as outages, and a 1 Hz receiver capture gaps over 2.5 s.
"""

from __future__ import annotations

import math
import random
import statistics
from dataclasses import asdict, dataclass
from typing import Callable, Iterable, Sequence

from .detectors.base import Assessment, Detector, Verdict
from .record import Flight, Tick

MIN_MAX_DT_S = 0.5
GAP_FACTOR = 2.5


@dataclass
class FlightScore:
    detector: str
    arm: str | None
    flight_id: object
    has_ground_truth: bool
    monitored_s: float
    gap_s: float
    t_na_s: float
    t_uh_s: float
    fault_s: float | None
    t_fh_s: float | None
    t_sofh_s: float | None
    false_alarm_s: float | None
    onset_s: float | None
    detected: bool | None
    latency_s: float | None

    def to_dict(self) -> dict:
        d = asdict(self)
        d["false_healthy_fraction"] = (
            None if not self.fault_s else round(self.t_fh_s / self.fault_s, 6))
        d["inapplicable_fraction"] = (
            None if not self.monitored_s else round(self.t_na_s / self.monitored_s, 6))
        return d


def monitored_by(arm_time_s: float) -> Callable[[Tick], bool]:
    """The monitored window: armed (or unknown, for field data) and past arm time."""
    def pred(t: Tick) -> bool:
        return (t.armed is None or t.armed) and t.t_s >= arm_time_s
    return pred


def assess(detector: Detector, ticks: Sequence[Tick]) -> list[Assessment]:
    detector.reset()
    return [detector.update(t) for t in ticks]


def score_flight(ticks: Sequence[Tick], assessments: Sequence[Assessment], *,
                 detector: str, monitored: Callable[[Tick], bool],
                 arm: str | None = None, flight_id: object = None,
                 max_dt_s: float | None = None) -> FlightScore:
    if len(ticks) != len(assessments):
        raise ValueError("one assessment per tick is required")
    gt = any(t.fault_active is not None for t in ticks)
    intervals = [b.t_s - a.t_s for a, b in zip(ticks, ticks[1:]) if b.t_s > a.t_s]
    if max_dt_s is None:
        typical = statistics.median(intervals) if intervals else 0.0
        max_dt_s = max(MIN_MAX_DT_S, GAP_FACTOR * typical)
    good = [d for d in intervals if d <= max_dt_s]
    last_dt = statistics.median(good) if good else 0.0

    mon = gap = na = uh = fs = fh = sofh = fa = 0.0
    onset = latency = None
    for i, (t, a) in enumerate(zip(ticks, assessments)):
        dt = (ticks[i + 1].t_s - t.t_s) if i + 1 < len(ticks) else last_dt
        if not monitored(t):
            continue
        if dt > max_dt_s:
            gap += dt
            dt = 0.0
        healthy = a.verdict is Verdict.HEALTHY
        fault_verdict = a.verdict is Verdict.FAULT
        f = bool(t.fault_active)
        mon += dt
        if not a.applicable:
            na += dt
            if healthy:
                uh += dt
        if f:
            if onset is None:
                onset = t.t_s
            fs += dt
            if healthy:
                fh += dt
                if not a.applicable:
                    sofh += dt
            if fault_verdict and latency is None:
                latency = t.t_s - onset
        elif fault_verdict:
            fa += dt

    def r(x: float) -> float:
        return round(x, 6)

    return FlightScore(
        detector=detector, arm=arm, flight_id=flight_id, has_ground_truth=gt,
        monitored_s=r(mon), gap_s=r(gap), t_na_s=r(na), t_uh_s=r(uh),
        fault_s=r(fs) if gt else None,
        t_fh_s=r(fh) if gt else None,
        t_sofh_s=r(sofh) if gt else None,
        false_alarm_s=r(fa) if gt else None,
        onset_s=onset if gt else None,
        detected=(latency is not None) if (gt and onset is not None) else None,
        latency_s=r(latency) if latency is not None else None,
    )


def score(detector: Detector, flight: Flight, *, arm_time_s: float,
          max_dt_s: float | None = None) -> FlightScore:
    return score_flight(
        flight.ticks, assess(detector, flight.ticks), detector=detector.name,
        monitored=monitored_by(arm_time_s), arm=flight.header.get("arm"),
        flight_id=(flight.header.get("flight") or {}).get("id"), max_dt_s=max_dt_s)


# ---- aggregation over flights -------------------------------------------------

def _bootstrap_ci(xs: Sequence[float], rng: random.Random, n: int = 4000,
                  level: float = 0.95) -> tuple[float, float] | None:
    if len(xs) < 2:
        return None
    means = sorted(statistics.fmean(rng.choices(xs, k=len(xs))) for _ in range(n))
    lo = means[int((1 - level) / 2 * n)]
    hi = means[min(n - 1, int((1 + level) / 2 * n))]
    return (round(lo, 6), round(hi, 6))


def _wilson(k: int, n: int, z: float = 1.959964) -> tuple[float, float] | None:
    if n == 0:
        return None
    p = k / n
    den = 1 + z * z / n
    c = (p + z * z / (2 * n)) / den
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return (round(max(0.0, c - h), 6), round(min(1.0, c + h), 6))


SUMMED = ("monitored_s", "gap_s", "t_na_s", "t_uh_s", "fault_s", "t_fh_s", "t_sofh_s",
          "false_alarm_s")


def summarize(scores: Iterable[FlightScore], seed: int = 0) -> dict:
    """Per-quantity mean over flights, with a percentile bootstrap interval.

    The flight is the unit of independence. Ticks within a flight are
    autocorrelated, so resampling ticks would give intervals that are far
    too narrow.
    """
    scores = list(scores)
    rng = random.Random(seed)
    out: dict = {"n_flights": len(scores)}
    for q in SUMMED:
        xs = [getattr(s, q) for s in scores if getattr(s, q) is not None]
        if not xs:
            out[q] = None
            continue
        out[q] = {"mean": round(statistics.fmean(xs), 6), "ci95": _bootstrap_ci(xs, rng)}
    det = [s.detected for s in scores if s.detected is not None]
    out["detected"] = None if not det else {
        "k": sum(det), "n": len(det), "rate": round(sum(det) / len(det), 6),
        "wilson95": _wilson(sum(det), len(det)),
    }
    lat = [s.latency_s for s in scores if s.latency_s is not None]
    out["latency_s"] = None if not lat else {
        "median": round(statistics.median(lat), 6), "max": round(max(lat), 6), "n": len(lat),
    }
    return out
