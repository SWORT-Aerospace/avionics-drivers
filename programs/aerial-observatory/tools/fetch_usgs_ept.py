#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 SWORT LLC
"""Fetch one area of a public USGS 3DEP lidar collection from its Entwine (EPT) index.

The data are NOT redistributed in this repository. This script reads the public
bucket ``usgs-lidar-public`` (USGS 3D Elevation Program; U.S. Government work,
public domain), keeps the points inside a small box, converts horizontal
coordinates from the index's Web Mercator to a metric UTM zone, and writes one
LAZ file plus a manifest listing every node file read with its SHA-256.

    python tools/fetch_usgs_ept.py --collection HI_Volcano_B1_2019 \
        --lon -154.9110 --lat 19.4610 --half-size-m 500 --utm-epsg 32605 \
        --classes 2 --out data/leilani/2019_ground.laz

Web Mercator distances are stretched by 1/cos(latitude) (6% at 19.5 degrees),
which is why the box is defined and the output written in UTM. Elevations are
passed through unchanged; the vertical reference is whatever the collection
used and must be read from the collection's own metadata, not assumed.

Needs laspy with a LAZ backend, numpy and pyproj.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import sys
import urllib.request
from pathlib import Path

import laspy
import numpy as np
from pyproj import Transformer

BASE = "https://usgs-lidar-public.s3.amazonaws.com"
GPS_EPOCH_OFFSET = 1_000_000_000      # adjusted standard GPS time, as these collections store it
GPS_UNIX_DELTA = 315_964_800          # 1980-01-06 in Unix seconds (leap seconds ignored: dates only)


def get(url: str) -> bytes:
    for attempt in range(4):
        try:
            with urllib.request.urlopen(url, timeout=120) as r:
                return r.read()
        except Exception:  # noqa: BLE001 - bounded retry, then re-raise
            if attempt == 3:
                raise
    raise RuntimeError("unreachable")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[1])
    ap.add_argument("--collection", required=True)
    ap.add_argument("--lon", type=float, required=True)
    ap.add_argument("--lat", type=float, required=True)
    ap.add_argument("--half-size-m", type=float, default=500.0)
    ap.add_argument("--utm-epsg", type=int, required=True)
    ap.add_argument("--max-depth", type=int, default=99)
    ap.add_argument("--classes", help="comma-separated LAS classes to keep, e.g. 2 for ground (default: all)")
    ap.add_argument("--other-every", type=int, default=25,
                    help="with --classes: also write every Nth point of the other classes to <out>_other.laz")
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)

    root = f"{BASE}/{a.collection}"
    ept = json.loads(get(f"{root}/ept.json"))
    if ept["srs"].get("horizontal") != "3857" or ept["dataType"] != "laszip":
        print("unexpected index: need EPSG:3857 laszip", file=sys.stderr)
        return 2
    to_utm = Transformer.from_crs(3857, a.utm_epsg, always_xy=True)
    to_merc = Transformer.from_crs(4326, 3857, always_xy=True)
    ll_utm = Transformer.from_crs(4326, a.utm_epsg, always_xy=True)
    cx, cy = ll_utm.transform(a.lon, a.lat)
    box = (cx - a.half_size_m, cy - a.half_size_m, cx + a.half_size_m, cy + a.half_size_m)
    mx, my = to_merc.transform(a.lon, a.lat)
    pad = a.half_size_m * 1.2 / np.cos(np.radians(a.lat))
    mbox = (mx - pad, my - pad, mx + pad, my + pad)

    b = ept["bounds"]
    side = b[3] - b[0]

    def overlaps(d, x, y):
        s = side / 2 ** d
        return not (b[0] + (x + 1) * s < mbox[0] or b[0] + x * s > mbox[2]
                    or b[1] + (y + 1) * s < mbox[1] or b[1] + y * s > mbox[3])

    hier = json.loads(get(f"{root}/ept-hierarchy/0-0-0-0.json"))
    todo, nodes = [(0, 0, 0, 0)], []
    while todo:
        d, x, y, z = todo.pop()
        key = f"{d}-{x}-{y}-{z}"
        n = hier.get(key)
        if n is None or not overlaps(d, x, y) or d > a.max_depth:
            continue
        if n == -1:
            hier.update(json.loads(get(f"{root}/ept-hierarchy/{key}.json")))
            n = hier[key]
        if n > 0:
            nodes.append(key)
        for i in range(8):
            todo.append((d + 1, 2 * x + (i & 1), 2 * y + ((i >> 1) & 1), 2 * z + ((i >> 2) & 1)))

    keep_classes = None if a.classes is None else {int(c) for c in a.classes.split(",")}

    def load(key):
        raw = get(f"{root}/ept-data/{key}.laz")
        las = laspy.read(io.BytesIO(raw))
        ux, uy = to_utm.transform(np.asarray(las.x), np.asarray(las.y))
        cls = np.asarray(las.classification)
        inside = (ux >= box[0]) & (ux <= box[2]) & (uy >= box[1]) & (uy <= box[3])
        keep = inside if keep_classes is None else inside & np.isin(cls, list(keep_classes))
        other = np.zeros(len(cls), bool)
        if keep_classes is not None:
            other[np.flatnonzero(inside & ~keep)[::max(1, a.other_every)]] = True

        def take(m):
            return np.column_stack([ux[m], uy[m], np.asarray(las.z)[m], cls[m].astype(float),
                                    np.asarray(las.gps_time)[m]]).astype("float64")
        info = {"node": key, "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
                "points_inside_box": int(inside.sum()), "points_kept": int(keep.sum())}
        return info, take(keep), take(other)

    from concurrent.futures import ThreadPoolExecutor
    parts, others, files = [], [], []
    with ThreadPoolExecutor(max_workers=a.workers) as ex:
        for k, (info, kept, other) in enumerate(ex.map(load, sorted(nodes))):
            files.append(info)
            if len(kept):
                parts.append(kept)
            if len(other):
                others.append(other)
            if k % 100 == 0:
                print(f"  node {k + 1} of {len(nodes)}", file=sys.stderr, flush=True)
    pts = np.vstack(parts)
    dest = Path(a.out)
    dest.parent.mkdir(parents=True, exist_ok=True)

    def write(arr, path):
        hdr = laspy.LasHeader(point_format=1, version="1.2")
        hdr.scales = (0.01, 0.01, 0.01)
        hdr.offsets = (round(cx), round(cy), 0.0)
        out = laspy.LasData(hdr)
        out.x, out.y, out.z = arr[:, 0], arr[:, 1], arr[:, 2]
        out.classification = arr[:, 3].astype(np.uint8)
        out.gps_time = arr[:, 4]
        out.write(str(path))

    write(pts, dest)
    other_name = None
    if keep_classes is not None and others:
        other_path = dest.with_name(dest.stem + "_other.laz")
        write(np.vstack(others), other_path)
        other_name = other_path.name
    t = pts[:, 4][pts[:, 4] != 0] + GPS_EPOCH_OFFSET + GPS_UNIX_DELTA
    days = np.unique((t // 86400).astype("int64")).astype("datetime64[D]")
    classes, counts = np.unique(pts[:, 3].astype(int), return_counts=True)
    manifest = {
        "collection": a.collection, "source": root, "index_srs": ept["srs"],
        "license": "U.S. Geological Survey 3D Elevation Program; U.S. Government work, public domain",
        "box_utm": [round(v, 2) for v in box], "utm_epsg": a.utm_epsg, "centre_lon_lat": [a.lon, a.lat],
        "classes_kept": "all" if keep_classes is None else sorted(keep_classes),
        "other_classes_file": other_name, "other_classes_every_nth": a.other_every if other_name else None,
        "points_inside_box_all_classes": int(sum(f["points_inside_box"] for f in files)),
        "points": int(len(pts)), "class_counts": {int(c): int(n) for c, n in zip(classes, counts)},
        "acquisition_days_from_point_timestamps": [str(d) for d in days],
        "output": dest.name, "output_sha256": hashlib.sha256(dest.read_bytes()).hexdigest(),
        "nodes_read": len(files), "node_files": files,
    }
    dest.with_suffix(".manifest.json").write_text(json.dumps(manifest, indent=1) + "\n", encoding="utf-8")
    print(json.dumps({k: manifest[k] for k in ("collection", "points", "class_counts",
                                               "acquisition_days_from_point_timestamps", "nodes_read")}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
