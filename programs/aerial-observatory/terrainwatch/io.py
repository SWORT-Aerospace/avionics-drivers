# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 SWORT LLC
"""Readers and gridding. Originals are opened read-only and never modified.

Missing values are NaN, never zero. A file whose coordinate reference differs
from the one declared for it is refused rather than reprojected: a survey is
evidence, and it is compared as delivered or not at all. Support layers (mask
polygons, asset geometry) are not measurements; those may be reprojected, and
the reprojection is recorded.
"""

from __future__ import annotations

import json
import struct
import zlib
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from .project import ProjectError


@dataclass(frozen=True)
class Grid:
    """A north-up regular grid. (x0, y0) is the outer corner of the top-left cell."""
    x0: float
    y0: float
    cell: float
    nrows: int
    ncols: int
    crs: str

    @property
    def shape(self) -> tuple[int, int]:
        return (self.nrows, self.ncols)

    @property
    def cell_area(self) -> float:
        return self.cell * self.cell

    def affine(self):
        from rasterio.transform import Affine
        return Affine(self.cell, 0.0, self.x0, 0.0, -self.cell, self.y0)

    def x_centers(self) -> np.ndarray:
        return self.x0 + (np.arange(self.ncols) + 0.5) * self.cell

    def y_centers(self) -> np.ndarray:
        return self.y0 - (np.arange(self.nrows) + 0.5) * self.cell

    def bounds(self) -> tuple[float, float, float, float]:
        return (self.x0, self.y0 - self.nrows * self.cell, self.x0 + self.ncols * self.cell, self.y0)

    def to_dict(self) -> dict:
        return {"x0": self.x0, "y0": self.y0, "cell_m": self.cell, "nrows": self.nrows,
                "ncols": self.ncols, "crs": self.crs}


def _same_crs(a: str, b) -> bool:
    from rasterio.crs import CRS
    try:
        return CRS.from_user_input(a) == (b if isinstance(b, CRS) else CRS.from_user_input(b))
    except Exception:
        return False


def read_dem(path: Path, declared_crs: str) -> tuple[np.ndarray, Grid]:
    """Read a single-band elevation grid as float64 with NaN for no-data."""
    import rasterio
    with rasterio.open(path) as ds:
        problems = []
        if ds.crs is None:
            problems.append(f"{path.name}: file carries no coordinate reference")
        elif not _same_crs(declared_crs, ds.crs):
            problems.append(f"{path.name}: file CRS {ds.crs} differs from declared {declared_crs}")
        t = ds.transform
        if abs(t.b) > 1e-9 or abs(t.d) > 1e-9 or abs(abs(t.a) - abs(t.e)) > 1e-9 or t.e > 0:
            problems.append(f"{path.name}: grid must be north-up with square cells")
        if problems:
            raise ProjectError(problems)
        z = ds.read(1).astype("float64")
        if ds.nodata is not None:
            z[z == ds.nodata] = np.nan
        z[~np.isfinite(z)] = np.nan
        return z, Grid(float(t.c), float(t.f), float(t.a), ds.height, ds.width, declared_crs)


def read_pointcloud(path: Path) -> tuple[np.ndarray, str | None]:
    """Read XYZ points (N x 3 float64) from .las/.laz or whitespace/comma text.

    Returns the points and the CRS found in the file, if any (None when the file
    does not carry one, which is common; the declared CRS then stands unverified).
    """
    suffix = path.suffix.lower()
    if suffix in (".las", ".laz"):
        import laspy
        las = laspy.read(str(path))
        pts = np.column_stack([np.asarray(las.x), np.asarray(las.y), np.asarray(las.z)]).astype("float64")
        crs = None
        try:
            parsed = las.header.parse_crs()
            crs = None if parsed is None else parsed.to_string()
        except Exception:
            crs = None
    elif suffix in (".xyz", ".txt", ".csv"):
        delim = "," if suffix == ".csv" else None
        pts = np.loadtxt(path, delimiter=delim, usecols=(0, 1, 2), ndmin=2).astype("float64")
        crs = None
    else:
        raise ProjectError([f"{path.name}: unsupported point-cloud format {suffix!r} "
                            "(supported: .las .laz .xyz .txt .csv)"])
    if pts.ndim != 2 or pts.shape[1] != 3 or len(pts) == 0:
        raise ProjectError([f"{path.name}: no XYZ points read"])
    if not np.isfinite(pts).all():
        raise ProjectError([f"{path.name}: contains non-finite coordinates"])
    return np.ascontiguousarray(pts), crs


EDGE_TOL = 1e-3   # fraction of a cell: absorbs coordinate quantisation at the site edge


def grid_for_points(clouds: list[np.ndarray], cell: float, crs: str) -> Grid:
    """A grid covering the union of the clouds, snapped to the cell size.

    Coordinates stored in LAS/LAZ are quantised, so a point can sit a fraction
    of a millimetre outside the true site edge. Overshoot smaller than
    ``EDGE_TOL`` of a cell does not add a row or column.
    """
    xmin = min(float(c[:, 0].min()) for c in clouds)
    xmax = max(float(c[:, 0].max()) for c in clouds)
    ymin = min(float(c[:, 1].min()) for c in clouds)
    ymax = max(float(c[:, 1].max()) for c in clouds)
    x0 = np.floor(xmin / cell + EDGE_TOL) * cell
    y0 = np.ceil(ymax / cell - EDGE_TOL) * cell
    ncols = max(1, int(np.ceil((xmax - x0) / cell - EDGE_TOL)))
    nrows = max(1, int(np.ceil((y0 - ymin) / cell - EDGE_TOL)))
    return Grid(float(x0), float(y0), float(cell), nrows, ncols, crs)


def _cell_index(f: np.ndarray, n: int) -> np.ndarray:
    """Floor to a cell index, folding points within EDGE_TOL of either edge back in."""
    i = np.floor(f).astype(np.int64)
    i[(i == n) & (f <= n + EDGE_TOL)] = n - 1
    i[(i == -1) & (f >= -EDGE_TOL)] = 0
    return i


def bin_points(pts: np.ndarray, grid: Grid) -> tuple[np.ndarray, np.ndarray]:
    """Per-cell point count and median elevation (NaN where a cell has no points)."""
    col = _cell_index((pts[:, 0] - grid.x0) / grid.cell, grid.ncols)
    row = _cell_index((grid.y0 - pts[:, 1]) / grid.cell, grid.nrows)
    ok = (col >= 0) & (col < grid.ncols) & (row >= 0) & (row < grid.nrows)
    idx = row[ok] * grid.ncols + col[ok]
    z = pts[ok, 2]
    count = np.bincount(idx, minlength=grid.nrows * grid.ncols).reshape(grid.shape)
    zmed = np.full(grid.nrows * grid.ncols, np.nan)
    if idx.size:
        order = np.lexsort((z, idx))
        idx_s, z_s = idx[order], z[order]
        starts = np.flatnonzero(np.r_[True, idx_s[1:] != idx_s[:-1]])
        lens = np.diff(np.r_[starts, idx_s.size])
        mid_lo = starts + (lens - 1) // 2
        mid_hi = starts + lens // 2
        zmed[idx_s[starts]] = 0.5 * (z_s[mid_lo] + z_s[mid_hi])
    return count, zmed.reshape(grid.shape)


def read_geometries(path: Path, target_crs: str, bounds: tuple | None = None) -> tuple[list[dict], dict]:
    """Read polygons/lines/points from a shapefile or GeoJSON into ``target_crs``.

    Returns (features, info). Each feature is {"geometry": GeoJSON-like dict,
    "properties": dict}. ``info`` records the source CRS and whether the layer
    was reprojected. These are support layers, not measurements.
    """
    from rasterio.crs import CRS
    from rasterio.warp import transform_geom, transform_bounds
    feats: list[dict] = []
    suffix = path.suffix.lower()
    if suffix == ".shp":
        import shapefile
        prj = path.with_suffix(".prj")
        if not prj.is_file():
            raise ProjectError([f"{path.name}: shapefile has no .prj; its CRS is unknown"])
        src = CRS.from_wkt(prj.read_text())
        sf = shapefile.Reader(str(path))
        names = [f[0] for f in sf.fields[1:]]
        want = None
        if bounds is not None:
            want = bounds if _same_crs(target_crs, src) else transform_bounds(
                CRS.from_user_input(target_crs), src, *bounds, densify_pts=21)
        for i in range(len(sf)):
            shp = sf.shape(i)
            if want is not None and hasattr(shp, "bbox") and len(shp.bbox) == 4:
                b = shp.bbox
                if b[2] < want[0] or b[0] > want[2] or b[3] < want[1] or b[1] > want[3]:
                    continue
            feats.append({"geometry": shp.__geo_interface__,
                          "properties": dict(zip(names, sf.record(i)))})
    elif suffix in (".geojson", ".json"):
        doc = json.loads(path.read_text(encoding="utf-8"))
        declared = doc.get("swort_crs")
        if not declared:
            raise ProjectError([f"{path.name}: GeoJSON must declare its CRS in a top-level "
                                "'swort_crs' member (for example \"EPSG:25833\")"])
        src = CRS.from_user_input(declared)
        for f in doc.get("features", []):
            feats.append({"geometry": f["geometry"], "properties": f.get("properties") or {}})
    else:
        raise ProjectError([f"{path.name}: unsupported geometry format {suffix!r}"])

    reprojected = not _same_crs(target_crs, src)
    if reprojected:
        dst = CRS.from_user_input(target_crs)
        for f in feats:
            f["geometry"] = transform_geom(src, dst, f["geometry"])
    info = {"file": path.name, "source_crs": src.to_string(), "target_crs": target_crs,
            "reprojected": reprojected, "features_used": len(feats)}
    return feats, info


def rasterize(features: list[dict], grid: Grid, all_touched: bool = False) -> np.ndarray:
    """Boolean mask of the cells covered by the given geometries."""
    from rasterio.features import rasterize as _rasterize
    shapes = [(f["geometry"], 1) for f in features if f.get("geometry")]
    if not shapes:
        return np.zeros(grid.shape, dtype=bool)
    return _rasterize(shapes, out_shape=grid.shape, transform=grid.affine(), fill=0,
                      all_touched=all_touched, dtype="uint8").astype(bool)


def png_rgb(rgb: np.ndarray) -> bytes:
    """Encode an H x W x 3 uint8 array as a PNG (standard library only)."""
    h, w, _ = rgb.shape
    raw = b"".join(b"\x00" + rgb[i].tobytes() for i in range(h))

    def chunk(tag: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(raw, 6)) + chunk(b"IEND", b""))
