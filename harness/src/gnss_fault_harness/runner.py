# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 SWORT LLC
"""Run a campaign: one fresh SITL process per (arm, flight) cell."""

from __future__ import annotations

from pathlib import Path

from .autopilot import Link, SitlProcess, fly, sha256_file
from .campaign import Campaign


def cell_path(out_dir: Path, arm: str, flight_id: int) -> Path:
    return Path(out_dir) / arm / f"flight_{flight_id}.jsonl"


def run_campaign(campaign: Campaign, binary: Path, out_dir: Path, *,
                 defaults: Path | None = None, eeprom: Path | None = None,
                 style: str = "auto", arms: list[str] | None = None,
                 flights: list[int] | None = None, log=print,
                 fault_receivers: str = "first") -> list[dict]:
    """Fly every selected cell. A failed cell is recorded and the campaign continues."""
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    digest = sha256_file(binary)
    results = []
    for arm in campaign.arms:
        if arms and arm.name not in arms:
            continue
        for flight in campaign.flights:
            if flights and flight.id not in flights:
                continue
            sitl = SitlProcess(Path(binary), out_dir / ".sitl", flight.home,
                               campaign.autopilot.speedup, defaults=defaults,
                               eeprom=eeprom, style=style)
            identity = {**sitl.identity(), "binary_sha256": digest}
            path = cell_path(out_dir, arm.name, flight.id)
            log(f"[{arm.name} / flight {flight.id}] {path}")
            sitl.start()
            try:
                link = Link(sitl.url)
                summary = fly(link, campaign, arm, flight, path, identity, fault_receivers=fault_receivers)
            except Exception as exc:  # noqa: BLE001 - recorded per cell
                summary = {"error": f"{type(exc).__name__}: {exc}"}
            finally:
                sitl.stop()
            if summary.get("error"):
                log(f"    error: {summary['error']}")
            results.append({"arm": arm.name, "flight": flight.id, "path": str(path), **summary})
    return results
