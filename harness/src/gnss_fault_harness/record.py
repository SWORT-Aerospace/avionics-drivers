# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 SWORT LLC
"""The flight record: one JSON Lines file per flight.

Line 1 is a header (schema ``gfh.flight/1``) naming the campaign, its hash,
the arm, the flight spec, the fault, and the autopilot that flew. Every
following line is a tick (``gfh.tick/1``), and the last line is a summary
(``gfh.summary/1``) that records whether the injection reached the receiver.

Detectors are scored offline from records. For a passive monitor, one that
only observes and never commands the vehicle, that is exactly equivalent to
running it in the loop, and it means one expensive simulator campaign can
score any number of detectors, including ones written after the flights.

Every layer carries its own age, so a detector can tell a fresh value from a
held one. A value the source did not provide is ``None``, never 0.
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, fields
from pathlib import Path
from typing import Iterable, Iterator

FLIGHT_SCHEMA = "gfh.flight/1"
TICK_SCHEMA = "gfh.tick/1"
SUMMARY_SCHEMA = "gfh.summary/1"


@dataclass
class Tick:
    t_s: float
    # vehicle
    armed: bool | None = None
    mode: str | None = None
    # receiver: GPS_RAW_INT in SITL, NAV-PVT from a u-blox capture
    fix_type: int | None = None
    num_sv: int | None = None
    rx_lat_deg: float | None = None
    rx_lon_deg: float | None = None
    rx_alt_m: float | None = None
    rx_h_acc_m: float | None = None
    rx_age_s: float | None = None
    # estimator: GLOBAL_POSITION_INT and EKF_STATUS_REPORT
    est_lat_deg: float | None = None
    est_lon_deg: float | None = None
    est_rel_alt_m: float | None = None
    est_age_s: float | None = None
    ekf_pos_horiz_variance: float | None = None
    ekf_flags: int | None = None
    ekf_age_s: float | None = None
    # simulator truth: SIMSTATE
    truth_lat_deg: float | None = None
    truth_lon_deg: float | None = None
    truth_age_s: float | None = None
    # injection ground truth. None means the source has no ground truth
    # (field data), which is different from False (no fault present).
    fault_active: bool | None = None
    cmd_offset_n_m: float | None = None
    cmd_offset_e_m: float | None = None
    # receiver-reported integrity (u-blox NAV-STATUS / MON-RF only)
    spoof_state: int | None = None
    jam_state: int | None = None

    def to_json(self) -> str:
        d = {"schema": TICK_SCHEMA}
        d.update({k: v for k, v in asdict(self).items() if v is not None})
        return json.dumps(d, separators=(",", ":"), allow_nan=False)

    @classmethod
    def from_dict(cls, d: dict) -> "Tick":
        known = {f.name for f in fields(cls)}
        return cls(**{k: v for k, v in d.items() if k in known})


@dataclass
class Flight:
    header: dict
    ticks: list[Tick]
    summary: dict | None

    @property
    def has_ground_truth(self) -> bool:
        return any(t.fault_active is not None for t in self.ticks)


class FlightWriter:
    """Streams a flight record to disk so a crash mid-flight keeps what was seen."""

    def __init__(self, path: str | Path, header: dict):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._f = self.path.open("w", encoding="utf-8")
        self._f.write(json.dumps({"schema": FLIGHT_SCHEMA, **header}, separators=(",", ":")) + "\n")
        self.n_ticks = 0

    def tick(self, t: Tick) -> None:
        self._f.write(t.to_json() + "\n")
        self.n_ticks += 1

    def close(self, summary: dict) -> None:
        if self._f.closed:
            return
        self._f.write(json.dumps({"schema": SUMMARY_SCHEMA, **summary}, separators=(",", ":")) + "\n")
        self._f.close()

    def __enter__(self) -> "FlightWriter":
        return self

    def __exit__(self, *exc) -> None:
        self.close({"error": "writer closed without a summary"} if exc[0] else {})


def read_flight(path: str | Path) -> Flight:
    header: dict | None = None
    ticks: list[Tick] = []
    summary: dict | None = None
    with Path(path).open(encoding="utf-8") as f:
        for n, line in enumerate(f, 1):
            line = line.strip()
            if not line:
                continue
            d = json.loads(line)
            schema = d.pop("schema", None)
            if schema == FLIGHT_SCHEMA and header is None and n == 1:
                header = d
            elif schema == TICK_SCHEMA:
                ticks.append(Tick.from_dict(d))
            elif schema == SUMMARY_SCHEMA:
                summary = d
            else:
                raise ValueError(f"{path}:{n}: unexpected record schema {schema!r}")
    if header is None:
        raise ValueError(f"{path}: no {FLIGHT_SCHEMA} header on line 1")
    for a, b in zip(ticks, ticks[1:]):
        if b.t_s < a.t_s:
            raise ValueError(f"{path}: ticks go backwards in time at t={b.t_s}")
    return Flight(header, ticks, summary)


def iter_flights(root: str | Path) -> Iterator[tuple[Path, Flight]]:
    for p in sorted(Path(root).rglob("*.jsonl")):
        yield p, read_flight(p)


def write_ticks(path: str | Path, header: dict, ticks: Iterable[Tick], summary: dict) -> Path:
    with FlightWriter(path, header) as w:
        for t in ticks:
            w.tick(t)
        w.close(summary)
    return Path(path)
