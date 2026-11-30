# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 SWORT LLC
"""SWORT GNSS Resilience Kit.

Attacks an aircraft's GNSS input on a real autopilot in SITL (or a bench
interposer), measures how far the attack physically pushes the vehicle, and
grades its resilience against a frozen scenario suite. The low-level fault
engine (``gfh``) also supports detector-agnostic scoring for the advanced path.
"""

__version__ = "0.3.0"
