# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 SWORT LLC
"""Campaign specifications: arms x flights, fixed before any outcome is seen.

A campaign is a TOML file. Its SHA-256 is written into every flight record,
so a result can always be traced to the exact specification that produced
it, and editing the specification after looking at outcomes is visible.

Every arm flies every flight spec (home site, wind), so comparisons between
arms are paired: the same six flights with and without the fault.
"""

from __future__ import annotations

import hashlib
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

from .faults import Fault


@dataclass(frozen=True)
class FlightSpec:
    id: int
    home: str  # "lat,lon,alt_m,heading_deg", as ArduPilot's --home takes it
    wind_speed_m_s: float = 0.0
    wind_dir_deg: float = 0.0

    @property
    def home_lat_deg(self) -> float:
        return float(self.home.split(",")[0])

    def to_dict(self) -> dict:
        return {"id": self.id, "home": self.home, "wind_speed_m_s": self.wind_speed_m_s,
                "wind_dir_deg": self.wind_dir_deg}


@dataclass(frozen=True)
class Arm:
    name: str
    fault: Fault | None
    note: str = ""


@dataclass(frozen=True)
class Timing:
    arm_time_s: float = 20.0
    injection_s: float = 60.0
    end_s: float = 120.0


@dataclass(frozen=True)
class AutopilotSettings:
    speedup: float = 5.0
    # False raises FS_EKF_THRESH so ArduPilot's EKF failsafe does not land and
    # disarm the vehicle under injection, which would truncate the observation
    # window in the fault arms only. True keeps the autopilot's default
    # response so that response itself can be measured.
    ekf_failsafe: bool = False
    pattern: str = "square"  # or "hold"


@dataclass(frozen=True)
class Campaign:
    name: str
    description: str
    seed: int
    timing: Timing
    autopilot: AutopilotSettings
    flights: tuple[FlightSpec, ...]
    arms: tuple[Arm, ...]
    sha256: str = field(default="", compare=False)
    source: str = field(default="", compare=False)

    def arm(self, name: str) -> Arm:
        for a in self.arms:
            if a.name == name:
                return a
        raise KeyError(name)

    def header(self) -> dict:
        return {"name": self.name, "sha256": self.sha256, "seed": self.seed,
                "timing": self.timing.__dict__, "autopilot": self.autopilot.__dict__}


def _validate_home(home: str) -> None:
    parts = home.split(",")
    if len(parts) != 4:
        raise ValueError(f"home {home!r} must be 'lat,lon,alt_m,heading_deg'")
    lat, lon, _, _ = (float(p) for p in parts)
    if not (-85.0 <= lat <= 85.0 and -180.0 <= lon <= 180.0):
        raise ValueError(f"home {home!r} is out of range (|lat| <= 85)")


def load(path: str | Path) -> Campaign:
    raw = Path(path).read_bytes()
    spec = tomllib.loads(raw.decode("utf-8"))
    return parse(spec, sha256=hashlib.sha256(raw).hexdigest(), source=str(path))


def parse(spec: dict, sha256: str = "", source: str = "") -> Campaign:
    c = spec.get("campaign", {})
    if "name" not in c:
        raise ValueError("[campaign] needs a name")
    timing = Timing(**spec.get("timing", {}))
    if not 0 <= timing.arm_time_s < timing.injection_s < timing.end_s:
        raise ValueError("timing must satisfy 0 <= arm_time_s < injection_s < end_s")
    ap = AutopilotSettings(**spec.get("autopilot", {}))
    if ap.pattern not in ("square", "hold") or not ap.speedup > 0:
        raise ValueError("autopilot.pattern must be 'square' or 'hold', speedup > 0")

    flights = []
    for f in spec.get("flight", []):
        wind = f.get("wind", [0.0, 0.0])
        fs = FlightSpec(int(f["id"]), str(f["home"]), float(wind[0]), float(wind[1]))
        _validate_home(fs.home)
        flights.append(fs)
    if not flights:
        raise ValueError("a campaign needs at least one [[flight]]")
    if len({f.id for f in flights}) != len(flights):
        raise ValueError("flight ids must be unique")

    arms = []
    for a in spec.get("arm", []):
        fault = None
        if "fault" in a:
            fault = Fault.from_dict(a["fault"], default_onset_s=timing.injection_s)
            if fault.onset_s >= timing.end_s:
                raise ValueError(f"arm {a['name']!r}: fault onset is after the flight ends")
        arms.append(Arm(str(a["name"]), fault, str(a.get("note", ""))))
    if not arms:
        raise ValueError("a campaign needs at least one [[arm]]")
    if len({a.name for a in arms}) != len(arms):
        raise ValueError("arm names must be unique")

    return Campaign(name=str(c["name"]), description=str(c.get("description", "")),
                    seed=int(c.get("seed", 0)), timing=timing, autopilot=ap,
                    flights=tuple(flights), arms=tuple(arms), sha256=sha256, source=source)
