# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 SWORT LLC
"""Score one finished mission against simulator truth.

The primary outcome is the area the system ACCEPTED that also meets the
measurement requirement against truth. A tile the system accepted that does
not meet the requirement is an incorrect acceptance and counts against the
method, however good its onboard metrics looked.
"""

from __future__ import annotations

from .. import navquality
from ..schemas import NavigationQuality
from .world import World


def score(result: dict, world: World, protocol: dict) -> dict:
    site = world.site
    area = site.tile_area_m2 / 1e4                       # hectares per tile
    truth_by_tile: dict = {}
    for oid, tr in world.pass_truth.items():
        truth_by_tile.setdefault(tr["tile"], {})[oid] = tr
    verified = wrong = unresolved = unobserved = missed_good = 0
    changed_missed = 0
    for key, tinfo in result["tiles"].items():
        tile = tuple(int(v) for v in key.split(","))
        passes = truth_by_tile.get(tile, {})
        ok = False
        if tinfo["status"] == "accepted":
            ok = passes[tinfo["accepted_observation"]]["meets_requirement"]
            verified += ok
            wrong += not ok
        elif tinfo["status"] == "unobserved":
            unobserved += 1
        else:
            unresolved += 1
            missed_good += any(p["meets_requirement"] for p in passes.values())
        if tile in world.changed and not ok:
            changed_missed += 1
    # interventions: follow-up tiles flown although an earlier pass already met the requirement
    unnecessary = follow_bad_nav_s = 0
    seen: dict = {}
    for e in result["log"]:
        if e["kind"] != "tile":
            continue
        tile = (e["line"], e["idx"])
        if not e["base"]:
            if any(p["meets_requirement"] for p in seen.get(tile, [])):
                unnecessary += 1
            nq = NavigationQuality.from_dict(e["nav"])
            if not navquality.meets(nq, protocol["nav_requirement"])[0]:
                follow_bad_nav_s += site.tile_time_s
        if e["recorded"]:
            seen.setdefault(tile, []).append(world.pass_truth[e["quality"]["observation_id"]])
    lim = protocol["requirement"]["true_nav_limit_m"]
    science_bad_nav_s = sum(site.tile_time_s for f in world.flown if f["true_h_error_m"] > lim)
    n = site.lines * site.tiles
    landing_margin = result["budget_m"] - result["energy_used_m"] - result["reserve_m"]
    return {
        "verified_tiles": int(verified), "verified_area_ha": round(verified * area, 2),
        "verified_fraction": round(verified / n, 4),
        "incorrectly_accepted_tiles": int(wrong), "unresolved_tiles": int(unresolved),
        "unobserved_tiles": int(unobserved), "rejected_but_good_tiles": int(missed_good),
        "changed_tiles_total": len(world.changed), "changed_tiles_missed": int(changed_missed),
        "followup_tiles": result["counts"]["followup_tiles"],
        "followup_segments": result["counts"]["followup_segments"],
        "unnecessary_followup_tiles": int(unnecessary),
        "followup_s_outside_nav_requirement": round(follow_bad_nav_s, 1),
        "flight_s_with_true_nav_error_over_limit": round(science_bad_nav_s, 1),
        "reserve_violated": bool(landing_margin < -1e-6),
        "requests": result["counts"]["requests"], "requests_rejected": result["counts"]["rejected"],
        "recovery_requests": result["counts"]["recovery_requests"],
        "operator_resets": result["counts"]["operator_resets"],
        "energy_used_m": result["energy_used_m"], "mission_time_s": result["mission_time_s"],
        "base_plan_completed": bool(result["base_plan_completed"]), "ended_by": result["ended_by"],
        "planner_latency_ms_max": result["planner_latency_ms_max"],
    }
