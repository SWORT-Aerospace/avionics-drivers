#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 SWORT LLC
"""Fetch the real two-date Longyearbyen (Svalbard) terrain example.

The data are NOT redistributed in this repository. This script downloads the
exact files, pinned to one commit of the public xdem example-data repository,
and verifies each against a SHA-256 recorded here. A checksum proves the file is
the one this demonstration was run on; it says nothing about the accuracy of
the elevations in it.

    python tools/fetch_longyearbyen.py                  # into data/longyearbyen/
    python tools/fetch_longyearbyen.py --dest SOMEWHERE

Data and licence (as stated by the hosting repository's README):

* DEM_1990.tif, DEM_2009_ref.tif: (c) Norwegian Polar Institute, CC BY 4.0.
  Terrengmodell Svalbard (S0 Terrengmodell), doi:10.21334/NPOLAR.2014.DCE53A47.
  Elevations above mean sea level from stereo aerial photographs, 20 m grid.
* CryoClim_GAO_SJ_1990 / _2010 glacier outlines: (c) Norwegian Polar Institute,
  CC BY 4.0. Konig, Kohler and Nuth (2013), doi:10.21334/NPOLAR.2013.89F430F8.

Hosted (in modified, cropped form) by https://github.com/GlacioHack/xdem-data,
which states that it claims no rights over the data.
"""

from __future__ import annotations

import argparse
import hashlib
import sys
import urllib.request
from pathlib import Path

COMMIT = "ca0e87271925d28928526bbce200162f002d6a93"
BASE = f"https://raw.githubusercontent.com/GlacioHack/xdem-data/{COMMIT}/data/Longyearbyen"

# relative path -> (bytes, sha256), recorded from the download used for the committed results.
FILES = {
    "DEM_1990.tif": (4478402, "c9b0b556021545118492509433865e353b47b98105cf4519d3fb41980304e2c2"),
    "DEM_2009_ref.tif": (4540706, "6180136b56438dc67179b70ce99380ab30fa99cb082b3228659f3fe4cff2650a"),
    "glacier_mask/CryoClim_GAO_SJ_1990.shp": (5361512, "100e8de50ffb6f51653c7d01058ecc96b692e2c58c29372cea62d124aa04f348"),
    "glacier_mask/CryoClim_GAO_SJ_1990.shx": (8756, "f6b39fceeba1943f7860e058afafec037e54d58157b91c172c443c66b1782827"),
    "glacier_mask/CryoClim_GAO_SJ_1990.dbf": (622600, "23bd7045ff6f8538b01ea9ea2067e311ba8e2919ff076d2092fe3a04adea7872"),
    "glacier_mask/CryoClim_GAO_SJ_1990.prj": (401, "228d99c48fb48491aa26f6fd3732051c70d4d0cd578fb21a56297b3678d397ad"),
    "glacier_mask/CryoClim_GAO_SJ_2010.shp": (7622864, "427dc8ad5e96d0b06a5bba0a84cc9d88d19113b30eaa3168fe7961e11437b122"),
    "glacier_mask/CryoClim_GAO_SJ_2010.shx": (13444, "8eccdb6325ecc4e7c20dc669a149faaefc98b6e123c46086e3784557025719b2"),
    "glacier_mask/CryoClim_GAO_SJ_2010.dbf": (1894174, "beff9a53e770cad5f522aa50cb725aac4c76e4c8be3667ae14fa430f74649b20"),
    "glacier_mask/CryoClim_GAO_SJ_2010.prj": (401, "228d99c48fb48491aa26f6fd3732051c70d4d0cd578fb21a56297b3678d397ad"),
}


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 16), b""):
            h.update(chunk)
    return h.hexdigest()


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    here = Path(__file__).resolve().parents[1]
    ap.add_argument("--dest", default=str(here / "data" / "longyearbyen"))
    ap.add_argument("--print-checksums", action="store_true",
                    help="print the observed sizes and SHA-256 instead of verifying")
    a = ap.parse_args()
    dest = Path(a.dest)
    ok = True
    for rel, (size, digest) in FILES.items():
        out = dest / rel
        out.parent.mkdir(parents=True, exist_ok=True)
        if not out.exists():
            req = urllib.request.Request(f"{BASE}/{rel}", headers={"User-Agent": "terrainwatch-fetch"})
            with urllib.request.urlopen(req, timeout=120) as r, out.open("wb") as f:
                f.write(r.read())
        got_size, got = out.stat().st_size, sha256(out)
        if a.print_checksums:
            print(f'    "{rel}": ({got_size}, "{got}"),')
            continue
        good = (digest == got) and (size in (None, got_size))
        ok &= good
        print(f"  {'ok ' if good else 'BAD'} {rel}  {got_size} B  sha256 {got[:16]}...")
    if not a.print_checksums:
        print("all files verified" if ok else "CHECKSUM MISMATCH: do not use these files", file=sys.stderr)
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
