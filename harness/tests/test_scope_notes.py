# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 SWORT LLC
"""A grade earned with faults on one of two receivers must say so."""
from gnss_fault_harness.scorecard import scope_notes_for


def test_single_receiver_has_no_scope_note():
    assert scope_notes_for({"family": "ardupilot-sim-gps1"}) == []


def test_two_receivers_with_faults_on_the_first_only_is_flagged():
    notes = scope_notes_for({"second_receiver": True, "fault_receivers": "first"})
    assert len(notes) == 1 and "receiver 1 of 2" in notes[0]
    # A header written before the field existed is treated as "first".
    assert scope_notes_for({"second_receiver": True})


def test_two_receivers_with_faults_on_both_is_not_flagged():
    assert scope_notes_for({"second_receiver": True, "fault_receivers": "all"}) == []
