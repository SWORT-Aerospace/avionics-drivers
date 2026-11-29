# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 SWORT LLC
"""Open baseline detectors.

These exist so the harness is useful, and its metrics meaningful, without
any proprietary monitor. Each is a simple, well-known check, not a
recommendation. Together they cover the obvious ways to look at GNSS
health, and the coverage map shows where each one is blind.

Every baseline takes ``when_inapplicable``. The default, NOT_APPLICABLE,
is an honest monitor that abstains when its test has no evidence. Setting it
to HEALTHY models the common deployed behaviour, where a check with nothing
to check passes. Running both on the same flights measures what abstaining
costs and what it buys.
"""

from __future__ import annotations

from ..geo import horizontal_m
from ..record import Tick
from .base import Assessment, Verdict, register

DEFAULT_STALE_S = 1.0


def _fresh(age: float | None, stale_s: float) -> bool:
    return age is not None and age <= stale_s


class _Baseline:
    name = "baseline"

    def __init__(self, when_inapplicable: str | Verdict = Verdict.NOT_APPLICABLE,
                 stale_s: float = DEFAULT_STALE_S):
        self.when_inapplicable = Verdict(when_inapplicable)
        if self.when_inapplicable not in (Verdict.NOT_APPLICABLE, Verdict.HEALTHY, Verdict.UNKNOWN):
            raise ValueError("when_inapplicable must be NOT_APPLICABLE, HEALTHY or UNKNOWN")
        self.stale_s = stale_s

    def reset(self) -> None:
        pass

    def _abstain(self, why: str) -> Assessment:
        return Assessment(self.when_inapplicable, False, why)


@register("fix_status")
class FixStatusDetector(_Baseline):
    """FAULT when the receiver reports no 3D fix or too few satellites.

    Applicable whenever the receiver is reporting. It sees denial at once
    and can never see a fault that keeps the fix: that is its known blind
    spot, and why a denial arm is close to tautological for it.
    """

    name = "fix_status"

    def __init__(self, min_fix: int = 3, min_sats: int = 6, **kw):
        super().__init__(**kw)
        self.min_fix = min_fix
        self.min_sats = min_sats

    def update(self, t: Tick) -> Assessment:
        if t.fix_type is None or not _fresh(t.rx_age_s, self.stale_s):
            return self._abstain("receiver not reporting")
        if t.fix_type < self.min_fix:
            return Assessment(Verdict.FAULT, True, f"fix_type {t.fix_type}")
        if t.num_sv is not None and t.num_sv < self.min_sats:
            return Assessment(Verdict.FAULT, True, f"{t.num_sv} satellites")
        return Assessment(Verdict.HEALTHY, True)


@register("ekf_innovation")
class EkfInnovationDetector(_Baseline):
    """ArduPilot's own criterion: EKF horizontal-position test ratio above threshold.

    EKF_STATUS_REPORT.pos_horiz_variance is a normalised innovation test
    ratio; 0.8 is the FS_EKF_THRESH default. Applicable only while the
    receiver has a fix, because without GPS measurements there are no GPS
    innovations to test. That makes denial self-occluding for this check.
    """

    name = "ekf_innovation"

    def __init__(self, threshold: float = 0.8, **kw):
        super().__init__(**kw)
        self.threshold = threshold

    def update(self, t: Tick) -> Assessment:
        if t.ekf_pos_horiz_variance is None or not _fresh(t.ekf_age_s, self.stale_s):
            return self._abstain("no EKF status")
        if t.fix_type is None or t.fix_type < 3 or not _fresh(t.rx_age_s, self.stale_s):
            return self._abstain("no GPS measurements to innovate")
        if t.ekf_pos_horiz_variance > self.threshold:
            return Assessment(Verdict.FAULT, True, f"test ratio {t.ekf_pos_horiz_variance:.2f}")
        return Assessment(Verdict.HEALTHY, True)


@register("raw_fused")
class RawFusedConsistencyDetector(_Baseline):
    """FAULT when the raw receiver position and the fused estimate disagree.

    Judges GPS from the raw receiver stream instead of trusting the
    estimator's output. An estimator that innovation-gates a step keeps its
    fused position near truth while the raw position jumps, and this check
    sees the gap. A slow ramp that the estimator follows produces no gap, so
    this check is blind to it by construction. The coverage map shows both.
    """

    name = "raw_fused"

    def __init__(self, threshold_m: float = 15.0, hold_s: float = 1.0, **kw):
        super().__init__(**kw)
        self.threshold_m = threshold_m
        self.hold_s = hold_s
        self._over_since: float | None = None

    def reset(self) -> None:
        self._over_since = None

    def update(self, t: Tick) -> Assessment:
        have_rx = (t.fix_type is not None and t.fix_type >= 3 and t.rx_lat_deg is not None
                   and t.rx_lon_deg is not None and _fresh(t.rx_age_s, self.stale_s))
        have_est = (t.est_lat_deg is not None and t.est_lon_deg is not None
                    and _fresh(t.est_age_s, self.stale_s))
        if not (have_rx and have_est):
            self._over_since = None
            return self._abstain("raw or fused position unavailable")
        d = horizontal_m(t.est_lat_deg, t.est_lon_deg, t.rx_lat_deg, t.rx_lon_deg)
        if d <= self.threshold_m:
            self._over_since = None
            return Assessment(Verdict.HEALTHY, True, f"{d:.1f} m")
        if self._over_since is None:
            self._over_since = t.t_s
        if t.t_s - self._over_since >= self.hold_s:
            return Assessment(Verdict.FAULT, True, f"{d:.1f} m for {t.t_s - self._over_since:.1f} s")
        return Assessment(Verdict.HEALTHY, True, f"{d:.1f} m, not yet held")


@register("receiver_integrity")
class ReceiverIntegrityDetector(_Baseline):
    """The receiver's own verdict: u-blox spoofing-detection and jamming state.

    Applicable only when the receiver reports a known state. spoofDetState 0
    means "unknown or deactivated" and jammingState 0 means "unknown". Both
    are absence of information, so they make the check inapplicable; they are
    never read as "no spoofing". SITL does not emulate these fields.
    """

    name = "receiver_integrity"

    def __init__(self, spoof_fault_at: int = 2, jam_fault_at: int = 2, **kw):
        super().__init__(**kw)
        self.spoof_fault_at = spoof_fault_at
        self.jam_fault_at = jam_fault_at

    def update(self, t: Tick) -> Assessment:
        spoof_known = t.spoof_state not in (None, 0)
        jam_known = t.jam_state not in (None, 0)
        if not (spoof_known or jam_known):
            return self._abstain("receiver reports no integrity state")
        reasons = []
        if spoof_known and t.spoof_state >= self.spoof_fault_at:
            reasons.append(f"spoofDetState {t.spoof_state}")
        if jam_known and t.jam_state >= self.jam_fault_at:
            reasons.append(f"jammingState {t.jam_state}")
        if reasons:
            return Assessment(Verdict.FAULT, True, ", ".join(reasons))
        return Assessment(Verdict.HEALTHY, True)
