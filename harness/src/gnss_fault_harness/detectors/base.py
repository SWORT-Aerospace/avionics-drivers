# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 SWORT LLC
"""The detector interface.

A detector consumes ticks in time order, one call per tick, and returns an
``Assessment`` of the GNSS-fault hypothesis at that tick. It must be causal:
it may use the current tick and everything before it, nothing after. The
scorer feeds each flight from a fresh ``reset()``.

An assessment carries two separate facts:

* ``verdict``: what the detector *says*: HEALTHY, FAULT, UNKNOWN or
  NOT_APPLICABLE.
* ``applicable``: whether the detector's test *had evidence* at this tick.

They are separate because real monitors often say HEALTHY when they have no
evidence at all. The metrics measure exactly that gap, so a detector must
report ``applicable`` honestly even when its verdict does not. The verdict
vocabulary follows ISO/IEC 9646-1 conformance verdicts (PASS, FAIL,
INCONCLUSIVE, INAPPLICABLE) under monitor-oriented names.

Third-party detectors (for example the CSIA trust layer's adapter) plug in
by import path: ``gfh score --detector package.module:ClassName``.
"""

from __future__ import annotations

import importlib
from dataclasses import dataclass
from enum import Enum
from typing import Callable, Protocol, runtime_checkable

from ..record import Tick


class Verdict(str, Enum):
    HEALTHY = "HEALTHY"
    FAULT = "FAULT"
    UNKNOWN = "UNKNOWN"
    NOT_APPLICABLE = "NOT_APPLICABLE"


@dataclass(frozen=True)
class Assessment:
    verdict: Verdict
    applicable: bool
    detail: str | None = None


@runtime_checkable
class Detector(Protocol):
    name: str

    def reset(self) -> None: ...

    def update(self, tick: Tick) -> Assessment: ...


_REGISTRY: dict[str, Callable[..., Detector]] = {}


def register(name: str):
    def deco(cls):
        _REGISTRY[name] = cls
        return cls

    return deco


def registry() -> dict[str, Callable[..., Detector]]:
    return dict(_REGISTRY)


def load_detector(spec: str, **kwargs) -> Detector:
    """A built-in name (``fix_status``) or an import path (``pkg.mod:Class``)."""
    if ":" in spec:
        module, _, attr = spec.partition(":")
        factory = getattr(importlib.import_module(module), attr)
    elif spec in _REGISTRY:
        factory = _REGISTRY[spec]
    else:
        raise KeyError(f"unknown detector {spec!r}; built-ins are {sorted(_REGISTRY)}")
    det = factory(**kwargs)
    if not isinstance(det, Detector):
        raise TypeError(f"{spec} does not implement the Detector protocol (name, reset, update)")
    return det
