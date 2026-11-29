# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 SWORT LLC
"""Against a REAL ArduPilot SITL binary. Skipped unless one is supplied.

    GFH_SITL_BINARY=/path/to/ardupilot/build/sitl/bin/arducopter \\
    GFH_SITL_DEFAULTS=/path/to/ardupilot/Tools/autotest/default_params/copter.parm \\
    pytest -m sitl

This is the only test that says anything about ArduPilot itself: that the
probe finds the parameter family, that the vehicle arms and flies under the
harness's pilot, and that a commanded glitch reaches the receiver stream at
the commanded size.
"""

import os
from pathlib import Path

import pytest

pytest.importorskip("pymavlink")

from gnss_fault_harness import campaign  # noqa: E402
from gnss_fault_harness.autopilot import Link, SitlProcess, fly  # noqa: E402
from gnss_fault_harness.campaign import Arm  # noqa: E402
from gnss_fault_harness.faults import Fault  # noqa: E402

BINARY = os.environ.get("GFH_SITL_BINARY")
DEFAULTS = os.environ.get("GFH_SITL_DEFAULTS")
EEPROM = os.environ.get("GFH_SITL_EEPROM")

pytestmark = [pytest.mark.sitl,
              pytest.mark.skipif(not BINARY, reason="set GFH_SITL_BINARY to a real ArduCopter SITL")]


def test_glitch_reaches_the_receiver_on_a_real_autopilot(tmp_path):
    c = campaign.parse({
        "campaign": {"name": "sitl-smoke"},
        "timing": {"arm_time_s": 20.0, "injection_s": 60.0, "end_s": 80.0},
        "autopilot": {"speedup": 5.0},
        "flight": [{"id": 0, "home": "-35.363261,149.165230,584,353"}],
        "arm": [{"name": "nominal"}],
    })
    sitl = SitlProcess(Path(BINARY), tmp_path / "sitl", c.flights[0].home, 5.0,
                       defaults=DEFAULTS and Path(DEFAULTS), eeprom=EEPROM and Path(EEPROM))
    sitl.start()
    try:
        link = Link(sitl.url)
        summary = fly(link, c, Arm("step", Fault("step", onset_s=60.0, amplitude_m=55.7)),
                      c.flights[0], tmp_path / "step.jsonl", sitl.identity())
    finally:
        sitl.stop()
    assert summary["error"] is None, summary
    assert summary["airborne_at_s"] is not None and summary["airborne_at_s"] < 60.0
    assert summary["injection"]["rx_minus_truth_m_median_during"] == pytest.approx(55.7, rel=0.1)
