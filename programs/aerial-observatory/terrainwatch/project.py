# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 SWORT LLC
"""The project manifest: which surveys, in which references, compared how.

A project is rejected before any comparison if the surveys cannot be compared:
different coordinate or vertical references, different units, a missing date
or source, mixed survey kinds, or a backend that does not suit the data. The
rejection lists every reason. Nothing is converted or guessed silently.
"""

from __future__ import annotations

import datetime as _dt
import hashlib
import json
import re
from dataclasses import dataclass, field
from pathlib import Path

PROJECT_SCHEMA = "swort.terrain_project/1"
SUPPORTED_UNITS = ("m",)
KINDS = ("dem", "pointcloud")
BACKEND_FOR_KIND = {"dem": "dod", "pointcloud": "m3c2"}
DATA_STATUS = ("real", "synthetic")


class ProjectError(ValueError):
    """The project cannot be processed. ``problems`` lists every reason."""

    def __init__(self, problems: list[str]):
        self.problems = list(problems)
        super().__init__(f"{len(problems)} problem(s):\n  - " + "\n  - ".join(problems))


@dataclass
class Survey:
    id: str
    kind: str
    path: Path
    acquisition_date: str
    source: str
    crs: str
    vertical_reference: str
    units: str
    license: str | None = None
    vertical_uncertainty_m: float | None = None   # 1-sigma, as stated by the provider
    registration_error_m: float | None = None     # point clouds: stated registration error
    sha256: str | None = None
    notes: str | None = None

    @property
    def sort_key(self) -> str:
        return self.acquisition_date


@dataclass
class Project:
    project_id: str
    title: str
    data_status: str
    crs: str
    vertical_reference: str
    units: str
    surveys: list[Survey]
    stable_areas: dict
    assets: dict | None
    comparison: dict
    alignment: dict
    priority_rules: dict | None
    root: Path
    raw: dict = field(repr=False, default_factory=dict)

    @property
    def backend(self) -> str:
        return self.comparison["backend"]

    def intervals(self) -> list[tuple[Survey, Survey]]:
        s = sorted(self.surveys, key=lambda x: x.sort_key)
        return list(zip(s, s[1:]))


def _date_ok(s) -> bool:
    if not isinstance(s, str):
        return False
    if re.fullmatch(r"\d{4}", s):
        return True
    try:
        _dt.date.fromisoformat(s)
        return True
    except ValueError:
        return False


def file_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 16), b""):
            h.update(chunk)
    return h.hexdigest()


def load_project(path: str | Path, *, hash_inputs: bool = True) -> Project:
    """Load and validate a project manifest. Raises ProjectError with all reasons."""
    path = Path(path)
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as e:
        raise ProjectError([f"cannot read project manifest {path}: {e}"]) from e
    root = path.resolve().parent
    problems: list[str] = []

    if raw.get("schema") != PROJECT_SCHEMA:
        problems.append(f"schema must be '{PROJECT_SCHEMA}', got {raw.get('schema')!r}")
    for key in ("project_id", "crs", "vertical_reference", "units", "data_status"):
        if not raw.get(key):
            problems.append(f"project field '{key}' is required")
    if raw.get("data_status") not in DATA_STATUS:
        problems.append(f"data_status must be one of {DATA_STATUS}")
    if raw.get("units") not in SUPPORTED_UNITS:
        problems.append(f"units {raw.get('units')!r} not supported (supported: {SUPPORTED_UNITS}); "
                        "convert before import, nothing is converted silently")

    surveys: list[Survey] = []
    rs = raw.get("surveys")
    if not isinstance(rs, list) or len(rs) < 2:
        problems.append("at least two surveys are required")
        rs = rs if isinstance(rs, list) else []
    seen_ids, seen_dates = set(), set()
    for i, s in enumerate(rs):
        w = f"survey[{i}]"
        if not isinstance(s, dict):
            problems.append(f"{w}: not an object")
            continue
        for key in ("id", "kind", "path", "acquisition_date", "source", "crs", "vertical_reference", "units"):
            if not s.get(key):
                problems.append(f"{w}: '{key}' is required")
        sid = s.get("id")
        if sid in seen_ids:
            problems.append(f"{w}: duplicate survey id {sid!r}")
        seen_ids.add(sid)
        if s.get("kind") not in KINDS:
            problems.append(f"{w}: kind must be one of {KINDS}")
        if not _date_ok(s.get("acquisition_date")):
            problems.append(f"{w}: acquisition_date must be YYYY or YYYY-MM-DD")
        elif s["acquisition_date"] in seen_dates:
            problems.append(f"{w}: acquisition_date {s['acquisition_date']} duplicates another survey; "
                            "surveys cannot be ordered")
        seen_dates.add(s.get("acquisition_date"))
        # Compatibility with the project references: reject, never convert.
        for key in ("crs", "vertical_reference", "units"):
            if s.get(key) and raw.get(key) and s[key] != raw[key]:
                problems.append(f"{w}: {key} {s[key]!r} differs from the project's {raw[key]!r}; "
                                "incompatible surveys are rejected, not converted")
        for key in ("vertical_uncertainty_m", "registration_error_m"):
            v = s.get(key)
            if v is not None and not (isinstance(v, (int, float)) and v >= 0):
                problems.append(f"{w}: {key} must be a non-negative number or null")
        p = (root / s.get("path", "")) if s.get("path") else None
        if p is not None and not p.is_file():
            problems.append(f"{w}: file not found: {s.get('path')}")
        if p is not None and p.is_file() and not problems_for(w, problems):
            surveys.append(Survey(
                id=str(sid), kind=s["kind"], path=p, acquisition_date=s["acquisition_date"],
                source=s["source"], crs=s["crs"], vertical_reference=s["vertical_reference"],
                units=s["units"], license=s.get("license"),
                vertical_uncertainty_m=s.get("vertical_uncertainty_m"),
                registration_error_m=s.get("registration_error_m"), notes=s.get("notes"),
                sha256=file_sha256(p) if hash_inputs else None))

    kinds = {s.get("kind") for s in rs if isinstance(s, dict)}
    if len(kinds) > 1:
        problems.append(f"surveys mix kinds {sorted(k for k in kinds if k)}; one kind per project")

    comparison = dict(raw.get("comparison") or {})
    kind = next(iter(kinds)) if len(kinds) == 1 else None
    if kind in BACKEND_FOR_KIND:
        want = BACKEND_FOR_KIND[kind]
        comparison.setdefault("backend", want)
        if comparison["backend"] != want:
            problems.append(f"backend {comparison['backend']!r} does not suit {kind} surveys (use {want!r})")

    stable = dict(raw.get("stable_areas") or {"mode": "none"})
    if stable.get("mode") not in ("none", "polygons", "outside_polygons"):
        problems.append("stable_areas.mode must be none, polygons or outside_polygons")
    for rel in stable.get("paths", []) if stable.get("mode") != "none" else []:
        if not (root / rel).is_file():
            problems.append(f"stable_areas: file not found: {rel}")

    alignment = dict(raw.get("alignment") or {"method": "none"})
    if alignment.get("method") not in ("none", "vertical_offset", "nuth_kaab"):
        problems.append("alignment.method must be none, vertical_offset or nuth_kaab")
    if alignment.get("method") == "nuth_kaab" and kind != "dem":
        problems.append("alignment 'nuth_kaab' is available for elevation grids only")
    if alignment.get("method") in ("vertical_offset", "nuth_kaab") and stable.get("mode") == "none":
        problems.append("alignment needs declared stable areas; refusing to align without controls "
                        "(alignment must not absorb real movement)")

    assets = raw.get("assets")
    if assets is not None:
        if assets.get("status") not in DATA_STATUS:
            problems.append(f"assets.status must be one of {DATA_STATUS}")
        if not assets.get("path") or not (root / assets["path"]).is_file():
            problems.append(f"assets: file not found: {assets.get('path')}")

    if problems:
        raise ProjectError(problems)
    return Project(
        project_id=raw["project_id"], title=raw.get("title", raw["project_id"]),
        data_status=raw["data_status"], crs=raw["crs"], vertical_reference=raw["vertical_reference"],
        units=raw["units"], surveys=surveys, stable_areas=stable, assets=assets,
        comparison=comparison, alignment=alignment, priority_rules=raw.get("priority_rules"),
        root=root, raw=raw)


def problems_for(prefix: str, problems: list[str]) -> bool:
    return any(p.startswith(prefix + ":") for p in problems)
