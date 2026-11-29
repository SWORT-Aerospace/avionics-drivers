# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 SWORT LLC
"""The ctypes binding must decode exactly what the C tool decodes.

tests/data/sample.ubx at the repository root is the C library's golden
capture; tests/data/sample.jsonl is its independently computed decode. The
binding is checked against that file, so a struct-layout mismatch between
the C headers and capture.py fails here.
"""

import json
from pathlib import Path

import pytest

from gnss_fault_harness import cli
from gnss_fault_harness.capture import UbxLibrary, find_library, read_capture

REPO = Path(__file__).resolve().parents[2]
SAMPLE = REPO / "tests" / "data" / "sample.ubx"
EXPECTED = [json.loads(l) for l in (REPO / "tests" / "data" / "sample.jsonl").read_text().splitlines()]

try:
    find_library()
    HAVE_LIB = True
except FileNotFoundError:
    HAVE_LIB = False

pytestmark = pytest.mark.skipif(not HAVE_LIB, reason="build libswort_avionics.so first (cmake)")


def test_binding_matches_the_c_tools_golden_decode():
    lib = UbxLibrary()
    frames = list(lib.frames(SAMPLE.read_bytes()))
    pvts = [d for c, i, d, _ in frames if (c, i) == (1, 7) and d is not None]
    expected_pvts = [e for e in EXPECTED if e["msg"] == "NAV-PVT"]
    assert len(pvts) == len(expected_pvts) == 2
    for d, e in zip(pvts, expected_pvts):
        assert d.itow_ms == e["itow_ms"] and d.num_sv == e["num_sv"]
        assert d.lat_1e7deg * 1e-7 == pytest.approx(e["lat_deg"], abs=1e-7)
        assert d.lon_1e7deg * 1e-7 == pytest.approx(e["lon_deg"], abs=1e-7)
        assert d.hmsl_mm * 1e-3 == pytest.approx(e["hmsl_m"])
        assert d.vel_d_mm_s * 1e-3 == pytest.approx(e["vel_d_m_s"])
        assert d.p_dop_0p01 * 0.01 == pytest.approx(e["p_dop"])
    rf = [d for c, i, d, _ in frames if (c, i) == (0x0A, 0x38)]
    exp_rf = [e for e in EXPECTED if e["msg"] == "MON-RF"]
    names = ["unknown", "ok", "warning", "critical"]
    for d, e in zip(rf, exp_rf):
        assert d.n_blocks == len(e["blocks"])
        for i, b in enumerate(e["blocks"]):
            assert names[d.blocks[i].jamming_state] == b["jamming_state"]
            assert d.blocks[i].agc_cnt == b["agc_cnt"] and d.blocks[i].jam_ind == b["jam_ind"]
    stats = {k: v for k, v in EXPECTED[-1].items() if k != "msg"}
    assert lib.last_stats == stats


def test_capture_ticks_carry_receiver_integrity_and_no_ground_truth():
    res = read_capture(SAMPLE)
    assert [t.t_s for t in res.ticks] == [0.0, 2.0]
    first, second = res.ticks
    assert first.fix_type == 3 and first.spoof_state is None and first.jam_state is None
    # invalidLlh is set on the second fix, so it is not used as a position.
    assert second.fix_type == 1 and second.rx_lat_deg is None
    assert second.spoof_state == 2 and second.jam_state == 3
    assert all(t.fault_active is None for t in res.ticks)
    assert res.link_stats["checksum_errors"] == 1


def test_cli_capture(capsys):
    assert cli.main(["capture", str(SAMPLE), "--detector", "receiver_integrity"]) == 0
    out = capsys.readouterr().out
    assert "2 NAV-PVT epochs" in out and "no ground truth" in out
    # Two epochs 2 s apart: monitored, not an outage. One applicable (the
    # second, which reports spoofing) and one not (the first, no state yet).
    assert "receiver_integrity | capture | 1 | 4.0 | 0.0 | 2.0 | 0.0 |" in out
