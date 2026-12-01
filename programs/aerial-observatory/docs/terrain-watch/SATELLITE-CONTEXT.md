<!-- SPDX-License-Identifier: Apache-2.0 -->
# Satellite context: NASA OPERA products, and what they cannot tell a site owner

**Status of this note.** One primary page was read: the OPERA products overview
at `www.jpl.nasa.gov/go/opera/products/` (accessed 2026-12-01). The per-suite
pages for surface displacement and surface disturbance refused the request
twice (HTTP 403 from the site) and were not read. Statements marked
*(search-level)* come from search-result summaries of NASA and Alaska Satellite
Facility pages that could not be opened here; they need to be confirmed at the
source before anyone relies on them.

No NASA data is used anywhere in Terrain Watch. Nothing here implies NASA
involvement, review or endorsement. Public availability of a NASA product is a
fact about the product, not about this program.

## What OPERA is

OPERA (Observational Products for End-Users from Remote Sensing Analysis) is a
JPL project that turns satellite radar and optical acquisitions into analysis-
ready products. The overview page states that the products are freely
available to the broader community through the NASA archives.

## Products named on the overview page, as read

| Product | Coverage as stated | Input | Spatial resolution as stated | Record start as stated | Release status as stated |
|---|---|---|---|---|---|
| DISP-S1, surface displacement | North America (see note) | Sentinel-1 | 30 m, or about 15 m x 5 m | May 2016 onwards | in production |
| DISP-NI, surface displacement | North America | NISAR | 30 m, or about 5 m x 3.1 or 6.25 m | start of the NISAR validated record | September 2026 |
| VLM-S1, vertical land motion | North America | Sentinel-1 | 100 m (to be determined) | 2019 onwards | April 2028 |
| VLM-NI, vertical land motion | North America | NISAR | 100 m (to be determined) | start of the NISAR validated record | April 2028 |
| DIST-HLS, surface disturbance | near-global | Landsat 8 and 9, Sentinel-2 | 30 m | January 2023 onwards | in production |
| DIST-S1, surface disturbance | near-global | Sentinel-1 | 30 m | March 2026 onwards | March 2026 |
| DSWx-HLS, DSWx-S1, DSWx-NI, surface water extent | near-global | optical, Sentinel-1, NISAR | 30 m | April 2023, September 2024, NISAR validated record | in production, in production, June 2026 |
| CSLC-S1, CSLC-NI, RTC-S1, TROPO | see the page | | | | supporting products |

Note on coverage: the page defines "North America" as the United States and
its territories, Canada within 200 km of the US border, and all mainland
countries from the southern US border to Panama.

**Scheduled is not available.** The dates in the last column are the schedule
printed on the page when it was read. A product listed for a future or recent
date has not been checked for actual availability, granule coverage over any
particular site, or validation status. Before telling a prospect that a product
"covers their site", open the archive and look.

## What a displacement product measures *(search-level)*

- DISP-S1 is described as a 30 m product in HDF5 that measures displacement
  **along the radar line of sight**, built with a combined persistent and
  distributed scatterer approach.
- A "recommended mask" layer is described as carrying quality metrics such as
  temporal coherence and phase similarity; pixels flagged as low quality are
  meant to be excluded.
- A companion static product is described as providing line-of-sight unit
  vectors, the elevation model used in processing and a layover and shadow
  mask.

Exact layer names, units, sign conventions and mask semantics must be taken
from the product specification, which was not read.

## Why the absence of a satellite signal is not the absence of local change

1. **Resolution.** A 30 m cell covers 900 m2. An erosion scar a few metres
   across is a small fraction of one cell.
2. **Radar imagery is not a terrain elevation model.** Interferometric
   displacement is a phase-derived motion of scatterers along the line of
   sight between acquisitions. It is not a repeat measurement of surface
   height. Abrupt removal or deposition of material destroys the coherence the
   method depends on, so the place that changed most is often the place the
   product masks out.
3. **Line of sight.** Motion perpendicular to the look direction, including
   much north-south movement, is weakly observed or not observed.
4. **Masks and coverage.** Vegetation, water, snow, steep slopes in layover or
   shadow and low-coherence ground are masked. A masked pixel is "not
   observed", exactly like a `no_data` cell in Terrain Watch.
5. **Timing.** The record starts when the product says it starts, and a
   product has a latency. An event outside the record, or between usable
   acquisitions, is not in it.
6. **Coverage.** The displacement products are stated for North America only.

So a quiet satellite displacement map over a site is one of three things: no
motion of that kind, motion the geometry cannot see, or ground the product did
not observe. It is context, and it is never evidence that a site is unchanged.

## Use in this program

- **Now:** none. Terrain Watch compares the customer's own surveys.
- **Possible later use, not built:** show a displacement or disturbance product
  beside a site as wide-area context, with its mask and its limits printed
  next to it, and never merged into a Terrain Watch finding.
- **Commercial use and attribution.** NASA's Earth science data policy is
  described *(search-level)* as making data available "fully, openly, and
  without restrictions", with citation of the data requested. That was not
  confirmed at the source here, and it does not extend to commercial satellite
  data that NASA licenses from companies. Confirm the terms and the citation
  for the specific product before building anything on it.

## NASA motion-compensation research: later backlog only

Precise repeat flight lines and motion compensation matter for airborne radar
(see UAVSAR in the research register). That is relevant only if this program
ever operates its own sensor, which the existing-data pilot does not. It stays
on the backlog. No NASA technology is used, no licence has been sought, and
this program makes no claim that any patent licence is required or held.
