# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 SWORT LLC
"""SWORT Terrain Watch (provisional): repeat-survey terrain change, with evidence.

Compares two or more dated terrain surveys of the same site and produces
candidate changes that an engineer can inspect, each with its measurement
limits. Two comparison backends, named for what they are:

* ``m3c2`` -- the published M3C2 point-cloud distance (Lague, Brodu and Leroux,
  2013), computed by the open-source **py4dgeo** library. This package does not
  reimplement M3C2; it adapts py4dgeo.
* ``dod`` -- elevation-grid differencing ("DEM of difference") for gridded
  surface models. A bounded alternative; it is **not** equivalent to a full 3D
  surface comparison.

Neither backend, and nothing else here, predicts failure, assesses engineering
risk, or certifies anything. Proximity to an asset is reported as proximity.
"""

__version__ = "0.1.0"
PROCESSING_VERSION = "terrainwatch/0.1"
