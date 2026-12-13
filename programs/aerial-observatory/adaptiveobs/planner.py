# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 SWORT LLC
"""Bounded, deterministic observation planner.

Three modes, selected by configuration:

* ``fixed``  never asks for anything; it only judges what was collected.
* ``naive``  the simple repeat-pass rule: any tile that fails the onboard
  checks is re-flown with the same geometry at the next opportunity.
* ``recov``  attaches a recoverability HYPOTHESIS to each failed tile from the
  evidence available onboard, and maps it to a bounded action: repeat now,
  repeat when conditions have changed, try the other supported geometry once,
  ask the instrument to recover, or stop spending on the region.

``nav_accept`` adds reported navigation quality to the onboard checks and, in
``recov`` mode, to the readiness test. The hypotheses are labels for a pattern
of evidence. They are not diagnoses, and the names say so.

The planner only ever proposes actions from a fixed list. It cannot generate a
flight path: a segment is a contiguous run of tiles on an existing survey line,
flown on that line or on one fixed lateral offset.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

from . import navquality
from .schemas import MeasurementRecord, NavigationQuality, ObservationQuality, ObservationRequest, SensorHealth
from .site import Site

PLANNER_VERSION = "adaptobs.planner/1"

HYPOTHESES = {
    "not_recorded": "no frame was recorded for this tile",
    "instrument_fault_at_acquisition": "the instrument reported a fault or invalid timing when this tile was acquired",
    "nav_degraded_at_acquisition": "reported navigation quality was outside the requirement when this tile was acquired",
    "low_return": "few samples returned a range; viewing geometry or an obstruction may explain it",
    "high_noise": "the surface fit is noisy; a passing instrument disturbance or rough ground may explain it",
    "inconsistent_repeats": "two passes that each look acceptable disagree with each other",
    "failed_onboard_checks": "the tile failed the onboard checks (no hypothesis formed in this mode)",
    "control_check_failed": "a control tile of surveyed elevation, measured close in time to this tile, "
                            "disagreed with its survey value; a calibration or position offset may explain it",
}


@dataclass
class TileEntry:
    obs: list[dict] = field(default_factory=list)   # {oq, rec, nav_ok, health_ok}
    followups: int = 0
    alt_tried: bool = False
    attempted: bool = False            # the base plan has passed over this tile
    gave_up: str | None = None


class Planner:
    def __init__(self, site: Site, protocol: dict, mode: str, nav_accept: bool, reserve_m: float,
                 nav_slope_aware: bool = False, control: dict | None = None):
        assert mode in ("fixed", "naive", "recov")
        self.site, self.p, self.mode, self.nav_accept, self.reserve_m = site, protocol, mode, nav_accept, reserve_m
        self.nav_slope_aware = nav_slope_aware
        self.acc, self.lim = protocol["onboard_acceptance"], protocol["limits"]
        self.priors = protocol["planner"]["recovery_priors"]
        self.book = {(l, i): TileEntry() for l in range(site.lines) for i in range(site.tiles)}
        self._n = 0
        self._recent_noise: list[float] = []
        # Ground control: tiles whose elevation was surveyed independently. Operational
        # knowledge supplied before the flight, not simulator truth about the measurement.
        self.control = control or {}
        self.control_checks: list[dict] = []

    # ---- evidence in ------------------------------------------------------
    def ingest(self, oq: ObservationQuality, rec: MeasurementRecord, nav: NavigationQuality | None,
               health: SensorHealth) -> None:
        if self.nav_slope_aware:
            nav_ok, nav_why = navquality.meets_for_measurement(nav, self.p["nav_requirement"], oq.fitted_slope)
        else:
            nav_ok, why = navquality.meets(nav, self.p["nav_requirement"])
            nav_why = "meets the navigation requirement" if nav_ok else "; ".join(why)
        self.book[tuple(oq.tile)].obs.append({"oq": oq, "rec": rec, "nav_ok": nav_ok, "nav_why": nav_why,
                                              "health_ok": health.usable})
        tile = tuple(oq.tile)
        if tile in self.control and rec.value is not None and self._basic_fail(self.book[tile].obs[-1]) is None:
            c = self.control[tile]
            res = rec.value - c["elevation_m"]
            lim = self.p["control"]["max_abs_residual_m"]
            self.control_checks.append({"t": oq.t_s, "tile": list(tile), "residual_m": round(res, 4),
                                        "limit_m": lim, "ok": abs(res) <= lim,
                                        "observation_id": oq.observation_id, "_new": True})
        if oq.noise_estimate_m is not None and oq.return_fraction >= self.acc["min_return_fraction"]:
            self._recent_noise = (self._recent_noise + [oq.noise_estimate_m])[-5:]

    def mark_attempted(self, tile: tuple[int, int]) -> None:
        self.book[tile].attempted = True

    def noise_indicator_ok(self) -> bool:
        """Is the instrument's recent noise level back to normal? Median of the last five fits."""
        if not self._recent_noise:
            return True
        s = sorted(self._recent_noise)
        return s[len(s) // 2] <= self.acc["max_noise_est_m"]

    # ---- judging what was collected ----------------------------------------
    def _control_fail(self, t: float) -> bool:
        """Did the control check on either side of time t fail? No check on a side counts as no evidence."""
        before = [c for c in self.control_checks if c["t"] <= t]
        after = [c for c in self.control_checks if c["t"] > t]
        return bool((before and not before[-1]["ok"]) or (after and not after[0]["ok"]))

    def control_ok_now(self) -> bool:
        return not self.control_checks or self.control_checks[-1]["ok"]

    def _fails(self, o: dict) -> str | None:
        basic = self._basic_fail(o)
        if basic is None and self.control and self._control_fail(o["oq"].t_s):
            return "control_check_failed"
        return basic

    def _basic_fail(self, o: dict) -> str | None:
        oq = o["oq"]
        if not o["health_ok"]:
            return "instrument_fault_at_acquisition"
        if self.nav_accept and not o["nav_ok"]:
            return "nav_degraded_at_acquisition"
        if oq.return_fraction < self.acc["min_return_fraction"] or oq.noise_estimate_m is None:
            return "low_return"
        if oq.noise_estimate_m > self.acc["max_noise_est_m"]:
            return "high_noise"
        return None

    def judge(self, tile: tuple[int, int]) -> tuple[str, str | None, str | None]:
        """(status, hypothesis, accepted observation id). Status: accepted | unresolved | unobserved."""
        e = self.book[tile]
        if not e.obs:
            return "unobserved", "not_recorded", None
        passing = [o for o in e.obs if self._fails(o) is None]
        if passing:
            last = passing[-1]
            if len(passing) >= 2 and e.obs.index(last) == e.obs.index(passing[-2]) + 1:
                d = last["oq"].repeat_discrepancy_m
                if d is not None and d > self.acc["max_repeat_discrepancy_m"]:
                    return "unresolved", "inconsistent_repeats", None
            return "accepted", None, last["oq"].observation_id
        return "unresolved", self._fails(e.obs[-1]), None

    def summary(self) -> dict:
        out = {}
        for tile, e in self.book.items():
            st, hyp, oid = self.judge(tile)
            out[tile] = {"status": st, "hypothesis": hyp, "accepted_observation": oid,
                         "gave_up": e.gave_up, "followups": e.followups, "passes": len(e.obs)}
        return out

    # ---- what to do about a tile -------------------------------------------
    def _plan_tile(self, tile, ctx) -> tuple[str, str, bool, float] | None:
        """(action, hypothesis, ready_now, prior) or None if nothing should be asked."""
        e = self.book[tile]
        st, hyp, _ = self.judge(tile)
        if st == "accepted" or e.gave_up or not e.attempted:
            return None
        if e.followups >= self.lim["max_followups_per_tile"]:
            e.gave_up = "follow-up limit reached"
            return None
        if self.mode == "naive":
            return "repeat_segment", "failed_onboard_checks", True, self.priors["failed_onboard_checks"]
        ready = ctx["health_ok"] and (ctx["nav_ok"] or not self.nav_accept)
        if hyp == "control_check_failed":
            # A repeat is only worth flying once a later control check has passed.
            return "repeat_segment", hyp, ready and self.control_ok_now(), self.priors[hyp]
        if hyp == "low_return":
            if e.alt_tried:
                e.gave_up = "low return on both supported geometries: persistent obstruction suspected"
                return None
            return "alt_geometry_segment", hyp, ready, self.priors[hyp]
        if hyp == "high_noise":
            noisy = sum(1 for o in e.obs if (o["oq"].noise_estimate_m or 0) > self.acc["max_noise_est_m"])
            if noisy >= 2:
                e.gave_up = "noisy on repeated passes while the instrument was otherwise normal: location effect suspected"
                return None
            return "repeat_segment", hyp, ready and ctx["noise_ok"], self.priors[hyp]
        return "repeat_segment", hyp, ready, self.priors[hyp]

    def runs(self, ctx: dict, only_line: int | None = None) -> list[dict]:
        """Contiguous runs of tiles that share an action and a readiness state."""
        out = []
        lines = range(self.site.lines) if only_line is None else [only_line]
        for line in lines:
            cur = None
            for i in range(self.site.tiles):
                plan = self._plan_tile((line, i), ctx)
                key = None if plan is None else (plan[0], plan[2])
                if cur and (key != cur["key"] or len(cur["tiles"]) >= self.lim["max_segment_tiles"]):
                    out.append(cur)
                    cur = None
                if plan is not None:
                    if cur is None:
                        cur = {"key": key, "line": line, "tiles": [], "action": plan[0], "ready": plan[2],
                               "hyps": [], "benefit": 0.0}
                    cur["tiles"].append(i)
                    cur["hyps"].append(plan[1])
                    cur["benefit"] += plan[3]
            if cur:
                out.append(cur)
        for r in out:
            geom = "offset" if r["action"] == "alt_geometry_segment" else "nadir"
            per_tile = r["benefit"] / len(r["tiles"])
            _, _, order = self.site.run_track(r["line"], tuple(r["tiles"]), geom, ctx["xy"])
            # A run that does not fit the budget is shortened from its far end until it does.
            for m in range(len(order), 0, -1):
                tiles = tuple(sorted(order[:m]))
                cost = self.site.run_cost_m(r["line"], tiles, geom, ctx["xy"])
                _, exit_xy, _ = self.site.run_track(r["line"], tiles, geom, ctx["xy"])
                base = self.site.base_remaining_m(ctx["next_line"], exit_xy)
                end = self.site.base_end_xy(exit_xy, ctx["next_line"])
                extra = cost + base + math.dist(end, (0.0, 0.0))
                if ctx["energy_remaining_m"] - extra >= self.reserve_m:
                    r["affordable"] = True
                    break
            else:
                r["affordable"] = False
                tiles, cost = tuple(r["tiles"]), self.site.run_cost_m(r["line"], tuple(r["tiles"]), geom, ctx["xy"])
            r["full_tiles"], r["tiles"], r["cost_m"] = list(r["tiles"]), list(tiles), cost
            r["benefit"] = per_tile * len(tiles)
            # Marginal cost: what this run adds on top of simply carrying on with the plan.
            now = self.site.base_remaining_m(ctx["next_line"], ctx["xy"])
            end0 = self.site.base_end_xy(ctx["xy"], ctx["next_line"])
            r["marginal_m"] = max(1.0, (extra if r["affordable"] else cost) - now - math.dist(end0, (0.0, 0.0))) \
                if r["affordable"] else cost
            r["hypothesis"] = max(set(r["hyps"]), key=r["hyps"].count)
            r["score"] = r["benefit"] / max(1.0, r["marginal_m"]) * 1000.0
        return out

    def request_for(self, run: dict, ctx: dict) -> ObservationRequest:
        self._n += 1
        hyp = run["hypothesis"]
        support = []
        for i in run["tiles"]:
            e = self.book[(run["line"], i)]
            if e.obs:
                support.append(e.obs[-1]["oq"].observation_id)
        alts = ["defer_region", "continue_plan"]
        if run["action"] == "repeat_segment" and self.mode == "recov":
            alts.insert(0, "alt_geometry_segment")
        basis = ("recovery rate for this hypothesis measured on development seeds of the simulation "
                 f"({self.p['id']}); not a field measurement" if self.mode == "recov"
                 else "no recoverability model in this mode: a flat prior from the protocol")
        return ObservationRequest(
            request_id=f"req-{self._n:03d}", t_s=ctx["t_s"], action=run["action"],
            requested_measurement="surface elevation meeting the tile accuracy requirement",
            scientific_reason=f"{len(run['tiles'])} tile(s) on line {run['line']}: {HYPOTHESES[hyp]}",
            hypothesis=hyp, line=run["line"], tiles=tuple(run["tiles"]),
            expected_benefit_tiles=round(run["benefit"], 3), benefit_basis=basis,
            resource_estimate_m=round(run["cost_m"], 1), expires_t_s=ctx["t_s"] + self.lim["request_expiry_s"],
            alternatives=tuple(alts), supporting_observations=tuple(support))

    def simple_request(self, action: str, ctx: dict, reason: str, hypothesis: str = "n/a",
                       line: int | None = None, tiles: tuple[int, ...] = ()) -> ObservationRequest:
        self._n += 1
        return ObservationRequest(
            request_id=f"req-{self._n:03d}", t_s=ctx["t_s"], action=action,
            requested_measurement="n/a" if action != "instrument_recovery" else "valid instrument timing",
            scientific_reason=reason, hypothesis=hypothesis, line=line, tiles=tiles,
            expected_benefit_tiles=0.0, benefit_basis="not a collection action",
            resource_estimate_m=0.0, expires_t_s=ctx["t_s"] + self.lim["request_expiry_s"],
            alternatives=("continue_plan",), supporting_observations=())

    def executed(self, run_line: int, tiles, action: str) -> None:
        for i in tiles:
            e = self.book[(run_line, i)]
            e.followups += 1
            if action == "alt_geometry_segment":
                e.alt_tried = True
