# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 SWORT LLC
"""Independent constraint checker.

It shares no state with the planner. It receives a request and its own view of
the vehicle, recomputes every quantity it relies on, and rejects anything it
cannot positively show to be inside the configured limits. Missing or stale
inputs are a reason to reject, never a reason to assume.

The limits are configuration, not universal safe values. The energy model is
flight distance, an approximation for a software-only demonstrator.
"""

from __future__ import annotations

import math
from typing import Callable

from . import navquality
from .schemas import FLIGHT_ACTIONS, ConstraintDecision, NavigationQuality, ObservationRequest
from .site import Site

CHECKER_VERSION = "adaptobs.constraints/1"


class ConstraintChecker:
    def __init__(self, site: Site, limits: dict, nav_requirement: dict, reserve_m: float,
                 supported_actions: tuple[str, ...], nav_gate: bool,
                 approval: Callable[[ObservationRequest], str]):
        self.site, self.limits, self.nav_req = site, limits, nav_requirement
        self.reserve_m, self.supported, self.nav_gate, self._approval = reserve_m, supported_actions, nav_gate, approval

    def evaluate(self, req: ObservationRequest, *, t_s: float, vehicle: dict | None,
                 nav: NavigationQuality | None, attempts: dict, recovery_attempts: int,
                 preauthorized_used: int) -> ConstraintDecision:
        reasons, evaluated, missing, inputs = [], [], [], [("checker", CHECKER_VERSION)]
        lim = self.limits

        evaluated.append("action_supported")
        if req.action not in self.supported:
            reasons.append(f"action '{req.action}' is not in this aircraft's supported set")

        evaluated.append("request_not_expired")
        if t_s > req.expires_t_s:
            reasons.append(f"request expired at {req.expires_t_s:.0f} s; now {t_s:.0f} s")

        if req.action == "instrument_recovery":
            evaluated.append("max_recovery_attempts")
            inputs.append(("recovery_attempts", str(recovery_attempts)))
            if recovery_attempts >= lim["max_recovery_attempts"]:
                reasons.append(f"recovery attempts {recovery_attempts} already at the limit {lim['max_recovery_attempts']}")

        if req.action in ("repeat_segment", "alt_geometry_segment"):
            geometry = "offset" if req.action == "alt_geometry_segment" else "nadir"
            evaluated.append("max_attempts_per_tile")
            over = [i for i in req.tiles if attempts.get((req.line, i), 0) >= lim["max_followups_per_tile"]]
            if over:
                reasons.append(f"tiles {over} on line {req.line} already had {lim['max_followups_per_tile']} follow-ups")
            evaluated.append("max_segment_length")
            if len(req.tiles) > lim["max_segment_tiles"]:
                reasons.append(f"segment of {len(req.tiles)} tiles exceeds the bound {lim['max_segment_tiles']}")

            evaluated.append("vehicle_state_fresh")
            if vehicle is None or vehicle.get("age_s") is None:
                missing.append("vehicle state")
            elif vehicle["age_s"] > lim["max_vehicle_state_age_s"]:
                reasons.append(f"vehicle state is {vehicle['age_s']:.1f} s old; limit {lim['max_vehicle_state_age_s']} s")

            if vehicle is not None and vehicle.get("xy") is not None:
                a, b, _ = self.site.run_track(req.line, req.tiles, geometry, tuple(vehicle["xy"]))
                evaluated.append("mission_boundary")
                x0, y0, x1, y1 = self.site.boundary()
                for p in (a, b):
                    if not (x0 <= p[0] <= x1 and y0 <= p[1] <= y1):
                        reasons.append(f"track point ({p[0]:.0f}, {p[1]:.0f}) is outside the mission boundary")
                        break
                evaluated.append("energy_and_return_reserve")
                rem = vehicle.get("energy_remaining_m")
                if rem is None:
                    missing.append("remaining-energy estimate")
                else:
                    need = math.dist(tuple(vehicle["xy"]), a) + math.dist(a, b) + math.dist(b, (0.0, 0.0))
                    inputs += [("energy_remaining_m", f"{rem:.0f}"), ("needed_incl_return_m", f"{need:.0f}"),
                               ("reserve_m", f"{self.reserve_m:.0f}")]
                    if rem - need < self.reserve_m:
                        reasons.append(f"after this segment and the return, {rem - need:.0f} m would remain; "
                                       f"the reserve is {self.reserve_m:.0f} m")
            else:
                missing.append("vehicle position")

            if self.nav_gate:
                evaluated.append("navigation_quality_requirement")
                ok, why = navquality.meets(nav, self.nav_req)
                inputs.append(("nav_source", "none" if nav is None else nav.source))
                if nav is None:
                    missing.append("navigation-quality record")
                elif not ok:
                    reasons += ["navigation quality: " + w for w in why]

        need_approval = (req.action in lim["approval_required_actions"]
                         or (req.action == "repeat_segment" and preauthorized_used >= lim["preauthorized_repeats"]))
        approval = "not_required"
        if missing:
            reasons += [f"missing information: {m}" for m in missing]
        if need_approval:
            evaluated.append("operator_approval")
            approval = "not_requested" if reasons else self._approval(req)
            if not reasons and approval != "granted":
                reasons.append("operator approval is required and the operator could not be reached")
        accepted = not reasons
        if accepted:
            reasons = ["all evaluated constraints satisfied"]
        return ConstraintDecision(
            request_id=req.request_id, t_s=t_s, accepted=accepted, reasons=tuple(reasons),
            constraints_evaluated=tuple(evaluated), inputs=tuple(inputs),
            missing_information=tuple(missing), approval_required=need_approval, approval=approval,
            checker_version=CHECKER_VERSION)


assert set(FLIGHT_ACTIONS) >= {"repeat_segment", "alt_geometry_segment"}
