# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 SWORT LLC
import pytest

from gnss_fault_harness.detectors import (Assessment, EkfInnovationDetector, FixStatusDetector,
                                          RawFusedConsistencyDetector, ReceiverIntegrityDetector,
                                          Verdict, load_detector, registry)
from gnss_fault_harness.metrics import (FlightScore, assess, monitored_by, score_flight,
                                        summarize)
from gnss_fault_harness.record import Tick
from synthetic import flight

H, F, NA = Verdict.HEALTHY, Verdict.FAULT, Verdict.NOT_APPLICABLE


def run(det, ticks, arm_time=0.0):
    return score_flight(ticks, assess(det, ticks), detector=det.name,
                        monitored=monitored_by(arm_time))


def test_four_quantities_by_hand():
    # 10 ticks at 1 s. Fault from t=4. Verdicts and applicability chosen so
    # every quantity has a distinct, hand-countable value.
    ticks = [Tick(t_s=float(i), armed=True, fault_active=i >= 4) for i in range(10)]
    a = [Assessment(H, True), Assessment(F, True), Assessment(H, False), Assessment(NA, False),
         Assessment(H, True), Assessment(H, False), Assessment(H, False), Assessment(F, True),
         Assessment(H, True), Assessment(NA, False)]
    s = score_flight(ticks, a, detector="d", monitored=monitored_by(0.0), max_dt_s=1.5)
    assert s.monitored_s == 10.0
    assert s.t_na_s == 5.0       # ticks 2, 3, 5, 6, 9
    assert s.t_uh_s == 3.0       # ticks 2, 5, 6
    assert s.fault_s == 6.0      # ticks 4..9
    assert s.t_fh_s == 4.0       # ticks 4, 5, 6, 8
    assert s.t_sofh_s == 2.0     # ticks 5, 6
    assert s.false_alarm_s == 1.0  # tick 1
    assert s.onset_s == 4.0 and s.detected and s.latency_s == 3.0  # first FAULT at 7


def test_monitored_window_and_gaps():
    ticks = [Tick(t_s=0.0, armed=False), Tick(t_s=1.0, armed=True), Tick(t_s=2.0, armed=True),
             Tick(t_s=10.0, armed=True), Tick(t_s=11.0, armed=True)]
    a = [Assessment(H, True)] * 5
    s = score_flight(ticks, a, detector="d", monitored=monitored_by(1.5), max_dt_s=1.5)
    # t=0 disarmed and t=1 before arm time are excluded; the 8 s outage after
    # t=2 is a gap, not healthy time.
    assert s.gap_s == 8.0
    assert s.monitored_s == 2.0
    assert s.has_ground_truth is False and s.t_fh_s is None and s.detected is None


def test_gap_threshold_adapts_to_the_record_rate():
    # A 1 Hz receiver capture is not an outage; a 10 s hole in it is.
    ticks = [Tick(t_s=float(t)) for t in (0, 1, 2, 3, 13, 14)]
    s = score_flight(ticks, [Assessment(H, True)] * 6, detector="d", monitored=monitored_by(0))
    assert s.gap_s == 10.0 and s.monitored_s == 5.0
    # At 10 Hz the floor applies: a 0.6 s hole is an outage.
    ticks = [Tick(t_s=round(0.1 * i, 3)) for i in range(5)] + [Tick(t_s=1.0)]
    s = score_flight(ticks, [Assessment(H, True)] * 6, detector="d", monitored=monitored_by(0))
    assert s.gap_s == pytest.approx(0.6)


def test_denial_self_occludes_the_ekf_check_but_a_glitch_never_does():
    """The research finding the four-way split exists to show."""
    naive = EkfInnovationDetector(when_inapplicable="HEALTHY")
    den = run(naive, flight("denial"))
    gli = run(naive, flight("glitch"))
    assert den.t_sofh_s == pytest.approx(20.0, abs=0.11)  # all of the fault time
    assert den.t_fh_s == den.t_sofh_s
    assert gli.t_sofh_s == 0.0                            # A = 1 throughout
    assert gli.t_fh_s == pytest.approx(20.0, abs=0.11)    # but healthy and wrong
    # The abstaining variant removes unsupported-healthy time, not blindness.
    honest = run(EkfInnovationDetector(), flight("denial"))
    assert honest.t_uh_s == 0.0 and honest.t_fh_s == 0.0 and not honest.detected


def test_raw_fused_sees_the_glitch_after_its_hold_time():
    s = run(RawFusedConsistencyDetector(threshold_m=15.0, hold_s=1.0), flight("glitch"))
    assert s.detected and s.latency_s == pytest.approx(1.0, abs=0.11)
    assert s.false_alarm_s == 0.0
    nom = run(RawFusedConsistencyDetector(), flight("nominal"))
    assert nom.false_alarm_s == 0.0 and nom.detected is None


def test_fix_status_sees_denial_at_once_and_never_the_glitch():
    assert run(FixStatusDetector(), flight("denial")).latency_s == 0.0
    g = run(FixStatusDetector(), flight("glitch"))
    assert not g.detected and g.t_fh_s == pytest.approx(20.0, abs=0.11)


def test_receiver_integrity_treats_unknown_as_no_information():
    d = ReceiverIntegrityDetector()
    assert d.update(Tick(t_s=0, spoof_state=0)).verdict is NA      # unknown: not "no spoofing"
    assert d.update(Tick(t_s=0)).applicable is False
    assert d.update(Tick(t_s=0, spoof_state=1)).verdict is H
    assert d.update(Tick(t_s=0, spoof_state=2)).verdict is F
    assert d.update(Tick(t_s=0, spoof_state=1, jam_state=3)).verdict is F
    assert d.update(Tick(t_s=0, jam_state=1)).verdict is H


def test_stale_inputs_make_checks_inapplicable():
    t = Tick(t_s=0, fix_type=3, num_sv=10, rx_age_s=5.0)
    assert FixStatusDetector().update(t).applicable is False


def test_registry_and_plugin_loading():
    assert {"fix_status", "ekf_innovation", "raw_fused", "receiver_integrity"} <= set(registry())
    d = load_detector("gnss_fault_harness.detectors.baselines:FixStatusDetector", min_sats=4)
    assert d.min_sats == 4
    with pytest.raises(KeyError):
        load_detector("no_such_detector")
    with pytest.raises(ValueError):
        EkfInnovationDetector(when_inapplicable="FAULT")


def test_summary_uses_flights_as_the_unit():
    scores = [run(FixStatusDetector(), flight("denial")) for _ in range(5)]
    s = summarize(scores, seed=1)
    assert s["n_flights"] == 5
    assert s["detected"] == {"k": 5, "n": 5, "rate": 1.0, "wilson95": s["detected"]["wilson95"]}
    lo, hi = s["detected"]["wilson95"]
    assert 0.5 < lo < 1.0 and hi == 1.0
    assert s["t_fh_s"]["ci95"] == (0.0, 0.0)
    assert summarize([scores[0]])["t_fh_s"]["ci95"] is None  # one flight: no interval


def test_assessments_must_match_ticks():
    with pytest.raises(ValueError):
        score_flight([Tick(t_s=0)], [], detector="d", monitored=monitored_by(0))
