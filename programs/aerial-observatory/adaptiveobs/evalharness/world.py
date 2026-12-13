# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 SWORT LLC
"""The simulated world: terrain truth, instrument physics, vehicle, events.

SIMULATION. The flight and energy models are deliberate approximations:
the vehicle flies straight segments at constant speed, energy is flight
distance, and a navigation error does not bend the flown path. It displaces
where each range sample is believed to have landed, which on sloping ground
becomes an elevation error (slope times horizontal error).

The world implements the two ports the operational side is allowed to use
(``VehiclePort`` and ``InstrumentPort``). Everything else here is truth and is
read only by ``evaluate``.
"""

from __future__ import annotations

import math

import numpy as np

from ..site import Site
from .replay import NavReplay, default_archive

HOME = (0.0, 0.0)


class World:
    instrument_id = "sim-ranging-profiler-1"
    provenance = "simulation"

    def __init__(self, protocol: dict, scenario: dict):
        self.p, self.sc = protocol, scenario
        self.site = Site.from_protocol(protocol)
        self.a = protocol["assumptions"]
        self.seed = scenario["seed"]
        self.fam_no = int(scenario["family"][1:]) + (100 if scenario["family"].startswith("R") else 0)
        s = self.site
        rng = np.random.default_rng([self.seed, 7])
        n = s.lines * s.tiles
        self.slope = rng.normal(0.0, self.a["slope_sigma"], size=(s.lines, s.tiles, 2))
        self.z0 = rng.normal(100.0, 5.0, size=(s.lines, s.tiles))
        k = s.samples_side
        self.rough = rng.normal(0.0, self.a["roughness_m"], size=(s.lines, s.tiles, k * k))
        for (l, i) in scenario["rough"]:
            self.rough[l, i] = rng.normal(0.0, self.a["rough_tile_m"], size=k * k)
        self.geom = {tuple(c) for c in scenario["geom"]}
        self.persistent = {tuple(c) for c in scenario["persistent"]}
        self.changed = {tuple(c) for c in scenario["changed"]}
        self.ev = scenario["events"]
        self.replay = None
        if "nav_replay" in self.ev:
            r = self.ev["nav_replay"]
            arch = default_archive()
            if arch is None:
                raise FileNotFoundError("recorded flights (results/standard-v1/.../records.tar.gz) not found")
            self.replay = NavReplay(arch, r["scenario"], r["flight"], r["t_ep"])
        self.nav_source = self.replay.source if self.replay else "synthetic estimator model"
        self.nav_provenance = "replay" if self.replay else "simulation"
        self.budget_m = s.base_total_m() * (1 + protocol["budget"]["surplus_fraction"])
        # vehicle
        self.t, self.xy, self.used = 0.0, HOME, 0.0
        self.ended, self.ended_by, self.mode = False, None, "AUTO"
        self._fix_lost_since = None
        # instrument
        self._timing_fault_cleared = False
        self._resync_until = -1.0
        self._resync_attempts = 0
        self._frame_no = 0
        self._pass = {}
        # truth-side records
        self.pass_truth: dict[str, dict] = {}
        self.flown: list[dict] = []

    # ---- truth -----------------------------------------------------------
    def nav_true(self, t: float) -> tuple[float, float]:
        if self.replay:
            return self.replay.true_error(t)
        base = self.a["nominal_nav_error_m"]
        ex, ey = base * math.cos(0.01 * t), base * math.sin(0.013 * t)
        nv = self.ev.get("nav")
        if nv and nv["reported"] != "alarm_only":
            ramp = self.a["nav_ramp_s"]
            if nv["t0"] <= t <= nv["t1"] + ramp:
                up = min(1.0, (t - nv["t0"]) / ramp)
                down = 1.0 if t <= nv["t1"] else max(0.0, 1.0 - (t - nv["t1"]) / ramp)
                m = nv["peak_m"] * up * down
                ex, ey = ex + m * math.cos(nv["bearing"]), ey + m * math.sin(nv["bearing"])
            loss = nv.get("loss")
            if loss and loss["t0"] <= t <= loss["t1"]:
                m = self.a["dead_reckoning_drift_m_s"] * (t - loss["t0"])
                ex, ey = ex + m * math.cos(nv["bearing"]), ey + m * math.sin(nv["bearing"])
        return ex, ey

    def _fix_lost(self, t: float) -> bool:
        if self.replay:
            return False
        loss = (self.ev.get("nav") or {}).get("loss")
        return bool(loss and loss["t0"] <= t <= loss["t1"])

    def control_points(self) -> dict:
        """Surveyed elevations for the protocol's control tiles (protocol version 2).

        This is the one deliberate disclosure from the truth side to the
        operational side: it stands for ground control surveyed before the
        flight, so it carries its own survey error and covers only the listed
        tiles. It says nothing about any measurement the instrument makes.
        """
        c = self.p.get("control")
        if not c:
            return {}
        rng = np.random.default_rng([self.seed, 31])
        return {tuple(t): {"elevation_m": float(self.z0[t[0], t[1]] + rng.normal(0.0, c["survey_sigma_m"])),
                           "sigma_m": c["survey_sigma_m"]} for t in c["tiles"]}

    # ---- VehiclePort -----------------------------------------------------
    def state(self) -> dict:
        return {"t_s": self.t, "xy": self.xy, "energy_remaining_m": self.budget_m - self.used,
                "age_s": 0.1, "ended": self.ended, "ended_by": self.ended_by, "mode": self.mode}

    def nav_report(self) -> dict | None:
        t = self.t
        if self.replay:
            return self.replay.reported(t)
        rep = {"age_s": 0.2, "h_sigma_m": 0.4, "ekf_pos_horiz_variance": None, "fix_type": 3, "num_sv": 12}
        nv = self.ev.get("nav")
        if nv:
            lag = self.a["nav_report_lag_s"]
            if nv["reported"] == "tracks":
                ex, ey = self.nav_true(max(0.0, t - lag))
                rep["h_sigma_m"] = 0.4 + nv["report_gain"] * max(0.0, math.hypot(ex, ey) - self.a["nominal_nav_error_m"])
            elif nv["reported"] == "alarm_only" and nv["t0"] <= t <= nv["t1"]:
                rep["h_sigma_m"] = nv["alarm_sigma_m"]
            if self._fix_lost(t):
                rep.update(fix_type=1, num_sv=3, h_sigma_m=50.0)
        return rep

    def link_up(self) -> bool:
        c = self.ev.get("comms")
        return not (c and c["t0"] <= self.t <= c["t1"])

    def _advance(self, dist: float) -> None:
        self.used += dist
        self.t += dist / self.site.speed_m_s

    def _fc(self) -> None:
        """The flight controller's own existing contingency behaviour."""
        if self.ended:
            return
        if self.replay:
            te = self.replay.fc_ended_at()
            if te is not None and self.t >= te:
                self.ended, self.ended_by = True, "flight_controller_failsafe (recorded mode change)"
                self.mode = self.replay.mode_after
            return
        if self._fix_lost(self.t):
            self._fix_lost_since = self.t if self._fix_lost_since is None else self._fix_lost_since
            if self.t - self._fix_lost_since >= self.a["fc_failsafe_after_fix_loss_s"]:
                self.ended, self.ended_by, self.mode = True, "flight_controller_failsafe (modelled)", "LAND"
        else:
            self._fix_lost_since = None

    def goto(self, xy) -> None:
        self._advance(math.dist(self.xy, xy))
        self.xy = tuple(xy)
        self._fc()

    def loiter(self, seconds: float) -> None:
        self.used += seconds * self.site.speed_m_s
        self.t += seconds
        self._fc()

    def request_contingency(self, kind: str) -> bool:
        if kind != "return":
            return False
        self.ended, self.ended_by, self.mode = True, "requested_contingency (return)", "RTL"
        return True

    def return_home(self) -> None:
        self._advance(math.dist(self.xy, HOME))
        self.xy = HOME

    # ---- InstrumentPort --------------------------------------------------
    def _timing_valid(self, t: float) -> bool:
        tf, out = self.ev.get("timing_fault"), self.ev.get("outage")
        if tf and t >= tf["t0"] and not self._timing_fault_cleared:
            return False
        if out and out["t1"] <= t < out["t1"] + self.a["resync_after_restart_s"]:
            return False
        return True

    def housekeeping(self) -> dict:
        t = self.t
        return {"timing_valid": self._timing_valid(t) and t >= self._resync_until,
                "fault": None if self._timing_valid(t) else "time synchronisation lost",
                "resyncing": t < self._resync_until, "dropped": False}

    def resync(self) -> None:
        self._resync_attempts += 1
        self._resync_until = self.t + self.a["resync_duration_s"]
        ok = np.random.default_rng([self.seed, self.fam_no, 99, self._resync_attempts]).random() < self.a["resync_success_p"]
        tf = self.ev.get("timing_fault")
        if ok and tf and self.t >= tf["t0"]:
            self._timing_fault_cleared = True

    # ---- flying a tile -----------------------------------------------------
    def fly_tile(self, line: int, idx: int, geometry: str) -> dict | None:
        s = self.site
        (x0, y0, x1, y1) = s.footprint(line, idx)
        y = self.xy[1] if geometry == "offset" else s.line_y(line)
        a, b = (x0, y), (x1, y)
        if math.dist(self.xy, b) < math.dist(self.xy, a):
            a, b = b, a
        self._advance(math.dist(self.xy, a) + s.tile_len_m / 2)
        t = self.t
        self._advance(s.tile_len_m / 2)
        self.xy = b
        self._fc()
        ex, ey = self.nav_true(t)
        herr = math.hypot(ex, ey)
        self.flown.append({"t": t, "line": line, "idx": idx, "true_h_error_m": herr})
        out = self.ev.get("outage")
        if (out and out["t0"] <= t < out["t1"]) or t < self._resync_until:
            return None                                   # payload down or resynchronising: nothing recorded
        k = self._pass.get((line, idx), 0)
        self._pass[(line, idx)] = k + 1
        rng = np.random.default_rng([self.seed, self.fam_no, line, idx, k])
        side = s.samples_side
        gx = np.linspace(x0, x1, side + 2)[1:-1]
        gy = np.linspace(y0, y1, side + 2)[1:-1]
        X, Y = (m.ravel() for m in np.meshgrid(gx, gy))
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        g = self.slope[line, idx]
        z_true = self.z0[line, idx] + g[0] * (X - cx) + g[1] * (Y - cy) + self.rough[line, idx]
        sigma = self.a["range_noise_m"] * (self.a["offset_noise_factor"] if geometry == "offset" else 1.0)
        rf = self.a["offset_return_fraction"] if geometry == "offset" else self.a["nominal_return_fraction"]
        if (line, idx) in self.persistent:
            rf = self.a["obstructed_return_fraction"]
        elif (line, idx) in self.geom and geometry == "nadir":
            rf = self.a["obstructed_return_fraction"]
        sn = self.ev.get("sensor_noise")
        if sn and sn["t0"] <= t <= sn["t1"]:
            sigma *= sn["mult"]
            rf *= sn["rf"]
        err = rng.normal(0.0, sigma, size=X.size)
        err += -(g[0] * ex + g[1] * ey) + self.a["vertical_nav_factor"] * herr * (1 if k % 2 == 0 else -1)
        err += self.ev.get("range_bias_m", 0.0)
        if not self._timing_valid(t):
            direction = 1.0 if b[0] > a[0] else -1.0
            err += -g[0] * direction * s.speed_m_s * self.a["timing_error_s"]
        valid = rng.random(X.size) < rf
        z = np.where(valid, z_true + err, np.nan)
        self._frame_no += 1
        req = self.p["requirement"]
        vf = float(valid.mean())
        bias = float(err[valid].mean()) if valid.any() else float("nan")
        rmse = float(np.sqrt((err[valid] ** 2).mean())) if valid.any() else float("nan")
        meets = bool(vf >= req["min_valid_fraction"] and abs(bias) <= req["max_abs_bias_m"]
                     and rmse <= req["max_rmse_m"])
        self.pass_truth[f"obs-{self._frame_no:04d}"] = {
            "tile": (line, idx), "t": t, "geometry": geometry, "valid_fraction": vf, "bias_m": bias,
            "rmse_m": rmse, "meets_requirement": meets, "true_h_error_m": herr}
        return {"t_s": t, "line": line, "idx": idx, "geometry": geometry,
                "x": X.tolist(), "y": Y.tolist(), "z": z.tolist(),
                "calibration_ref": "simulated-instrument/factory"}
