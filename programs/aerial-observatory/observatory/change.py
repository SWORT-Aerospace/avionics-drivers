# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 SWORT LLC
"""Compare a baseline against a follow-up and emit asset-linked change records.

The first product is **corridor vegetation clearance change**: for each asset
(a span of a utility or transport corridor) the measured quantity is
``min_clearance_m``, the smallest distance from vegetation to the conductor.
Lower is worse; a decrease between surveys is encroachment.

Discipline carried over from the resilience kit:

* A change is only computed when a COMPATIBLE baseline and follow-up both
  exist (same quantity, unit and coordinate reference, both with a usable
  value). Otherwise the coverage field says why and the change stays
  ``unavailable``. Missing evidence is never reported as "no change".
* Priority is a transparent rule with a numeric rationale, keyed to stated
  thresholds. There is no invented confidence percentage.
* The thresholds are PROPOSED defaults, not validated operating limits.
"""

from __future__ import annotations

from dataclasses import dataclass

from .schema import CHANGE_SCHEMA, ChangeRecord
from .ingest import ObservationSet

PROCESSING_VERSION = "corridor-clearance/0.1"
METHOD = "baseline-to-followup difference of min_clearance_m per asset"


@dataclass(frozen=True)
class CorridorThresholds:
    """Proposed defaults for the corridor-clearance product. Not validated limits."""
    quantity: str = "min_clearance_m"
    unit: str = "m"
    min_safe_clearance_m: float = 3.0     # below this, HIGH priority
    fast_encroachment_m: float = 1.5      # decrease >= this between surveys, ELEVATED


def _side(o) -> dict | None:
    if o is None:
        return None
    return {"acquisition_time": o.acquisition_time, "source_id": o.source_id,
            "value": o.value, "value_state": o.value_state}


def _index(s: ObservationSet, quantity: str) -> dict:
    out = {}
    for o in s.observations:
        if o.quantity == quantity:
            out[o.asset_id] = o
    return out


def change_for_asset(asset_id, base, foll, th: CorridorThresholds) -> ChangeRecord:
    """Build one change record from a baseline and follow-up observation (either may be None)."""
    ref = (foll or base)
    limitations: list = []
    evidence: list = []
    for o in (base, foll):
        if o is not None:
            evidence += list(o.evidence or [])
            if o.value_state == "simulated":
                limitations.append(f"{'follow-up' if o is foll else 'baseline'} value is simulated, not measured")
            if o.quality:
                limitations.append(f"{'follow-up' if o is foll else 'baseline'} quality: {o.quality}")

    # Coverage and compatibility gates first: unavailable evidence never becomes a number.
    coverage, priority, rationale, change_value, change_state = "complete", "", "", None, "unavailable"
    if base is None:
        coverage = "missing_baseline"
    elif foll is None:
        coverage = "missing_followup"
    elif base.coordinate_reference != foll.coordinate_reference or base.unit != foll.unit:
        coverage = "incompatible"
        limitations.append(
            f"baseline/follow-up incompatible: ref {base.coordinate_reference} vs "
            f"{foll.coordinate_reference}, unit {base.unit} vs {foll.unit}")
    elif base.value_state == "unavailable" or foll.value_state == "unavailable" \
            or base.value is None or foll.value is None:
        coverage = "complete"   # both observations exist, but a value is unavailable
        limitations.append("a required clearance value is unavailable in this pair")

    usable = (coverage == "complete" and base is not None and foll is not None
              and base.value is not None and foll.value is not None
              and base.value_state != "unavailable" and foll.value_state != "unavailable")

    if not usable:
        priority = "UNDETERMINED"
        if coverage == "missing_baseline":
            rationale = "No baseline observation for this asset; change cannot be measured (not 'no change')."
        elif coverage == "missing_followup":
            rationale = "No follow-up observation for this asset; change cannot be measured."
        elif coverage == "incompatible":
            rationale = "Baseline and follow-up are not comparable (reference or unit differ)."
        else:
            rationale = "A required clearance value is unavailable; change cannot be measured."
    else:
        change_value = round(foll.value - base.value, 3)          # negative = clearance lost
        change_state = "derived"
        encroachment = round(base.value - foll.value, 3)          # positive = vegetation toward line
        if foll.value < th.min_safe_clearance_m:
            priority = "HIGH"
            rationale = (f"Follow-up clearance {foll.value:.2f} m is below the "
                         f"{th.min_safe_clearance_m:.1f} m minimum-clearance rule.")
        elif encroachment >= th.fast_encroachment_m:
            priority = "ELEVATED"
            rationale = (f"Clearance decreased by {encroachment:.2f} m between surveys "
                         f"(>= {th.fast_encroachment_m:.1f} m threshold); now {foll.value:.2f} m.")
        else:
            priority = "ROUTINE"
            rationale = (f"Clearance {foll.value:.2f} m is above the {th.min_safe_clearance_m:.1f} m "
                         f"minimum; change {change_value:+.2f} m is within the routine range.")

    return ChangeRecord(
        asset_id=asset_id,
        area_id=getattr(ref, "area_id", None),
        quantity=th.quantity, unit=th.unit,
        coordinate_reference=getattr(ref, "coordinate_reference", None),
        location=getattr(ref, "location", None),
        coverage=coverage, baseline=_side(base), followup=_side(foll),
        change_value=change_value, change_state=change_state,
        method=METHOD, processing_version=PROCESSING_VERSION,
        quality_limitations=limitations, uncertainty=None,
        evidence=evidence, review_state="unreviewed",
        priority=priority, priority_rationale=rationale)


def detect_changes(baseline: ObservationSet, followup: ObservationSet,
                   th: CorridorThresholds | None = None) -> list:
    """Produce a change record for every asset seen in either set."""
    th = th or CorridorThresholds()
    b = _index(baseline, th.quantity)
    f = _index(followup, th.quantity)
    asset_ids = sorted(set(b) | set(f))
    return [change_for_asset(a, b.get(a), f.get(a), th) for a in asset_ids]


def summarize(records: list) -> dict:
    """Counts by priority and coverage, plus the assets with undetermined coverage."""
    by_priority, by_coverage = {}, {}
    for r in records:
        by_priority[r.priority] = by_priority.get(r.priority, 0) + 1
        by_coverage[r.coverage] = by_coverage.get(r.coverage, 0) + 1
    gaps = [r.asset_id for r in records if r.coverage != "complete"]
    return {"schema": CHANGE_SCHEMA + "#summary", "total": len(records),
            "by_priority": by_priority, "by_coverage": by_coverage,
            "coverage_gaps": gaps}
