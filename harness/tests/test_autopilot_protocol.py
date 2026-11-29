# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 SWORT LLC
"""The live loop, end to end, against the protocol test double.

These tests prove the harness's MAVLink side works: connection, parameter
table, writes confirmed by readback, mode change, arming, takeoff, velocity
commands, tick construction, fault parameters reaching the receiver stream,
ground truth in the record, and scoring the result. They prove nothing about
ArduPilot's behaviour, which only tests/test_sitl.py against a real binary
can show.
"""

import math
import socket

import pytest

pytest.importorskip("pymavlink")

from fake_autopilot import M_PER_DEG, FakeAutopilot  # noqa: E402

from gnss_fault_harness import campaign  # noqa: E402
from gnss_fault_harness.autopilot import AutopilotError, Link, fly  # noqa: E402
from gnss_fault_harness.campaign import Arm  # noqa: E402
from gnss_fault_harness.detectors import RawFusedConsistencyDetector  # noqa: E402
from gnss_fault_harness.faults import Fault  # noqa: E402
from gnss_fault_harness.metrics import score  # noqa: E402
from gnss_fault_harness.record import read_flight  # noqa: E402

DOUBLE = {"binary": "test-double", "binary_sha256": None, "launch_style": "test-double"}


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def small_campaign():
    return campaign.parse({
        "campaign": {"name": "protocol-test"},
        "timing": {"arm_time_s": 5.0, "injection_s": 25.0, "end_s": 40.0},
        "flight": [{"id": 0, "home": "-35.363261,149.165230,584,353"}],
        "arm": [{"name": "nominal"}],
    })


@pytest.fixture
def double(request):
    family = getattr(request, "param", "current")
    port = free_port()
    ap = FakeAutopilot(port, family=family)
    ap.start()
    yield ap, port
    ap.stop()


def test_step_fault_end_to_end(double, tmp_path):
    ap, port = double
    c = small_campaign()
    arm = Arm("step_55m", Fault("step", onset_s=25.0, amplitude_m=55.7))
    link = Link(f"tcp:127.0.0.1:{port}", connect_timeout_s=15)
    out = tmp_path / "step.jsonl"
    summary = fly(link, c, arm, c.flights[0], out, DOUBLE, wall_timeout_s=90)
    assert summary["error"] is None, summary

    # harness settings reached the autopilot and were read back
    assert ap.params["FS_THR_ENABLE"][0] == 0 and ap.params["FS_EKF_THRESH"][0] == 10.0
    fl = read_flight(out)
    assert fl.header["autopilot"]["family"] == "ardupilot-sim-gps1"
    assert fl.header["autopilot"]["has_jamming"] is True
    assert fl.header["simulated"] is True

    # the pilot flew before the fault
    assert summary["airborne_at_s"] is not None and summary["airborne_at_s"] < 25.0
    assert any(m[1] == "GUIDED" for m in summary["mode_changes"])

    # the fault reached the receiver: raw minus truth matches the command
    inj = summary["injection"]
    assert inj["rx_minus_truth_m_median_before"] == pytest.approx(0.0, abs=0.5)
    assert inj["rx_minus_truth_m_median_during"] == pytest.approx(55.7, abs=0.5)
    lat_deg = 55.7 * math.cos(math.radians(45)) / M_PER_DEG
    assert ap.params["SIM_GPS1_GLTCH_X"][0] == pytest.approx(lat_deg, rel=1e-5)
    assert inj["params_readback"]["SIM_GPS1_GLTCH_X"] == pytest.approx(lat_deg, rel=1e-5)

    # ground truth follows the schedule
    before = [t for t in fl.ticks if t.t_s < 25.0]
    during = [t for t in fl.ticks if t.t_s >= 25.0]
    assert before and during and fl.ticks[-1].t_s >= 40.0
    assert not any(t.fault_active for t in before) and all(t.fault_active for t in during)

    # and the record scores: the double's estimator rejects a 55 m innovation,
    # so the raw/fused check must fire
    s = score(RawFusedConsistencyDetector(), fl, arm_time_s=c.timing.arm_time_s)
    assert s.detected and s.latency_s < 2.0


@pytest.mark.parametrize("double", ["legacy"], indirect=True)
def test_legacy_family_denial(double, tmp_path):
    ap, port = double
    c = small_campaign()
    arm = Arm("denial", Fault("denial", onset_s=25.0))
    link = Link(f"tcp:127.0.0.1:{port}", connect_timeout_s=15)
    summary = fly(link, c, arm, c.flights[0], tmp_path / "d.jsonl", DOUBLE, wall_timeout_s=90)
    assert summary["error"] is None, summary
    fl = read_flight(tmp_path / "d.jsonl")
    assert fl.header["autopilot"]["family"] == "ardupilot-legacy-sim-gps"
    assert ap.params["SIM_GPS_DISABLE"][0] == 1.0
    late = [t for t in fl.ticks if t.t_s >= 27.0]
    assert late and all(t.fix_type == 1 for t in late)


@pytest.mark.parametrize("double", ["legacy"], indirect=True)
def test_unsupported_fault_is_refused_before_flying(double, tmp_path):
    _, port = double
    c = small_campaign()
    link = Link(f"tcp:127.0.0.1:{port}", connect_timeout_s=15)
    with pytest.raises(AutopilotError, match="cannot simulate jamming"):
        fly(link, c, Arm("jam", Fault("jamming", onset_s=25.0)), c.flights[0],
            tmp_path / "j.jsonl", DOUBLE, wall_timeout_s=30)
    assert not (tmp_path / "j.jsonl").exists()
