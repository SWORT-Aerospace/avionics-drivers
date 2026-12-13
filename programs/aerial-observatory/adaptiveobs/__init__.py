# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 SWORT LLC
"""SWORT Adaptive Observatory: integrated adaptive-observation demonstrator.

SIMULATION AND REPLAY ONLY. Nothing here commands an aircraft.

Two halves that must stay apart:

* operational side (``schemas``, ``pod``, ``navquality``, ``constraints``,
  ``planner``, ``coordinator``): what would run on a science module and its
  ground segment. It sees instrument frames and reported navigation quality.
* evaluation side (``evalharness``): holds simulator truth, generates the
  frames, scores the mission. The operational side never imports it; a test
  enforces that.
"""

__version__ = "0.1.0"
