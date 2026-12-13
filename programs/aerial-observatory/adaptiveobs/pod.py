# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 SWORT LLC
"""Science-module (pod) emulator: instrument state, onboard quality, recording.

The pod turns raw instrument frames into ``ObservationQuality`` and
``MeasurementRecord``. Everything it computes comes from the frame itself and
from the instrument's own housekeeping. It has no access to simulator truth,
and its quality metrics are provisional by construction: they describe how the
data look, not whether they are right.

The instrument is reached through ``InstrumentPort``. In this demonstrator the
port is implemented by the simulator; on hardware it would be a driver.
"""

from __future__ import annotations

from typing import Protocol

import numpy as np

from .schemas import MeasurementRecord, ObservationQuality, SensorHealth
from .site import Site

PROCESSING_VERSION = "adaptobs.pod/1 plane-fit"
MIN_RETURNS_FOR_FIT = 6


class InstrumentPort(Protocol):
    instrument_id: str
    provenance: str

    def housekeeping(self) -> dict: ...
    def resync(self) -> None: ...


class Pod:
    def __init__(self, site: Site, instrument: InstrumentPort, max_recovery_attempts: int):
        self.site, self.instrument = site, instrument
        self.max_recovery_attempts = max_recovery_attempts
        self.recovery_attempts = 0
        self._frames: dict[tuple[int, int], list[dict]] = {}
        self._n = 0
        self.recorder: list[dict] = []           # the local record: one entry per frame

    # ---- health ---------------------------------------------------------
    def health(self, t_s: float) -> SensorHealth:
        hk = self.instrument.housekeeping()
        state = "nominal"
        if hk.get("resyncing"):
            state = "recovering"
        elif hk.get("fault") or not hk.get("timing_valid", False):
            state = "failed" if self.recovery_attempts >= self.max_recovery_attempts else "nominal"
        elif self.recovery_attempts:
            state = "recovered"
        return SensorHealth(
            instrument_id=self.instrument.instrument_id, t_s=t_s, provenance=self.instrument.provenance,
            timing_valid=bool(hk.get("timing_valid", False)), data_continuity=not hk.get("dropped", False),
            fault=hk.get("fault"), recovery_state=state, recovery_attempts=self.recovery_attempts,
            missing=("temperature_c: not modelled in simulation", "supply_v: not modelled in simulation",
                     "storage_free_fraction: not modelled in simulation"))

    def request_recovery(self) -> bool:
        """Ask the instrument to resynchronise. Returns False if the attempt budget is spent."""
        if self.recovery_attempts >= self.max_recovery_attempts:
            return False
        self.recovery_attempts += 1
        self.instrument.resync()
        return True

    # ---- observation ----------------------------------------------------
    def process(self, frame: dict) -> tuple[ObservationQuality, MeasurementRecord]:
        line, idx = frame["line"], frame["idx"]
        self._n += 1
        oid = f"obs-{self._n:04d}"
        x, y, z = (np.asarray(frame[k], dtype=float) for k in ("x", "y", "z"))
        ok = np.isfinite(z)
        rf = float(ok.mean())
        noise = value = unc = slope = None
        if int(ok.sum()) >= MIN_RETURNS_FOR_FIT:
            fp = self.site.footprint(line, idx)
            cx, cy = (fp[0] + fp[2]) / 2, (fp[1] + fp[3]) / 2
            a = np.column_stack([x[ok] - cx, y[ok] - cy, np.ones(int(ok.sum()))])
            coef, *_ = np.linalg.lstsq(a, z[ok], rcond=None)
            res = z[ok] - a @ coef
            noise = float(np.sqrt((res ** 2).sum() / max(1, int(ok.sum()) - 3)))
            value, unc = float(coef[2]), float(noise / np.sqrt(ok.sum()))
            slope = float(np.hypot(coef[0], coef[1]))
        prev = self._frames.get((line, idx), [])
        disc = None
        if prev:
            both = ok & np.isfinite(prev[-1]["z"])
            if int(both.sum()) >= MIN_RETURNS_FOR_FIT:
                disc = float(abs(np.median(z[both] - prev[-1]["z"][both])))
        lims = []
        if rf < 1.0:
            lims.append(f"{100 * (1 - rf):.0f}% of samples returned no range")
        if noise is None:
            lims.append("too few returns to fit a surface")
        oq = ObservationQuality(
            observation_id=oid, tile=(line, idx), footprint_m=self.site.footprint(line, idx),
            t_s=float(frame["t_s"]), measurement_type="surface elevation, nadir ranging profile",
            geometry=frame["geometry"], return_fraction=rf, noise_estimate_m=noise,
            repeat_discrepancy_m=disc, fitted_slope=slope, coverage_limitations=tuple(lims), status="provisional")
        rec = MeasurementRecord(
            observation_id=oid, raw_ref=f"recorder://frame/{self._n:04d}",
            calibration_ref=frame.get("calibration_ref", "simulated-instrument/uncalibrated"),
            processing_version=PROCESSING_VERSION, quantity="fitted surface elevation at tile centre",
            units="m", value=value, uncertainty=unc,
            uncertainty_unavailable_reason=None if unc is not None else "too few returns to fit a surface",
            status="simulated" if self.instrument.provenance == "simulation" else "measured")
        self._frames.setdefault((line, idx), []).append({"z": z, "oid": oid})
        self.recorder.append({"frame": self._n, "observation_id": oid, "tile": [line, idx],
                              "t_s": float(frame["t_s"]), "geometry": frame["geometry"]})
        return oq, rec
