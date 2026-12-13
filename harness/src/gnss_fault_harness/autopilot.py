# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 SWORT LLC
"""Drive a real ArduPilot autopilot in SITL, inject a fault, record every layer.

What is real: the autopilot, its EKF, its GPS driver, its MAVLink stream.
What is not: the vehicle, the receiver hardware and the RF environment. Every
result is a measurement under ArduPilot's simulated-GPS fault models, and is
labelled as such in the record.

The ArduPilot binary is GPLv3. It is never vendored or redistributed by this
project: the caller builds or fetches it and passes its path.

Design notes
------------
* One thread, one message pump. Parameter writes are fire-and-confirm: the
  write is sent and its PARAM_VALUE readback is matched when it arrives, so
  waiting for a readback never stops the recording.
* Time is the autopilot's simulated clock (``time_boot_ms``), never wall
  time, so results do not depend on host speed or the speedup factor.
* Every message is stamped on arrival with the current simulated time, and
  each layer's age is computed from that stamp. ``GPS_RAW_INT.time_usec`` is
  deliberately not used: in ArduCopter 3.3 it holds the time of the last
  fix, so it freezes exactly when the fault arms remove the fix.
* A tick is emitted on every GLOBAL_POSITION_INT (requested at 10 Hz).
"""

from __future__ import annotations

import hashlib
import math
import shutil
import subprocess
import time
from dataclasses import dataclass, field
from pathlib import Path

from . import __version__
from .campaign import Arm, Campaign, FlightSpec
from .faults import NOMINAL, knobs_at, truth_at
from .params import ParamMap, changed
from .record import FlightWriter, Tick

GUIDED = 4
TAKEOFF_ALT_M = 20.0
TICK_HZ = 10
PARAM_UPDATE_PERIOD_S = 0.2


class AutopilotError(RuntimeError):
    pass


def sha256_file(path: str | Path) -> str:
    h = hashlib.sha256()
    with Path(path).open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


# ---- the SITL process ------------------------------------------------------------

@dataclass
class SitlProcess:
    """Launch an ArduCopter SITL binary.

    ``style="current"`` is the ArduPilot 4.x command line: ``-w`` to wipe
    parameters, ``--model +``, speedup through a SIM_SPEEDUP defaults file,
    plus the caller's defaults (normally ``Tools/autotest/default_params/
    copter.parm`` from the same ArduPilot checkout). ``style="legacy"`` is the
    ArduCopter 3.3 command line, with ``--speedup`` and an EEPROM image.
    """

    binary: Path
    workdir: Path
    home: str
    speedup: float
    defaults: Path | None = None
    eeprom: Path | None = None
    instance: int = 0
    style: str = "auto"
    proc: subprocess.Popen | None = field(default=None, init=False)

    def __post_init__(self) -> None:
        self.binary = Path(self.binary).resolve()
        # SITL runs with the work directory as its cwd, so every path handed to it
        # must be absolute: a relative --out made the defaults file unfindable.
        self.workdir = Path(self.workdir).resolve()
        self.defaults = Path(self.defaults).resolve() if self.defaults else None
        self.eeprom = Path(self.eeprom).resolve() if self.eeprom else None
        if not (self.binary.is_file() and self.binary.stat().st_mode & 0o111):
            raise AutopilotError(f"SITL binary {self.binary} is missing or not executable")
        if self.style == "auto":
            self.style = "legacy" if self.eeprom and not self.defaults else "current"
        if self.style not in ("current", "legacy"):
            raise AutopilotError(f"unknown launch style {self.style!r}")

    @property
    def url(self) -> str:
        return f"tcp:127.0.0.1:{5760 + 10 * self.instance}"

    def command(self) -> list[str]:
        if self.style == "legacy":
            return [str(self.binary), "--model", "quad", "--speedup", str(self.speedup),
                    "--home", self.home, f"-I{self.instance}"]
        speed = self.workdir / "speedup.parm"
        defaults = [str(speed)] + ([str(self.defaults)] if self.defaults else [])
        return [str(self.binary), "-w", "--model", "+", "--home", self.home,
                "--defaults", ",".join(defaults), f"-I{self.instance}"]

    def start(self) -> None:
        shutil.rmtree(self.workdir, ignore_errors=True)
        self.workdir.mkdir(parents=True)
        if self.style == "legacy":
            if not self.eeprom:
                raise AutopilotError("the legacy launch style needs an EEPROM image")
            shutil.copy(self.eeprom, self.workdir / "eeprom.bin")
        else:
            (self.workdir / "speedup.parm").write_text(f"SIM_SPEEDUP {self.speedup}\n")
        log = (self.workdir / "sitl.log").open("wb")
        self.proc = subprocess.Popen(self.command(), cwd=self.workdir, stdout=log,
                                     stderr=subprocess.STDOUT)

    def stop(self) -> None:
        if self.proc is None:
            return
        self.proc.terminate()
        try:
            self.proc.wait(timeout=15)
        except subprocess.TimeoutExpired:
            self.proc.kill()
            self.proc.wait(timeout=5)
        self.proc = None

    def identity(self) -> dict:
        return {"binary": self.binary.name, "binary_sha256": sha256_file(self.binary),
                "launch_style": self.style}


# ---- the MAVLink link --------------------------------------------------------------

def _mavutil():
    try:
        from pymavlink import mavutil
    except ImportError as exc:  # pragma: no cover - exercised only without the extra
        raise AutopilotError("live runs need pymavlink: pip install 'gnss-fault-harness[sitl]'") from exc
    return mavutil


class Link:
    """A MAVLink connection with parameter bookkeeping."""

    STREAMS = (("RAW_SENSORS", 10), ("EXTENDED_STATUS", 5), ("POSITION", TICK_HZ),
               ("EXTRA1", 10), ("EXTRA2", 5), ("EXTRA3", 5))

    def __init__(self, url: str, connect_timeout_s: float = 60.0):
        self.mavutil = _mavutil()
        deadline = time.monotonic() + connect_timeout_s
        last: Exception | None = None
        while time.monotonic() < deadline:
            try:
                self.m = self.mavutil.mavlink_connection(url, source_system=255)
                break
            except OSError as exc:  # the autopilot is not listening yet
                last = exc
                time.sleep(0.5)
        else:
            raise AutopilotError(f"could not connect to {url}: {last}")
        hb = self.m.wait_heartbeat(timeout=connect_timeout_s)
        if hb is None:
            raise AutopilotError(f"no heartbeat from {url}")
        self.param_types: dict[str, int] = {}
        self.param_values: dict[str, float] = {}
        self.readbacks: dict[str, float] = {}

    def recv(self, timeout_s: float = 5.0):
        return self.m.recv_match(blocking=True, timeout=timeout_s)

    def request_streams(self) -> None:
        for name, hz in self.STREAMS:
            sid = getattr(self.mavutil.mavlink, f"MAV_DATA_STREAM_{name}")
            self.m.mav.request_data_stream_send(self.m.target_system, self.m.target_component,
                                                sid, hz, 1)

    def note_param(self, msg) -> None:
        name = msg.param_id if isinstance(msg.param_id, str) else msg.param_id.decode()
        name = name.rstrip("\x00")
        self.param_types[name] = int(msg.param_type)
        self.param_values[name] = float(msg.param_value)
        self.readbacks[name] = float(msg.param_value)

    def fetch_params(self, timeout_s: float = 60.0, on_other=None) -> dict[str, float]:
        """Read the full parameter table. Other messages go to `on_other`."""
        self.m.mav.param_request_list_send(self.m.target_system, self.m.target_component)
        deadline = time.monotonic() + timeout_s
        expected = None
        quiet_since = time.monotonic()
        while time.monotonic() < deadline:
            msg = self.recv(timeout_s=1.0)
            if msg is None:
                if expected is not None and time.monotonic() - quiet_since > 3.0:
                    break
                continue
            if msg.get_type() == "PARAM_VALUE":
                self.note_param(msg)
                expected = int(msg.param_count)
                quiet_since = time.monotonic()
                if len(self.param_values) >= expected:
                    break
            elif on_other is not None:
                on_other(msg)
        if not self.param_values:
            raise AutopilotError("the autopilot returned no parameters")
        return dict(self.param_values)

    def send_param(self, name: str, value: float) -> None:
        ptype = self.param_types.get(name, self.mavutil.mavlink.MAV_PARAM_TYPE_REAL32)
        self.m.mav.param_set_send(self.m.target_system, self.m.target_component,
                                  name.encode(), float(value), ptype)

    def set_param(self, name: str, value: float, timeout_s: float = 10.0,
                  on_other=None) -> float:
        """Write a parameter and wait for the autopilot's readback."""
        self.readbacks.pop(name, None)
        for _ in range(3):
            self.send_param(name, value)
            deadline = time.monotonic() + timeout_s / 3
            while time.monotonic() < deadline:
                msg = self.recv(timeout_s=0.5)
                if msg is None:
                    continue
                if msg.get_type() == "PARAM_VALUE":
                    self.note_param(msg)
                    if name in self.readbacks:
                        return self.readbacks[name]
                elif on_other is not None:
                    on_other(msg)
        raise AutopilotError(f"no readback for {name}")


# ---- recording ---------------------------------------------------------------------

class TickBuilder:
    """Turns the MAVLink stream into ticks stamped on the simulated clock."""

    def __init__(self):
        self.now_s: float | None = None
        self.latest: dict[str, tuple[float | None, object]] = {}

    def feed(self, msg) -> Tick | None:
        mtype = msg.get_type()
        tb = getattr(msg, "time_boot_ms", None)
        if isinstance(tb, int) and tb > 0:
            self.now_s = tb / 1000.0
        self.latest[mtype] = (self.now_s, msg)
        if mtype != "GLOBAL_POSITION_INT" or self.now_s is None:
            return None
        return self._tick()

    def _age(self, mtype: str) -> float | None:
        stamp = self.latest.get(mtype, (None, None))[0]
        return None if stamp is None or self.now_s is None else round(self.now_s - stamp, 3)

    def _get(self, mtype: str):
        return self.latest.get(mtype, (None, None))[1]

    def _tick(self) -> Tick:
        # Values are rounded to their source resolution (1e-7 degree, 1 mm), so
        # records carry no floating-point noise and lose nothing.
        t = Tick(t_s=round(self.now_s, 3))
        hb = self._get("HEARTBEAT")
        if hb is not None:
            t.armed = bool(hb.base_mode & 128)  # MAV_MODE_FLAG_SAFETY_ARMED
            t.mode = _mavutil().mode_string_v10(hb)
        gps = self._get("GPS_RAW_INT")
        if gps is not None:
            t.fix_type = int(gps.fix_type)
            t.num_sv = None if gps.satellites_visible == 255 else int(gps.satellites_visible)
            if gps.fix_type >= 2 and (gps.lat or gps.lon):
                t.rx_lat_deg = round(gps.lat * 1e-7, 7)
                t.rx_lon_deg = round(gps.lon * 1e-7, 7)
                t.rx_alt_m = round(gps.alt * 1e-3, 3)
            h_acc = getattr(gps, "h_acc", 0)
            t.rx_h_acc_m = round(h_acc * 1e-3, 3) if h_acc else None
            t.rx_age_s = self._age("GPS_RAW_INT")
        gpi = self._get("GLOBAL_POSITION_INT")
        if gpi is not None and (gpi.lat or gpi.lon):
            t.est_lat_deg = round(gpi.lat * 1e-7, 7)
            t.est_lon_deg = round(gpi.lon * 1e-7, 7)
            t.est_rel_alt_m = round(gpi.relative_alt * 1e-3, 3)
            t.est_age_s = 0.0
        ekf = self._get("EKF_STATUS_REPORT")
        if ekf is not None:
            t.ekf_pos_horiz_variance = round(float(ekf.pos_horiz_variance), 6)
            t.ekf_flags = int(ekf.flags)
            t.ekf_age_s = self._age("EKF_STATUS_REPORT")
        sim = self._get("SIMSTATE")
        if sim is not None and (sim.lat or sim.lng):
            t.truth_lat_deg = round(sim.lat * 1e-7, 7)
            t.truth_lon_deg = round(sim.lng * 1e-7, 7)
            t.truth_age_s = self._age("SIMSTATE")
        return t


# ---- piloting ----------------------------------------------------------------------

class Pilot:
    """Wait for a 3D fix, enter GUIDED, arm, take off, then fly the pattern.

    Sequenced on the autopilot's reported state, not on elapsed time:
    ArduCopter refuses GUIDED without a fix, and arming before the mode change
    is confirmed leaves the vehicle on the ground, where it disarms. Commands
    are rate limited in simulated time.
    """

    def __init__(self, link: Link, pattern: str = "square"):
        self.link = link
        self.pattern = pattern
        self.phase = "wait_fix"
        self.last_cmd_s = -99.0
        self.fix_s: float | None = None
        self.fly_t0: float | None = None
        self.airborne_s: float | None = None
        self.max_alt_m = 0.0
        self.modes: list[list] = []

    def _due(self, t: float, gap: float) -> bool:
        if t - self.last_cmd_s < gap:
            return False
        self.last_cmd_s = t
        return True

    def step(self, tick: Tick) -> None:
        m, mav = self.link.m, self.link.mavutil.mavlink
        t = tick.t_s
        if tick.mode and (not self.modes or self.modes[-1][1] != tick.mode):
            self.modes.append([t, tick.mode])
        alt = tick.est_rel_alt_m or 0.0
        self.max_alt_m = max(self.max_alt_m, alt)
        hb = m.messages.get("HEARTBEAT")

        if self.phase == "wait_fix":
            if tick.fix_type is not None and tick.fix_type >= 3:
                self.fix_s = t
                self.phase = "settle"
        elif self.phase == "settle":
            if t - self.fix_s >= 4.0:
                self.phase = "guided"
        elif self.phase == "guided":
            if hb is not None and hb.custom_mode == GUIDED:
                self.phase = "arm"
            elif self._due(t, 0.5):
                m.mav.set_mode_send(m.target_system, mav.MAV_MODE_FLAG_CUSTOM_MODE_ENABLED, GUIDED)
        elif self.phase == "arm":
            if tick.armed:
                m.mav.command_long_send(m.target_system, m.target_component,
                                        mav.MAV_CMD_NAV_TAKEOFF, 0, 0, 0, 0, 0, 0, 0,
                                        TAKEOFF_ALT_M)
                self.phase = "climb"
            elif self._due(t, 1.0):
                m.arducopter_arm()
        elif self.phase == "climb":
            if alt > 0.75 * TAKEOFF_ALT_M:
                self.phase = "fly"
                self.fly_t0 = t
                self.airborne_s = t
            elif not tick.armed and self._due(t, 2.0):
                self.phase = "arm"
        elif self.phase == "fly" and self._due(t, 0.2):
            if self.pattern == "hold":
                # Hold the launch point by POSITION, not by commanding zero
                # velocity: the launch is a vertical climb, so the hold point
                # is local NED (0, 0, -alt) relative to the EKF origin. This
                # is how a loiter or a waypoint mission holds station, so a
                # spoof that shifts the estimate physically flies the aircraft
                # -- which is the danger the test must expose. type_mask 3576
                # uses position x,y,z and ignores velocity, accel and yaw.
                m.mav.set_position_target_local_ned_send(
                    0, m.target_system, m.target_component, mav.MAV_FRAME_LOCAL_NED,
                    0b0000110111111000, 0.0, 0.0, -TAKEOFF_ALT_M, 0, 0, 0, 0, 0, 0, 0, 0)
            else:
                leg = int((t - self.fly_t0) / 8) % 4
                vn, ve = ((4, 0), (0, 4), (-4, 0), (0, -4))[leg]
                m.mav.set_position_target_local_ned_send(
                    0, m.target_system, m.target_component, mav.MAV_FRAME_LOCAL_NED,
                    0b0000111111000111, 0, 0, 0, vn, ve, 0, 0, 0, 0, 0, 0)


# ---- one flight --------------------------------------------------------------------

HARNESS_SETTINGS = (
    # Radio and GCS failsafes fire because the harness is neither a transmitter
    # nor a ground station. They are harness settings, not part of a measurement.
    ("FS_THR_ENABLE", 0.0),
    ("FS_GCS_ENABLE", 0.0),
)


def _median(xs: list[float]) -> float | None:
    if not xs:
        return None
    xs = sorted(xs)
    n = len(xs)
    return xs[n // 2] if n % 2 else 0.5 * (xs[n // 2 - 1] + xs[n // 2])


def fly(link: Link, campaign: Campaign, arm: Arm, flight: FlightSpec, out_path: Path,
        autopilot_identity: dict, wall_timeout_s: float | None = None,
        fault_receivers: str = "first") -> dict:
    """Fly one (arm, flight) cell and write its record. Returns the summary."""
    from .geo import horizontal_m

    tb = TickBuilder()
    link.request_streams()
    for name, value in HARNESS_SETTINGS:
        link.set_param(name, value, on_other=tb.feed)
    if not campaign.autopilot.ekf_failsafe:
        # Far above any achievable test ratio, so the EKF failsafe does not
        # truncate the fault arms. The readback is recorded.
        link.set_param("FS_EKF_THRESH", 10.0, on_other=tb.feed)
    link.set_param("SIM_WIND_SPD", flight.wind_speed_m_s, on_other=tb.feed)
    link.set_param("SIM_WIND_DIR", flight.wind_dir_deg, on_other=tb.feed)

    available = link.fetch_params(on_other=tb.feed)
    pmap = ParamMap.probe(available, flight.home_lat_deg, fault_receivers)
    if arm.fault is not None and not pmap.supports(arm.fault.kind):
        raise AutopilotError(f"arm {arm.name!r}: this autopilot cannot simulate {arm.fault.kind}")
    applied = pmap.to_params(NOMINAL)
    for name, value in applied.items():
        link.set_param(name, value, on_other=tb.feed)

    header = {
        "campaign": campaign.header(),
        "arm": arm.name,
        "fault": None if arm.fault is None else arm.fault.to_dict(),
        "flight": flight.to_dict(),
        "autopilot": {**autopilot_identity, **pmap.describe(),
                      "harness_settings_readback": {k: link.readbacks.get(k) for k, _ in HARNESS_SETTINGS}
                      | {"FS_EKF_THRESH": link.readbacks.get("FS_EKF_THRESH")}},
        "harness_version": __version__,
        "simulated": True,
    }
    pilot = Pilot(link, campaign.autopilot.pattern)
    end_s = campaign.timing.end_s
    if wall_timeout_s is None:
        wall_timeout_s = end_s / campaign.autopilot.speedup * 4 + 120
    deadline = time.monotonic() + wall_timeout_s
    last_param_s = -1e9
    first_s: float | None = None
    err_pre: list[float] = []
    err_post: list[float] = []
    error = None
    sent: dict[str, float] = {}

    with FlightWriter(out_path, header) as w:
        try:
            while True:
                if time.monotonic() > deadline:
                    error = "wall-clock deadline exceeded"
                    break
                msg = link.recv(timeout_s=5.0)
                if msg is None:
                    error = "stream timeout"
                    break
                if msg.get_type() == "PARAM_VALUE":
                    link.note_param(msg)
                tick = tb.feed(msg)
                if tick is None:
                    continue
                if first_s is None:
                    first_s = tick.t_s
                t_rel = tick.t_s - first_s
                tick.t_s = round(t_rel, 3)
                if t_rel - last_param_s >= PARAM_UPDATE_PERIOD_S:
                    target = pmap.to_params(knobs_at(arm.fault, t_rel))
                    for name, value in changed(applied, target).items():
                        link.send_param(name, value)
                        sent[name] = value
                    applied = target
                    last_param_s = t_rel
                tick.fault_active = truth_at(arm.fault, t_rel)
                n, e = (arm.fault.offset_ne_m(t_rel) if arm.fault else (0.0, 0.0))
                tick.cmd_offset_n_m, tick.cmd_offset_e_m = round(n, 3), round(e, 3)
                if (tick.fix_type or 0) >= 3 and tick.rx_lat_deg is not None and \
                        tick.truth_lat_deg is not None and tick.armed:
                    d = horizontal_m(tick.truth_lat_deg, tick.truth_lon_deg,
                                     tick.rx_lat_deg, tick.rx_lon_deg)
                    (err_post if tick.fault_active else err_pre).append(d)
                w.tick(tick)
                pilot.step(tick)
                if t_rel >= end_s:
                    break
        except Exception as exc:  # recorded, never swallowed silently
            error = f"{type(exc).__name__}: {exc}"
        summary = {
            "error": error,
            "ticks": w.n_ticks,
            "final_phase": pilot.phase,
            "airborne_at_s": None if pilot.airborne_s is None or first_s is None
            else round(pilot.airborne_s, 1),
            "max_relative_alt_m": round(pilot.max_alt_m, 1),
            "mode_changes": pilot.modes,
            "injection": {
                "params_sent": sent,
                "params_readback": {k: link.readbacks.get(k) for k in sent},
                "rx_minus_truth_m_median_before": _round(_median(err_pre)),
                "rx_minus_truth_m_median_during": _round(_median(err_post)),
                "commanded_amplitude_m": None if arm.fault is None else arm.fault.amplitude_m,
            },
        }
        w.close(summary)
    return summary


def _round(x: float | None, nd: int = 2) -> float | None:
    return None if x is None or not math.isfinite(x) else round(x, nd)
