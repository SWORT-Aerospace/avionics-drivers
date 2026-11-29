# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 SWORT LLC
"""A scripted MAVLink peer that speaks the subset of ArduPilot SITL's
protocol the harness uses.

THIS IS A PROTOCOL TEST DOUBLE, NOT A SIMULATOR. It exists so the harness's
live loop (connect, parameter table, writes with readback, mode change, arm,
takeoff, velocity commands, stream decoding, fault parameter changes reaching
the receiver stream) can be tested on any machine. Its "estimator" is a
deliberately crude first-order filter with an innovation gate. Nothing it
produces is evidence about ArduPilot or about any detector, and records it
produces say so (``autopilot.binary = "test-double"``).
"""

from __future__ import annotations

import math
import random
import threading
import time

from pymavlink import mavutil

M_PER_DEG = 0.011131884502145034 * 1e7
GUIDED = 4

T_INT8 = mavutil.mavlink.MAV_PARAM_TYPE_INT8
T_REAL32 = mavutil.mavlink.MAV_PARAM_TYPE_REAL32

COMMON = {"FS_THR_ENABLE": (1.0, T_INT8), "FS_GCS_ENABLE": (0.0, T_INT8),
          "FS_EKF_THRESH": (0.8, T_REAL32), "SIM_WIND_SPD": (0.0, T_REAL32),
          "SIM_WIND_DIR": (0.0, T_REAL32)}
CURRENT = {"SIM_GPS1_ENABLE": (1.0, T_INT8), "SIM_GPS1_GLTCH_X": (0.0, T_REAL32),
           "SIM_GPS1_GLTCH_Y": (0.0, T_REAL32), "SIM_GPS1_GLTCH_Z": (0.0, T_REAL32),
           "SIM_GPS1_BYTELOS": (0.0, T_REAL32), "SIM_GPS1_NUMSATS": (10.0, T_INT8),
           "SIM_GPS1_JAM": (0.0, T_INT8)}
LEGACY = {"SIM_GPS_DISABLE": (0.0, T_INT8), "SIM_GPS_GLITCH_X": (0.0, T_REAL32),
          "SIM_GPS_GLITCH_Y": (0.0, T_REAL32), "SIM_GPS_GLITCH_Z": (0.0, T_REAL32),
          "SIM_GPS_BYTELOSS": (0.0, T_REAL32), "SIM_GPS_NUMSATS": (10.0, T_INT8)}


class FakeAutopilot(threading.Thread):
    def __init__(self, port: int, family: str = "current", speedup: float = 40.0,
                 home=(-35.363261, 149.165230, 584.0), seed: int = 1):
        super().__init__(daemon=True)
        self.conn = mavutil.mavlink_connection(f"tcpin:127.0.0.1:{port}", source_system=1,
                                               source_component=1)
        self.family = family
        self.params = dict(COMMON)
        self.params.update(CURRENT if family == "current" else LEGACY)
        self.speedup = speedup
        self.home = home
        self.rng = random.Random(seed)
        self.stop_flag = threading.Event()
        self.t_ms = 0
        self.armed = False
        self.mode = 0
        self.n = self.e = self.alt = 0.0
        self.vn = self.ve = 0.0
        self.target_alt = 0.0
        self.est_n = self.est_e = 0.0
        self.raw = None  # (n, e) of the last raw fix, or None
        self.variance = 0.0
        self.param_sets: list[tuple[str, float]] = []

    # -- parameters --------------------------------------------------------------
    def p(self, name: str) -> float:
        return self.params[name][0]

    def gps_enabled(self) -> bool:
        return self.p("SIM_GPS1_ENABLE") >= 0.5 if self.family == "current" else self.p("SIM_GPS_DISABLE") < 0.5

    def _gp(self, suffix_current: str, suffix_legacy: str) -> float:
        return self.p(suffix_current if self.family == "current" else suffix_legacy)

    def send_param(self, name: str, index: int) -> None:
        v, t = self.params[name]
        self.conn.mav.param_value_send(name.encode(), float(v), t, len(self.params), index)

    # -- message handling ----------------------------------------------------------
    def handle(self, msg) -> None:
        mt = msg.get_type()
        if mt == "PARAM_REQUEST_LIST":
            for i, name in enumerate(self.params):
                self.send_param(name, i)
        elif mt == "PARAM_SET":
            name = msg.param_id if isinstance(msg.param_id, str) else msg.param_id.decode()
            name = name.rstrip("\x00")
            if name in self.params:
                v, t = self.params[name]
                val = float(round(msg.param_value)) if t == T_INT8 else float(msg.param_value)
                self.params[name] = (val, t)
                self.param_sets.append((name, val))
                self.send_param(name, list(self.params).index(name))
        elif mt == "SET_MODE":
            if msg.custom_mode != GUIDED or self.raw is not None:
                self.mode = int(msg.custom_mode)
        elif mt == "COMMAND_LONG":
            if msg.command == mavutil.mavlink.MAV_CMD_COMPONENT_ARM_DISARM:
                if msg.param1 >= 0.5 and self.mode == GUIDED and self.raw is not None:
                    self.armed = True
                elif msg.param1 < 0.5:
                    self.armed = False
            elif msg.command == mavutil.mavlink.MAV_CMD_NAV_TAKEOFF and self.armed:
                self.target_alt = float(msg.param7)
        elif mt == "SET_POSITION_TARGET_LOCAL_NED":
            if self.armed and self.alt > 1.0:
                self.vn, self.ve = float(msg.vx), float(msg.vy)

    # -- the loop ----------------------------------------------------------------
    def run(self) -> None:
        dt_ms = 20
        while not self.stop_flag.is_set():
            while True:
                msg = self.conn.recv_match(blocking=False)
                if msg is None:
                    break
                self.handle(msg)
            if self.conn.port is None:  # no client yet
                time.sleep(0.01)
                continue
            self.t_ms += dt_ms
            self.physics(dt_ms / 1000.0)
            self.emit()
            time.sleep(dt_ms / 1000.0 / self.speedup)

    def physics(self, dt: float) -> None:
        climb = max(-2.5, min(2.5, self.target_alt - self.alt))
        self.alt = max(0.0, self.alt + climb * dt)
        self.n += self.vn * dt
        self.e += self.ve * dt
        # crude estimator: dead-reckon on true velocity, pull toward raw if the
        # innovation is small, reject it if large.
        self.est_n += self.vn * dt
        self.est_e += self.ve * dt
        if self.raw is not None:
            dn, de = self.raw[0] - self.est_n, self.raw[1] - self.est_e
            innov = math.hypot(dn, de)
            if innov < 30.0:
                self.est_n += 0.05 * dn
                self.est_e += 0.05 * de
            self.variance = min(2.0, innov / 25.0)
        else:
            self.variance = min(1.0, self.variance + 0.05 * dt)

    def latlon(self, n: float, e: float) -> tuple[int, int]:
        lat = self.home[0] + n / M_PER_DEG
        lon = self.home[1] + e / (M_PER_DEG * math.cos(math.radians(self.home[0])))
        return int(round(lat * 1e7)), int(round(lon * 1e7))

    def every(self, hz: float) -> bool:
        return self.t_ms % int(1000 / hz) == 0

    def emit(self) -> None:
        mav = self.conn.mav
        if self.every(1):
            base = mavutil.mavlink.MAV_MODE_FLAG_CUSTOM_MODE_ENABLED | (128 if self.armed else 0)
            mav.heartbeat_send(mavutil.mavlink.MAV_TYPE_QUADROTOR,
                               mavutil.mavlink.MAV_AUTOPILOT_ARDUPILOTMEGA, base, self.mode, 4)
        if self.every(5):
            self.emit_gps()
            mav.ekf_status_report_send(0x1FF, 0.1, self.variance, 0.1, 0.1, 0.0)
        if self.every(10):
            lat, lon = self.latlon(self.n, self.e)
            mav.simstate_send(0, 0, 0, 0, 0, 0, 0, 0, 0, lat, lon)
            elat, elon = self.latlon(self.est_n, self.est_e)
            mav.global_position_int_send(self.t_ms, elat, elon, int((self.home[2] + self.alt) * 1000),
                                         int(self.alt * 1000), 0, 0, 0, 0)
        if self.every(25):
            mav.attitude_send(self.t_ms, 0, 0, 0, 0, 0, 0)

    def emit_gps(self) -> None:
        loss = self._gp("SIM_GPS1_BYTELOS", "SIM_GPS_BYTELOSS")
        if self.rng.random() * 100.0 < loss:
            return
        sats = int(self._gp("SIM_GPS1_NUMSATS", "SIM_GPS_NUMSATS"))
        jam = self.family == "current" and self.p("SIM_GPS1_JAM") >= 0.5
        if not self.gps_enabled() or (jam and self.rng.random() < 0.5):
            self.raw = None
            self.conn.mav.gps_raw_int_send(self.t_ms * 1000, 1, 0, 0, 0, 9999, 9999, 0, 0, 0)
            return
        gx = self._gp("SIM_GPS1_GLTCH_X", "SIM_GPS_GLITCH_X") * M_PER_DEG
        gy = self._gp("SIM_GPS1_GLTCH_Y", "SIM_GPS_GLITCH_Y") * M_PER_DEG * math.cos(math.radians(self.home[0]))
        walk = (self.rng.uniform(-100, 100), self.rng.uniform(-100, 100)) if jam else (0.0, 0.0)
        rn, re = self.n + gx + walk[0], self.e + gy + walk[1]
        self.raw = (rn, re)
        lat, lon = self.latlon(rn, re)
        self.conn.mav.gps_raw_int_send(self.t_ms * 1000, 3 if sats >= 4 else 1, lat, lon,
                                       int((self.home[2] + self.alt) * 1000), 80, 120, 0, 0, sats)

    def stop(self) -> None:
        self.stop_flag.set()
        self.join(timeout=5)
        self.conn.close()
