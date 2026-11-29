# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 SWORT LLC
import json
from pathlib import Path

import pytest

from gnss_fault_harness import campaign, cli
from gnss_fault_harness.record import Tick, read_flight, write_ticks
from synthetic import flight

ROOT = Path(__file__).resolve().parents[1]


def test_record_round_trip_keeps_none_distinct_from_zero(tmp_path):
    ticks = [Tick(t_s=0.0, fix_type=0, num_sv=None, fault_active=False),
             Tick(t_s=0.1, fix_type=3, num_sv=0, fault_active=None)]
    p = write_ticks(tmp_path / "f.jsonl", {"arm": "x"}, ticks, {"error": None})
    fl = read_flight(p)
    assert fl.header["arm"] == "x" and fl.summary == {"error": None}
    assert fl.ticks[0].num_sv is None and fl.ticks[1].num_sv == 0
    assert fl.ticks[0].fault_active is False and fl.ticks[1].fault_active is None


def test_reader_rejects_bad_records(tmp_path):
    p = tmp_path / "bad.jsonl"
    p.write_text('{"schema":"gfh.tick/1","t_s":0}\n')
    with pytest.raises(ValueError):
        read_flight(p)  # no header
    write_ticks(p, {}, [Tick(t_s=1.0), Tick(t_s=0.5)], {})
    with pytest.raises(ValueError):
        read_flight(p)  # time goes backwards


def test_shipped_campaign_parses_and_is_paired():
    c = campaign.load(ROOT / "campaigns" / "coverage_map.toml")
    assert c.name == "coverage-map-v1" and len(c.sha256) == 64
    assert {a.name for a in c.arms} >= {"nominal", "denial", "step_55m", "ramp_55m_over_20s"}
    assert all(a.fault is None or a.fault.onset_s == c.timing.injection_s for a in c.arms)
    assert len(c.flights) == 4


@pytest.mark.parametrize("bad", [
    {"campaign": {}},
    {"campaign": {"name": "x"}, "arm": [{"name": "a"}]},  # no flights
    {"campaign": {"name": "x"}, "flight": [{"id": 0, "home": "1,2,3"}], "arm": [{"name": "a"}]},
    {"campaign": {"name": "x"}, "flight": [{"id": 0, "home": "1,2,3,4"}],
     "arm": [{"name": "a"}, {"name": "a"}]},
    {"campaign": {"name": "x"}, "timing": {"injection_s": 200.0},
     "flight": [{"id": 0, "home": "1,2,3,4"}], "arm": [{"name": "a"}]},
    {"campaign": {"name": "x"}, "flight": [{"id": 0, "home": "1,2,3,4"}],
     "arm": [{"name": "a", "fault": {"kind": "step"}}]},
])
def test_invalid_campaigns_are_refused(bad):
    with pytest.raises((ValueError, KeyError, TypeError)):
        campaign.parse(bad)


def test_cli_plan(capsys):
    assert cli.main(["plan", str(ROOT / "campaigns" / "coverage_map.toml")]) == 0
    out = capsys.readouterr().out
    assert "9 arms x 4 flights = 36 cells" in out
    assert "ramp_55m_over_20s" in out and "offset=(19.7 N, 19.7 E)" in out


def test_cli_score_on_records(tmp_path, capsys):
    hdr = {"campaign": {"timing": {"arm_time_s": 0.0}}, "flight": {"id": 0}}
    for kind in ("nominal", "denial", "glitch"):
        write_ticks(tmp_path / kind / "flight_0.jsonl", {**hdr, "arm": kind}, flight(kind), {})
    out_json = tmp_path / "scores.json"
    assert cli.main(["score", str(tmp_path), "--detector", "fix_status",
                     "--detector", "raw_fused@threshold_m=15,hold_s=1.0",
                     "--json", str(out_json)]) == 0
    table = capsys.readouterr().out
    assert "fix_status | denial | 1" in table
    res = json.loads(out_json.read_text())
    by = {(f["detector"], f["arm"]): f for f in res["flights"]}
    assert by[("fix_status", "denial")]["detected"] is True
    assert by[("fix_status", "glitch")]["detected"] is False
    assert by[("raw_fused@threshold_m=15,hold_s=1.0", "glitch")]["detected"] is True


def test_cli_score_with_no_records(tmp_path):
    assert cli.main(["score", str(tmp_path)]) == 1
