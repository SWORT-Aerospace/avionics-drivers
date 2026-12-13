# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 SWORT LLC
"""Navigation-quality interface: estimator diagnostics in, ``NavigationQuality`` out.

The adapter passes through what the source reports and says what is missing.
It never names a cause (jamming, spoofing, multipath): diagnostics do not
establish one. ``meets`` applies a configured requirement and is conservative
about absent information: a metric that is not there cannot satisfy a limit.
"""

from __future__ import annotations

from .schemas import NavigationQuality

FRAME = "site-local ENU, origin at the home point"


def from_report(t_s: float, rep: dict | None, source: str, provenance: str) -> NavigationQuality:
    """Build a record from a reported-diagnostics dictionary (any field may be absent)."""
    if rep is None:
        return NavigationQuality(
            t_s=t_s, frame=FRAME, source=source, provenance=provenance, valid=False, age_s=None,
            missing=("age_s: no navigation report received", "h_sigma_m: no navigation report received",
                     "ekf_pos_horiz_variance: no navigation report received",
                     "fix_type: no navigation report received", "num_sv: no navigation report received"))
    missing, vals = [], {}
    for k in ("age_s", "h_sigma_m", "ekf_pos_horiz_variance", "fix_type", "num_sv"):
        v = rep.get(k)
        vals[k] = v
        if v is None:
            missing.append(f"{k}: not provided by {source}")
    have_unc = vals["h_sigma_m"] is not None or vals["ekf_pos_horiz_variance"] is not None
    valid = bool(vals["age_s"] is not None and have_unc and (vals["fix_type"] or 0) >= 2)
    return NavigationQuality(t_s=t_s, frame=FRAME, source=source, provenance=provenance, valid=valid,
                             flags=rep.get("flags"), missing=tuple(missing), **vals)


def meets(nq: NavigationQuality | None, req: dict) -> tuple[bool, list[str]]:
    """Does this record satisfy the configured requirement? Returns (ok, reasons it does not)."""
    if nq is None:
        return False, ["no navigation-quality record"]
    why = []
    if not nq.valid:
        why.append("source reports the estimate as not valid")
    if nq.age_s is None or nq.age_s > req["max_age_s"]:
        why.append(f"freshness {nq.age_s} s exceeds {req['max_age_s']} s or is unknown")
    if nq.fix_type is None or nq.fix_type < req["min_fix_type"]:
        why.append(f"fix type {nq.fix_type} below {req['min_fix_type']} or unknown")
    if nq.h_sigma_m is None and nq.ekf_pos_horiz_variance is None:
        why.append("no uncertainty metric reported")
    if nq.h_sigma_m is not None and nq.h_sigma_m > req["max_h_sigma_m"]:
        why.append(f"reported horizontal accuracy {nq.h_sigma_m:.2f} m exceeds {req['max_h_sigma_m']} m")
    if nq.ekf_pos_horiz_variance is not None and nq.ekf_pos_horiz_variance > req["max_ekf_variance"]:
        why.append(f"estimator variance metric {nq.ekf_pos_horiz_variance:.2f} exceeds {req['max_ekf_variance']}")
    return (not why), why


def meets_for_measurement(nq: NavigationQuality | None, req: dict, fitted_slope: float | None) -> tuple[bool, str]:
    """Is this navigation record good enough for ONE elevation measurement on ground of this slope?

    A horizontal position error moves each range sample sideways; on ground of
    slope s that becomes an elevation error of about s times the error. So a
    reported horizontal accuracy that fails the plain requirement can still be
    acceptable on nearly flat ground, if the source gives an accuracy in
    metres. Anything else that fails (validity, freshness, fix, the estimator
    variance metric) is not rescued: those are not errors in metres.
    """
    ok, why = meets(nq, req)
    if ok:
        return True, "meets the navigation requirement"
    only_sigma = (nq is not None and len(why) == 1 and why[0].startswith("reported horizontal accuracy"))
    if (only_sigma and fitted_slope is not None
            and nq.h_sigma_m <= req["severe_factor"] * req["max_h_sigma_m"]
            and fitted_slope * nq.h_sigma_m <= req["nav_bias_budget_m"]):
        return True, (f"reported accuracy {nq.h_sigma_m:.2f} m on fitted slope {fitted_slope:.3f} predicts "
                      f"{fitted_slope * nq.h_sigma_m:.3f} m, inside the {req['nav_bias_budget_m']} m budget")
    return False, "; ".join(why)


def severe(nq: NavigationQuality | None, req: dict) -> bool:
    """Far outside the requirement: the trigger for asking the flight controller for a contingency."""
    if nq is None or not nq.valid:
        return True
    k = req["severe_factor"]
    return bool((nq.h_sigma_m is not None and nq.h_sigma_m > k * req["max_h_sigma_m"])
                or (nq.ekf_pos_horiz_variance is not None
                    and nq.ekf_pos_horiz_variance > k * req["max_ekf_variance"]))


def source_invalid(nq: NavigationQuality | None) -> bool:
    """The source itself says there is no usable estimate (no report, no fix, or not valid).

    This is the corroborated trigger used from protocol version 2: a large
    reported accuracy number alone is an alarm; the source withdrawing its
    estimate is a different kind of evidence.
    """
    return nq is None or not nq.valid
