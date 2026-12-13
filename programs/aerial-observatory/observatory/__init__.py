# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 SWORT LLC
"""SWORT Aerial Observatory (PROVISIONAL NAME): observation-data foundation.

A small, honest demonstration of the data workflow behind a repeated-observation
business: import a documented observation set, validate it, preserve the raw
inputs, keep measured / derived / simulated / unavailable distinct, compare a
baseline against a follow-up, and emit asset-linked change records whose
evidence and limitations are explicit.

This is NOT the resilience kit, and it does not depend on it. It is also not a
flight system and not a detector trained on real imagery: the bundled fixtures
are clearly labelled SIMULATED, and nothing here should be read as a flight
result or a validated detection performance.
"""

__version__ = "0.0.1"
