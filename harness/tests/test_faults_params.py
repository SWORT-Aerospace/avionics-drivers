# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 SWORT LLC
import math

import pytest

from gnss_fault_harness.faults import NOMINAL, Fault, Knobs, knobs_at, truth_at
from gnss_fault_harness.params import (CURRENT, LEGACY, METRES_PER_DEGREE, ParamMap,
                                       UnsupportedAutopilot, changed)


def test_ground_truth_is_the_schedule():
    f = Fault("ramp", onset_s=60, end_s=90, amplitude_m=100, slew_s=20)
    assert not f.active(59.999)
    assert f.active(60.0)          # present from onset, while still 0 m
    assert f.offset_ne_m(60.0) == (0.0, 0.0)
    assert f.active(89.999)
    assert not f.active(90.0)
    assert truth_at(None, 70) is False
    assert knobs_at(None, 70) == NOMINAL


def test_ramp_and_step_offsets():
    ramp = Fault("ramp", onset_s=10, amplitude_m=100, slew_s=20, bearing_deg=90)
    n, e = ramp.offset_ne_m(20)  # half way
    assert n == pytest.approx(0, abs=1e-9) and e == pytest.approx(50)
    assert ramp.offset_ne_m(100) == pytest.approx((0, 100), abs=1e-9)
    step = Fault("step", onset_s=10, amplitude_m=55.7, bearing_deg=45)
    n, e = step.offset_ne_m(10)
    assert math.hypot(n, e) == pytest.approx(55.7)
    assert n == pytest.approx(e)


def test_knobs_per_kind():
    assert Fault("denial", 5).knobs(6) == Knobs(gps_enabled=False)
    assert Fault("link_loss", 5, byte_loss_pct=20).knobs(6) == Knobs(byte_loss_pct=20)
    assert Fault("constellation", 5, num_sats=4).knobs(6) == Knobs(num_sats=4)
    assert Fault("jamming", 5).knobs(6) == Knobs(jamming=True)
    assert Fault("denial", 5, end_s=8).knobs(9) == NOMINAL  # restored after end


@pytest.mark.parametrize("kwargs", [
    dict(kind="glitch", onset_s=1),
    dict(kind="step", onset_s=1),                       # no amplitude
    dict(kind="step", onset_s=1, amplitude_m=5, slew_s=3),
    dict(kind="ramp", onset_s=1, amplitude_m=5),        # no slew
    dict(kind="link_loss", onset_s=1, byte_loss_pct=0),
    dict(kind="denial", onset_s=-1),
    dict(kind="denial", onset_s=5, end_s=5),
    dict(kind="denial", onset_s=float("nan")),
])
def test_invalid_faults_are_refused(kwargs):
    with pytest.raises(ValueError):
        Fault(**kwargs)


def test_from_dict_rejects_unknown_fields_and_applies_default_onset():
    assert Fault.from_dict({"kind": "denial"}, default_onset_s=60).onset_s == 60
    with pytest.raises(ValueError):
        Fault.from_dict({"kind": "denial", "onset": 60})


def _table(fam):
    names = list(fam.required()) + ([fam.jam] if fam.jam else [])
    t = {n: 0.0 for n in names}
    t[fam.num_sats] = 10.0
    return t


def test_probe_picks_family_from_available_names():
    cur = ParamMap.probe(_table(CURRENT), home_lat_deg=-35.36)
    assert cur.family is CURRENT and cur.has_jamming
    leg = ParamMap.probe(_table(LEGACY), home_lat_deg=-35.36)
    assert leg.family is LEGACY and not leg.has_jamming and not leg.supports("jamming")
    with pytest.raises(UnsupportedAutopilot):
        ParamMap.probe({"SIM_GPS1_ENABLE": 1.0}, 0.0)


def test_current_family_param_values():
    pm = ParamMap.probe(_table(CURRENT), home_lat_deg=60.0)  # cos(60) = 0.5
    # North and east chosen to give different degree values, so a swapped
    # latitude/longitude mapping cannot pass.
    p = pm.to_params(Knobs(gps_enabled=False, offset_n_m=111.318845, offset_e_m=11.1318845,
                           byte_loss_pct=20, num_sats=4, jamming=True))
    assert p["SIM_GPS1_ENABLE"] == 0.0
    assert p["SIM_GPS1_GLTCH_X"] == pytest.approx(0.001, rel=1e-6)   # latitude
    assert p["SIM_GPS1_GLTCH_Y"] == pytest.approx(0.0002, rel=1e-6)  # longitude, at cos 0.5
    assert p["SIM_GPS1_BYTELOS"] == 20.0 and p["SIM_GPS1_NUMSATS"] == 4.0
    assert p["SIM_GPS1_JAM"] == 1.0
    nominal = pm.to_params(NOMINAL)
    assert nominal["SIM_GPS1_ENABLE"] == 1.0 and nominal["SIM_GPS1_NUMSATS"] == 10.0
    assert nominal["SIM_GPS1_JAM"] == 0.0


def test_legacy_family_inverts_the_gps_switch_and_has_no_jamming():
    pm = ParamMap.probe(_table(LEGACY), home_lat_deg=0.0)
    assert pm.to_params(Knobs(gps_enabled=False))["SIM_GPS_DISABLE"] == 1.0
    assert pm.to_params(NOMINAL)["SIM_GPS_DISABLE"] == 0.0
    with pytest.raises(UnsupportedAutopilot):
        pm.to_params(Knobs(jamming=True))


def test_metres_per_degree_is_ardupilots_constant():
    # libraries/AP_Math/definitions.h: LATLON_TO_M 0.011131884502145034 (per 1e-7 deg)
    assert METRES_PER_DEGREE == pytest.approx(111318.84502145034)


def test_changed_sends_only_differences():
    a = {"X": 1.0, "Y": 2.0}
    assert changed(None, a) == a
    assert changed(a, {"X": 1.0, "Y": 3.0}) == {"Y": 3.0}
    assert changed(a, dict(a)) == {}
