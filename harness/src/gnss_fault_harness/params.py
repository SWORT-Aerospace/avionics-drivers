# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 SWORT LLC
"""Map physical fault knobs onto the parameters a given autopilot build exposes.

ArduPilot renamed its simulated-GPS parameters between releases. Rather than
guess from a version string, the harness reads the running autopilot's
parameter list and picks the family whose names are actually present. A
build that exposes neither family is refused, not approximated.

Sources (ArduPilot, GPLv3; names only are used here):

* Legacy (ArduCopter 3.3, and later releases until the ``SIM_GPS1_`` rename;
  probing, not a version table, decides which a given build uses):
  ``SIM_GPS_DISABLE`` (1 = receiver off), ``SIM_GPS_GLITCH_X/Y`` (degrees of
  latitude/longitude), ``SIM_GPS_BYTELOSS`` (%), ``SIM_GPS_NUMSATS``.
* Current (verified against Copter-4.7.3, ``libraries/SITL/SIM_GPS.cpp``):
  ``SIM_GPS1_ENABLE`` (0 = receiver off), ``SIM_GPS1_GLTCH_X/Y`` (degrees;
  X is added to latitude, Y to longitude), ``SIM_GPS1_BYTELOS`` (%),
  ``SIM_GPS1_NUMSATS``, and ``SIM_GPS1_JAM`` (simulated jamming).
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from .faults import Knobs

# ArduPilot's own conversion (libraries/AP_Math/definitions.h:
# LATLON_TO_M = 0.011131884502145034 m per 1e-7 degree). Using the
# autopilot's constant means a commanded offset in metres and the offset the
# autopilot itself reports agree, instead of differing by an Earth model.
METRES_PER_DEGREE = 0.011131884502145034 * 1e7


@dataclass(frozen=True)
class ParamFamily:
    name: str
    gps_switch: str
    gps_on_value: float
    gps_off_value: float
    glitch_lat: str
    glitch_lon: str
    byte_loss: str
    num_sats: str
    jam: str | None

    def required(self) -> tuple[str, ...]:
        return (self.gps_switch, self.glitch_lat, self.glitch_lon, self.byte_loss, self.num_sats)


LEGACY = ParamFamily(
    name="ardupilot-legacy-sim-gps",
    gps_switch="SIM_GPS_DISABLE",
    gps_on_value=0.0,
    gps_off_value=1.0,
    glitch_lat="SIM_GPS_GLITCH_X",
    glitch_lon="SIM_GPS_GLITCH_Y",
    byte_loss="SIM_GPS_BYTELOSS",
    num_sats="SIM_GPS_NUMSATS",
    jam="SIM_GPS_JAM",  # seen on ArduCopter 4.6.3; absent on 3.3. Probed, never assumed
)

CURRENT = ParamFamily(
    name="ardupilot-sim-gps1",
    gps_switch="SIM_GPS1_ENABLE",
    gps_on_value=1.0,
    gps_off_value=0.0,
    glitch_lat="SIM_GPS1_GLTCH_X",
    glitch_lon="SIM_GPS1_GLTCH_Y",
    byte_loss="SIM_GPS1_BYTELOS",
    num_sats="SIM_GPS1_NUMSATS",
    jam="SIM_GPS1_JAM",
)

FAMILIES = (CURRENT, LEGACY)


class UnsupportedAutopilot(RuntimeError):
    pass


@dataclass(frozen=True)
class ParamMap:
    family: ParamFamily
    has_jamming: bool
    default_num_sats: float
    home_lat_deg: float
    # A second simulated receiver, when the build exposes one and it is enabled.
    # ``mirror`` is the set of fault parameters that also exist for receiver 2.
    second_receiver: bool = False
    mirror: tuple[str, ...] = ()
    fault_receivers: str = "first"

    @classmethod
    def probe(cls, available: dict[str, float], home_lat_deg: float,
              fault_receivers: str = "first") -> "ParamMap":
        """Choose the family from the autopilot's parameter table (name -> value).

        ``fault_receivers`` is "first" (the standard suite: faults reach receiver
        1 only) or "all" (a control: every fault is applied to receiver 2 as
        well, as a jammer or spoofer near the aircraft would). "all" is refused
        unless the build exposes the matching receiver-2 parameters.
        """
        if fault_receivers not in ("first", "all"):
            raise ValueError("fault_receivers must be 'first' or 'all'")
        for fam in FAMILIES:
            if all(p in available for p in fam.required()):
                has_jam = fam.jam is not None and fam.jam in available
                second, mirror = False, ()
                if fam is CURRENT:
                    sw2 = fam.gps_switch.replace("GPS1", "GPS2")
                    second = float(available.get(sw2, 0.0)) == fam.gps_on_value
                    names = list(fam.required()) + ([fam.jam] if has_jam else [])
                    mirror = tuple(n for n in names if n.replace("GPS1", "GPS2") in available)
                    if fault_receivers == "all" and (not second or len(mirror) != len(names)):
                        raise UnsupportedAutopilot(
                            "fault_receivers='all' needs an enabled second simulated receiver "
                            "with the same fault parameters as the first")
                elif fault_receivers == "all":
                    raise UnsupportedAutopilot("this parameter family has no second simulated receiver")
                return cls(fam, has_jam, float(available[fam.num_sats]), home_lat_deg,
                           second, mirror if fault_receivers == "all" else (), fault_receivers)
        raise UnsupportedAutopilot(
            "the autopilot exposes neither simulated-GPS parameter family; looked for "
            + " / ".join(",".join(f.required()) for f in FAMILIES)
        )

    def supports(self, kind: str) -> bool:
        return kind != "jamming" or self.has_jamming

    def to_params(self, k: Knobs) -> dict[str, float]:
        """The complete parameter assignment that realises knobs `k`."""
        f = self.family
        cos_lat = math.cos(math.radians(self.home_lat_deg))
        if abs(cos_lat) < 1e-6:
            raise ValueError("east offsets are undefined at the poles")
        out = {
            f.gps_switch: f.gps_on_value if k.gps_enabled else f.gps_off_value,
            f.glitch_lat: k.offset_n_m / METRES_PER_DEGREE,
            f.glitch_lon: k.offset_e_m / (METRES_PER_DEGREE * cos_lat),
            f.byte_loss: float(k.byte_loss_pct),
            f.num_sats: float(self.default_num_sats if k.num_sats is None else k.num_sats),
        }
        if k.jamming and not self.has_jamming:
            raise UnsupportedAutopilot("this autopilot build has no simulated jamming")
        if f.jam is not None and self.has_jamming:
            out[f.jam] = 1.0 if k.jamming else 0.0
        for name in self.mirror:
            out[name.replace("GPS1", "GPS2")] = out[name]
        return out

    def describe(self) -> dict:
        d = {
            "family": self.family.name,
            "has_jamming": self.has_jamming,
            "default_num_sats": self.default_num_sats,
        }
        if self.second_receiver:
            # Only present when a second receiver is enabled, so records of
            # single-receiver vehicles are byte-for-byte what they were.
            d["second_receiver"] = True
            d["fault_receivers"] = self.fault_receivers
        return d


def changed(previous: dict[str, float] | None, target: dict[str, float], tol: float = 0.0) -> dict[str, float]:
    """The subset of `target` that differs from `previous` by more than `tol`."""
    if previous is None:
        return dict(target)
    return {k: v for k, v in target.items() if k not in previous or abs(previous[k] - v) > tol}
