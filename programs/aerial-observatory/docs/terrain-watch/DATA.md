<!-- SPDX-License-Identifier: Apache-2.0 -->
# Data provenance and licensing

Terrain Watch redistributes **no survey data**. The repository holds the code,
the project manifests, a download script with checksums, summary results and
screenshots. `programs/aerial-observatory/data/` is git-ignored.

## The real example: Longyearbyen area, Svalbard, 1990 and 2009

| | |
|---|---|
| What | Two elevation models of the same area and two glacier-outline layers |
| Sensor and processing | Stereo aerial photographs, processed by the provider into elevation models. Both models were taken as delivered; this repository did no photogrammetry |
| Dates | 1990 and 2009 (only the year is known here) |
| Grid | 20 m cells, 985 rows x 1332 columns, about 19.7 km x 26.6 km |
| Horizontal reference | EPSG:25833 (ETRS89 / UTM zone 33N), read from the files and matching the declared value |
| Vertical reference | "height above mean sea level", as stated by the source; the datum is not further specified |
| Units | metres |
| Stated accuracy | none accompanies the files; the pipeline therefore estimates a detection limit from stable ground and does not use a provider figure |
| File sizes | `DEM_1990.tif` 4,478,402 bytes; `DEM_2009_ref.tif` 4,540,706 bytes; outlines 15.5 MB in total |
| Owner | (c) Norwegian Polar Institute |
| Licence | Creative Commons Attribution 4.0 International (CC BY 4.0) |
| Elevation models | Norwegian Polar Institute (2014). Terrengmodell Svalbard (S0 Terrengmodell). doi:10.21334/NPOLAR.2014.DCE53A47 |
| Glacier outlines | Konig, M., Kohler, J. and Nuth, C. (2013). Glacier Area Outlines, Svalbard. Norwegian Polar Institute. doi:10.21334/NPOLAR.2013.89F430F8 |
| Where this copy comes from | `github.com/GlacioHack/xdem-data`, directory `data/Longyearbyen/`, pinned to commit `ca0e87271925d28928526bbce200162f002d6a93`. That repository states the files are cropped and modified copies and that it claims no rights over them |
| Accessed | 2026-12-01 |

**Licence basis and its limit.** The CC BY 4.0 statement is taken from the
README of the hosting repository, read on 2026-12-01. The Norwegian Polar
Institute's own data pages could not be opened from this environment (network
policy), so the licence was not re-confirmed at the original source. Before any
commercial reuse of the files themselves, confirm the licence at the two DOIs
above. CC BY 4.0 requires attribution and an indication of changes; the
attribution above and the "cropped copy" note are carried into every
`findings.json` and review page produced from these files.

**Which survey is the reference.** The hosting repository names the 2009 model
as its reference model. This pipeline does not treat either survey as true: it
reports residuals on stable ground and, when co-registration is requested,
moves a resampled copy of the earlier survey, leaving both originals untouched.

### Get the data and check it

```sh
python programs/aerial-observatory/tools/fetch_longyearbyen.py
```

The script downloads ten files and verifies each against a recorded size and
SHA-256, for example:

```
DEM_1990.tif      c9b0b556021545118492509433865e353b47b98105cf4519d3fb41980304e2c2
DEM_2009_ref.tif  6180136b56438dc67179b70ce99380ab30fa99cb082b3228659f3fe4cff2650a
```

All ten checksums are in
[`tools/fetch_longyearbyen.py`](../../tools/fetch_longyearbyen.py). A checksum
shows the file is the one these results were produced from. It does not show
that the elevations are accurate.

### What is synthetic in the real example

- **The asset line** (`examples/longyearbyen/synthetic_asset.geojson`,
  `SYN-LINE-1`) is invented. It represents no road, pipeline, power line or
  other infrastructure. It exists so the asset-association step can be shown,
  and every page and export that uses it says so.
- **Nothing else.** No elevation, date or outline was altered or invented, and
  no third acquisition was manufactured.

## The real point-cloud no-change test: Leilani Estates area, Hawaii, 2019

| Item | Value |
|---|---|
| Source | U.S. Geological Survey 3D Elevation Program, collection `HI_Volcano_B1_2019` |
| Access | public bucket `usgs-lidar-public` (Entwine point tiles), no account needed |
| Licence | U.S. Government work, public domain |
| Status | real |
| Extent | 1 km square, UTM zone 5N (EPSG:32605), reprojected from EPSG:3857 by the fetch tool |
| Points kept | ground class only, 29,119,310 |
| In Git | no. The clouds are about 29 million points and stay out of the repository |

Fetch and prepare (about 1 GB of downloads):

```bash
cd programs/aerial-observatory
python tools/fetch_usgs_ept.py --collection HI_Volcano_B1_2019 \
    --lon -154.9110 --lat 19.4610 --half-size-m 500 --utm-epsg 32605 \
    --classes 2 --out data/leilani/2019_ground.laz
python tools/prepare_leilani_null_test.py
terrain run examples/leilani_null/project.json --out data/runs/leilani_null
```

The two "surveys" are one campaign split by GPS timestamp into flight days.
They are not a repeat survey. See VALIDATION.md section 6.

## Synthetic data

`terrain demo-synthetic` and the acceptance matrix generate their inputs on the
fly (`terrainwatch/synth.py`, fixed seeds). Every such project declares
`"data_status": "synthetic"`, and the review page and the exports carry that
status. Synthetic results are not survey results.

## Data that was sought and not obtained

| Sought | Why | Outcome |
|---|---|---|
| A real multi-date point-cloud pair (AHK rock glacier, Winiwarter et al. 2021, doi:10.11588/data/XHYB10, CC BY 4.0) | To run the M3C2 backend on real clouds | Not obtained. heiDATA and Zenodo are blocked by this environment's network policy, and attaching the `3dgeo-heidelberg/py4dgeo-test-data` repository was declined by the session's permission checks. No workaround was attempted |
| A third real acquisition of the Longyearbyen site | To run the three-date history on real data | Not available in the pinned source. None was manufactured |
| A real erosion or deposition site near real infrastructure | To match the pilot's change category | Not found in a reachable, clearly licensed form |

Also sought on 2026-12-13 and not obtained:

- A real repeat lidar pair over the same ground. `HI_Hawaii_Island_2017` was
  tried against `HI_Volcano_B1_2019` at Leilani Estates and at the Kilauea
  summit. The 2017 collection returned no points in either box.

## Third-party software

Terrain Watch calls these packages and does not copy their source. Each keeps
its own licence, which this repository's Apache-2.0 licence does not override.

| Package | Used for | Licence |
|---|---|---|
| py4dgeo 1.2.1 | M3C2 point-cloud comparison | MIT |
| xdem 0.2.3 (optional `coreg` extra) | Nuth and Kaab co-registration of elevation grids | Apache-2.0 |
| rasterio | GeoTIFF reading, rasterising, reprojection of support layers | BSD-3-Clause |
| laspy, lazrs | LAS and LAZ reading and writing | BSD-2-Clause, MIT |
| pyshp | shapefile reading | MIT |
| numpy, scipy | arrays, connected components, filters | BSD-3-Clause |

CloudCompare (GPL) was evaluated as the M3C2 implementation and **not** used:
the packaged version available here is an old desktop build, and py4dgeo
provides the same algorithm as a library with a licence that fits. Results from
this pipeline are therefore not "CloudCompare results"; they are py4dgeo M3C2
results and are labelled that way.
