# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 SWORT LLC
"""Mission coordinator: observe, assess, hypothesise, request, check, collect, verify.

The coordinator glues the pod, the navigation-quality adapter, the planner and
the independent constraint checker. It talks to the aircraft only through
``VehiclePort``: it can ask for the next tile of the plan, for an accepted
bounded segment, for a loiter, or for a contingency the flight controller
already supports. It cannot command attitude, altitude or an arbitrary path,
and every flight-affecting request passes the checker first.

A request is not an execution. Both are logged, separately, with the decision
in between.
"""

from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Protocol

from . import navquality
from .constraints import ConstraintChecker
from .planner import Planner
from .pod import Pod
from .schemas import ACTIONS
from .site import Site


@dataclass(frozen=True)
class Config:
    key: str
    label: str
    mode: str            # fixed | naive | recov
    nav_accept: bool     # reported navigation quality joins the onboard checks; contingency requests enabled
    nav_gate: bool       # the checker enforces the navigation-quality requirement on follow-up flight
    nav_slope_aware: bool = False   # navigation accuracy is propagated through the fitted slope per tile
    contingency: str = "eager"      # eager: on severe reported quality; corroborated: only when the source is invalid
    control: bool = False           # compare control tiles of surveyed elevation with what was measured


CONFIGS = {
    "A": Config("A", "Fixed survey plan", "fixed", False, False),
    "B": Config("B", "Flight-resilience awareness alone", "fixed", True, False),
    "C": Config("C", "Adaptive observation alone", "recov", False, False),
    "D": Config("D", "Integrated flight-aware adaptive observation", "recov", True, True, True),
    "E": Config("E", "Ablation: simple repeat-pass rule", "naive", False, False),
    "F": Config("F", "Ablation: navigation coupling with the simple repeat rule", "naive", True, True),
    "G": Config("G", "Ablation: adaptive observation with only the checker's navigation gate", "recov", False, True),
    "H": Config("H", "Ablation: integrated, without slope-aware use of navigation accuracy", "recov", True, True),
    # Protocol version 2 additions. A to H are unchanged.
    "I": Config("I", "Integrated, return requested only when the navigation source is invalid",
                "recov", True, True, True, contingency="corroborated"),
    "J": Config("J", "Integrated, corroborated return, with ground-control check",
                "recov", True, True, True, contingency="corroborated", control=True),
    "K": Config("K", "Adaptive observation alone, with ground-control check",
                "recov", False, False, control=True),
}


class VehiclePort(Protocol):
    def state(self) -> dict: ...                       # t_s, xy, energy_remaining_m, age_s, ended, mode
    def nav_report(self) -> dict | None: ...
    def link_up(self) -> bool: ...
    def fly_tile(self, line: int, idx: int, geometry: str) -> dict | None: ...
    def goto(self, xy: tuple[float, float]) -> None: ...
    def loiter(self, seconds: float) -> None: ...
    def request_contingency(self, kind: str) -> bool: ...
    def return_home(self) -> None: ...


class Coordinator:
    def __init__(self, cfg: Config, protocol: dict, vehicle: VehiclePort, pod: Pod,
                 nav_source: str, nav_provenance: str, control: dict | None = None):
        self.cfg, self.p, self.v, self.pod = cfg, protocol, vehicle, pod
        self.site = Site.from_protocol(protocol)
        self.budget_m = self.site.base_total_m() * (1 + protocol["budget"]["surplus_fraction"])
        self.reserve_m = self.budget_m * protocol["budget"]["reserve_fraction"]
        self.planner = Planner(self.site, protocol, cfg.mode, cfg.nav_accept, self.reserve_m, cfg.nav_slope_aware,
                               control=control if cfg.control else None)
        self.checker = ConstraintChecker(
            self.site, protocol["limits"], protocol["nav_requirement"], self.reserve_m,
            tuple(protocol["aircraft"]["supported_actions"]), cfg.nav_gate, self._approve)
        self.nav_source, self.nav_prov = nav_source, nav_provenance
        self.log: list[dict] = []
        self.nav = None
        self._nav_bad_since = None
        self._fault_since = None
        self._preauth_used = 0
        self._science_stopped = False
        self._contingency_asked = False
        self._stop_logged = False
        self.latency_ms: list[float] = []
        self.counts = {"followup_segments": 0, "followup_tiles": 0, "requests": 0, "rejected": 0,
                       "recovery_requests": 0, "operator_resets": 0, "loiters": 0, "deferrals": 0}
        self._deferred_seen: set = set()

    # ---- helpers ---------------------------------------------------------
    def _approve(self, req) -> str:
        # SIMULATED operator: grants any request the checker found within limits, if the link is up.
        return "granted" if self.v.link_up() else "unavailable"

    def _ev(self, kind: str, **kw) -> None:
        self.log.append({"t_s": round(self.v.state()["t_s"], 2), "kind": kind, **kw})

    def _ctx(self, next_line: int) -> dict:
        s = self.v.state()
        health = self.pod.health(s["t_s"])
        nav_ok, _ = navquality.meets(self.nav, self.p["nav_requirement"])
        return {"t_s": s["t_s"], "xy": tuple(s["xy"]), "energy_remaining_m": s["energy_remaining_m"],
                "next_line": next_line, "nav_ok": nav_ok, "health_ok": health.usable,
                "noise_ok": self.planner.noise_indicator_ok()}

    def _submit(self, req, ctx) -> bool:
        self.counts["requests"] += 1
        s = self.v.state()
        attempts = {k: e.followups for k, e in self.planner.book.items()}
        dec = self.checker.evaluate(
            req, t_s=s["t_s"], vehicle={"xy": s["xy"], "energy_remaining_m": s["energy_remaining_m"],
                                        "age_s": s["age_s"]},
            nav=self.nav, attempts=attempts, recovery_attempts=self.pod.recovery_attempts,
            preauthorized_used=self._preauth_used)
        self._ev("request", request=req.to_dict())
        self._ev("decision", decision=dec.to_dict())
        if not dec.accepted:
            self.counts["rejected"] += 1
        return dec.accepted

    # ---- collection ------------------------------------------------------
    def _collect(self, line: int, idx: int, geometry: str, base: bool) -> None:
        frame = self.v.fly_tile(line, idx, geometry)
        self.planner.mark_attempted((line, idx))
        s = self.v.state()
        self.nav = navquality.from_report(s["t_s"], self.v.nav_report(), self.nav_source, self.nav_prov)
        health = self.pod.health(s["t_s"])
        tile = {"line": line, "idx": idx, "geometry": geometry, "base": base, "recorded": frame is not None,
                "nav": self.nav.to_dict(), "health": health.to_dict(), "xy": list(s["xy"]),
                "energy_remaining_m": round(s["energy_remaining_m"], 1), "link_up": self.v.link_up()}
        if frame is not None:
            oq, rec = self.pod.process(frame)
            self.planner.ingest(oq, rec, self.nav, health)
            tile["quality"], tile["measurement"] = oq.to_dict(), rec.to_dict()
        st, hyp, oid = self.planner.judge((line, idx))
        tile["onboard_status"], tile["hypothesis"] = st, hyp
        if self.planner.control_checks and self.planner.control_checks[-1].get("_new"):
            chk = self.planner.control_checks[-1]
            chk.pop("_new")
            self._ev("control_check", **chk)
        self._ev("tile", **tile)
        self._urgent(health)

    def _urgent(self, health) -> None:
        s = self.v.state()
        t = s["t_s"]
        # instrument
        if not health.usable and health.recovery_state != "recovering":
            self._fault_since = t if self._fault_since is None else self._fault_since
            if t - self._fault_since < self.p["limits"]["recovery_grace_s"]:
                pass                                   # instruments often resynchronise on their own
            elif self.cfg.mode == "recov":
                ctx = self._ctx(0)
                if self.pod.recovery_attempts < self.p["limits"]["max_recovery_attempts"]:
                    req = self.planner.simple_request(
                        "instrument_recovery", ctx,
                        "instrument reports a fault or invalid timing; another pass would repeat the problem",
                        "instrument_fault_at_acquisition")
                    if self._submit(req, ctx):
                        self.pod.request_recovery()
                        self.counts["recovery_requests"] += 1
                        self._ev("executed", action="instrument_recovery", request_id=req.request_id)
                elif not self._stop_logged:
                    self._stop_logged = True
                    req = self.planner.simple_request(
                        "stop_science_notify", ctx,
                        "instrument still faulted after the allowed recovery attempts; operator notified")
                    self._submit(req, ctx)
                    self._science_stopped = True
                    self._ev("executed", action="stop_science_notify", request_id=req.request_id)
            elif (t - self._fault_since >= self.p["assumptions"]["operator_manual_reset_s"] and self.v.link_up()
                  and self.pod.request_recovery()):
                # Configurations without a recoverability model still have a person watching.
                self.counts["operator_resets"] += 1
                self._ev("operator", action="manual instrument reset (simulated operator)")
        elif health.usable:
            self._fault_since = None
        # navigation
        if self.cfg.nav_accept and not self._contingency_asked:
            trigger = (navquality.source_invalid(self.nav) if self.cfg.contingency == "corroborated"
                       else navquality.severe(self.nav, self.p["nav_requirement"]))
            if trigger:
                self._nav_bad_since = t if self._nav_bad_since is None else self._nav_bad_since
                if t - self._nav_bad_since >= self.p["limits"]["contingency_after_severe_s"]:
                    ctx = self._ctx(0)
                    req = self.planner.simple_request(
                        "request_contingency", ctx,
                        ("the navigation source has reported no valid estimate for "
                         if self.cfg.contingency == "corroborated" else
                         "reported navigation quality has been far outside the requirement for ")
                        + f"{t - self._nav_bad_since:.0f} s; asking the flight controller for its return contingency")
                    self._contingency_asked = True
                    if self._submit(req, ctx):
                        done = self.v.request_contingency("return")
                        self._ev("executed", action="request_contingency", request_id=req.request_id,
                                 flight_controller_accepted=done)
            else:
                self._nav_bad_since = None

    def _ended(self) -> bool:
        return self.v.state()["ended"] or self._science_stopped

    def _try_runs(self, next_line: int, only_line: int | None) -> bool:
        """Propose, check and fly at most one segment. True if one was flown."""
        t0 = time.perf_counter()
        ctx = self._ctx(next_line)
        runs = self.planner.runs(ctx, only_line)
        cands = sorted((r for r in runs if r["ready"] and r["affordable"]), key=lambda r: -r["score"])
        self.latency_ms.append((time.perf_counter() - t0) * 1000.0)
        for r in runs:
            if not (r["ready"] and r["affordable"]):
                key = (r["line"], tuple(r["full_tiles"]), r["ready"], r["affordable"])
                if key not in self._deferred_seen:
                    self._deferred_seen.add(key)
                    self.counts["deferrals"] += 1
                    why = ("conditions that caused the problem appear to persist" if not r["ready"]
                           else "not affordable within the budget while protecting the base plan and reserve")
                    self._ev("deferred", line=r["line"], tiles=r["full_tiles"], hypothesis=r["hypothesis"], reason=why)
        for r in cands[:3]:
            req = self.planner.request_for(r, ctx)
            if not self._submit(req, ctx):
                continue
            if req.action == "repeat_segment":
                self._preauth_used += 1
            geom = "offset" if req.action == "alt_geometry_segment" else "nadir"
            a, b, order = self.site.run_track(req.line, req.tiles, geom, ctx["xy"])
            self.v.goto(a)
            self._ev("executed", action=req.action, request_id=req.request_id, line=req.line, tiles=list(req.tiles))
            self.planner.executed(req.line, req.tiles, req.action)
            self.counts["followup_segments"] += 1
            for i in order:
                if self._ended():
                    break
                self._collect(req.line, i, geom, base=False)
                self.counts["followup_tiles"] += 1
            return True
        return False

    # ---- the mission -------------------------------------------------------
    def run(self) -> dict:
        site = self.site
        for line in range(site.lines):
            if self._ended():
                break
            order = site.base_order(line)
            x0 = 0.0 if site.base_direction(line) == 1 else site.tiles * site.tile_len_m
            self.v.goto((x0, site.line_y(line)))
            for idx in order:
                if self._ended():
                    break
                self._collect(line, idx, "nadir", base=True)
            if self.cfg.mode != "fixed" and not self._ended():
                for _ in range(4):
                    if not self._try_runs(line + 1, None) or self._ended():
                        break
        base_done = not self._ended()
        if self.cfg.mode != "fixed":
            loiters = 0
            for _ in range(40):
                if self._ended():
                    break
                if self._try_runs(site.lines, None):
                    continue
                ctx = self._ctx(site.lines)
                waiting = [r for r in self.planner.runs(ctx) if not r["ready"]]
                s = self.v.state()
                hold = self.p["limits"]["loiter_s"]
                can = (s["energy_remaining_m"] - hold * site.speed_m_s
                       - (s["xy"][0] ** 2 + s["xy"][1] ** 2) ** 0.5 >= self.reserve_m)
                if waiting and loiters < self.p["limits"]["max_loiters"] and can:
                    loiters += 1
                    self.counts["loiters"] += 1
                    self.v.loiter(hold)
                    self._ev("executed", action="loiter", seconds=hold,
                             reason="waiting for conditions to change before spending on a repeat")
                    s = self.v.state()
                    self.nav = navquality.from_report(s["t_s"], self.v.nav_report(), self.nav_source, self.nav_prov)
                    self._urgent(self.pod.health(s["t_s"]))
                    continue
                break
        self.v.return_home()
        self._ev("landed")
        s = self.v.state()
        summ = self.planner.summary()
        return {"config": self.cfg.key, "label": self.cfg.label, "base_plan_completed": base_done,
                "ended_by": s.get("ended_by"), "counts": self.counts,
                "energy_used_m": round(self.budget_m - s["energy_remaining_m"], 1),
                "budget_m": round(self.budget_m, 1), "reserve_m": round(self.reserve_m, 1),
                "mission_time_s": round(s["t_s"], 1),
                "planner_latency_ms_max": round(max(self.latency_ms), 3) if self.latency_ms else None,
                "tiles": {f"{k[0]},{k[1]}": v for k, v in summ.items()},
                "recorder_frames": len(self.pod.recorder), "log": self.log}


assert "continue_plan" in ACTIONS
