<!-- SPDX-License-Identifier: Apache-2.0 -->
# Research sources and transfer analysis

Primary sources read for this program, with what transfers to a small/medium
civilian survey-UAV business and what does not. Pages were fetched from this
environment on the access date shown; NASA mission facts are public-domain, and
vendor pages are treated as vendor claims.

**Two parts.** Sources S1 to S8 were gathered for the original airborne concept.
Sources T1 to T9 were gathered for Terrain Watch (milestone 3) and are in their
own section at the end, together with corrections to six statements in the
first part that claimed more than their source supports.

**"NASA-quality"** here means: traceable requirements, disciplined measurement,
calibration, stated uncertainty, verification, and honest readiness reporting.
It does **not** mean NASA affiliation, endorsement, or aerospace styling. This
program claims none of the former agencies' involvement.

## Source register

| # | Source | Type | Accessed | Status |
|---|---|---|---|---|
| S1 | NASA Global Hawk platform (CASEI) | Gov, reference | 2026-12-01 | read |
| S2 | NASA HS3 campaign (CASEI) | Gov, reference | 2026-12-01 | read |
| S3 | NASA/JPL UAVSAR technology | Gov, reference | 2026-12-01 | read |
| S4 | NASA NISAR mission overview | Gov, reference | 2026-12-01 | read |
| S5 | NASA/JPL SWOT mission | Gov, reference | 2026-12-01 | read |
| S6 | Fugro / WPD vegetation case study | Vendor case | 2026-12-01 | read (vendor claims) |
| S7 | ICEYE Flood Insights | Vendor page | 2026-12-01 | read (vendor claims) |
| S8 | User "XTECH Interceptor" paper | Supplied material | - | **MISSING / not provided** |

URLs: S1 `impact.earthdata.nasa.gov/casei/platform/GH/`; S2
`impact.earthdata.nasa.gov/casei/campaign/HS3/`; S3 `uavsar.jpl.nasa.gov/technology/`;
S4 `science.nasa.gov/mission/nisar/mission-overview/`; S5
`www.jpl.nasa.gov/missions/surface-water-and-ocean-topography-swot/`; S6
`www.fugro.com/expertise/case-studies/digitalising-western-power-distribution-s-vegetation-management`;
S7 `www.iceye.com/solutions/insurance/flood-insights`.

**S8 is not available.** The XTECH Interceptor paper was not supplied in the
conversation or the repository. Its contents have not been read and are not
summarised or invented here. If provided, it will be added to this register.
Status re-checked on 2026-12-13: still missing; see
`adaptive-observatory/INTERCEPTOR-METHODS.md`.

---

## S1 - NASA Global Hawk (CASEI)

- **Mission & measurements:** high-altitude, long-endurance research, mainly
  ocean/hurricane and severe-storm science.
- **Platform role:** uncrewed aircraft (Northrop Grumman). Page states max flight
  duration 30 h, max altitude 65,000 ft, max payload 1,900 lb.
- **Sensors & processing:** atmospheric remote sensors and in-situ instruments,
  e.g. Cloud Physics Lidar, Scanning HIS sounder, AVAPS dropsondes, HIRAD and
  HAMSR radiometers, HIWRAP Ka/Ku Doppler radar, lightning package.
- **Calibration/validation:** not detailed on this platform page (instrument
  pages give per-instrument accuracies, e.g. S-HIS 0.2 K radiance accuracy).
- **Transfers:** the *concept* of long-endurance airborne observation, and the
  instrument-level discipline (stated resolutions, accuracies, sampling).
- **Does not transfer:** the vehicle. A 65,000 ft / 30 h / 1,900 lb military-
  derived UAV is a different engineering, cost and regulatory class from a
  small/medium commercial survey UAV. Treat as inspiration, not a template.
- **Spec vs demonstrated:** the airframe limits are design maxima; the aircraft
  and instruments are demonstrated/flown.

## S2 - NASA HS3 campaign (CASEI)

- **Mission & measurements:** Hurricane and Severe Storm Sentinel, studying
  hurricane intensification; three deployments 2012-2014 over the Gulf of Mexico
  and Subtropical Atlantic; part of Earth Venture Suborbital. Campaign DOI
  10.5067/HS3/DATA101.
- **Platform role:** two Global Hawk UAS, AV-1 ("overstorm") and AV-6
  ("environmental").
- **Transfers:** a strong CONOPS idea - **split roles** (one platform over the
  event, one on the environment) and a **pre / during / post** observation
  structure. This program's "pre-event baseline / event monitoring / post-event
  survey" modes echo it.
- **Does not transfer:** Global Hawk vehicles and atmospheric-profiling payloads;
  this program maps terrain and infrastructure, not storm thermodynamics.
- **Spec vs demonstrated:** HS3 is a completed, archived campaign (demonstrated).

## S3 - NASA/JPL UAVSAR (most transferable)

- **Mission & measurements:** airborne radar for earthquakes, volcanoes,
  vegetation, hydrology, ice, with emergency-response potential. L-band
  repeat-pass InSAR observes surface deformation, vegetation structure, soil
  moisture, levee health, oil spill, flooding; P-band (AirMOSS) subsurface /
  sub-canopy; Ka-band (GLISTIN-A) single-pass InSAR topography.
- **Platform role:** flies on a Gulfstream-III jet **with a precision autopilot
  that flies the same path within 10 m (33 ft)** - repeat-pass interferometry
  depends on that flight-line precision.
- **Sensors & processing:** polarimetric (PolSAR) and repeat-pass InSAR products
  that "show changes in the earth over time".
- **Calibration/validation:** "careful calibration of the radar is required in
  order to produce image brightnesses and polarimetric phases that are accurate
  enough to derive physically meaningful products."
- **Transfers:** (1) **Flight-line precision as a measurement enabler** for
  repeat-pass radar interferometry specifically. It is a condition for that
  method to work, **not a measure of how accurate the resulting product is**
  (see Correction C2). SWORT's resilience kit tests how a vehicle behaves when
  navigation is disturbed; it does not provide flight-line precision.
  (2) **Change-over-time via repeat observation** - the core of our product.
  (3) **Calibration is a prerequisite for meaningful products**, carried into
  our requirements and ConOps.
- **Does not transfer:** the SAR instrument and the G-III jet. A UAVSAR-class
  radar needs an aircraft, power and mass that a small/medium survey UAV does not
  have. A SAR payload for this program would be a much smaller, lower-performance
  unit (see HARDWARE-TRADE-STUDY), not UAVSAR.
- **Spec vs demonstrated:** UAVSAR is an operational, demonstrated instrument
  (page last updated 2018-06-01).

## S4 - NASA NISAR (concept, not vehicle)

- **Mission & measurements:** dual-frequency SAR satellite, L-band (24 cm) and
  S-band (9.4 cm), observing change in land, water, vegetation, glaciers and ice
  every 12 days (exact repeat; ~6-day average), 3-year baseline. SAR collects
  regardless of cloud or sunlight. Products include calibrated terrain-corrected
  amplitude, complex SAR, InSAR interferograms for **centimetre-scale**
  displacement plus coherence, pixel offsets for **metre-scale** displacement,
  and soil moisture at 200 m.
- **Platform role:** a satellite (orbital). L-band global; S-band over India and
  cal/val sites.
- **Calibration/validation:** extensive Cal/Val in the first five months of
  science operations; annual Cal/Val campaigns; reprocessing when needed.
- **Transfers (concepts only):** InSAR change/deformation products; **SAR's
  cloud- and night-penetrating, all-weather observation** as the reason severe-
  weather response favours radar over optical; repeat-cycle cadence thinking;
  disciplined Cal/Val.
- **Does not transfer:** orbital capability. A satellite's global, 12-day,
  spaceborne vantage **cannot** come from an atmospheric UAV. The honest framing
  is complementary: satellites give cadence and global coverage; airborne gives
  on-demand, higher-resolution, local detail where and when a customer needs it.
- **Spec vs demonstrated:** NISAR launched 2025-07-30 and entered Science
  Operations in early January 2026 (demonstrated existence and operation);
  product performance figures are still being refined through Cal/Val.

## S5 - NASA/JPL SWOT (concept, not vehicle)

- **Mission & measurements:** first global survey of surface water; how lakes,
  rivers, reservoirs and the ocean change over time; at least 90% of the globe,
  revisit at least every 21 days. Instruments: nadir altimeter and a Ka-band
  radar interferometer (KaRIn). Launched 2022-12-16; type "Orbiter"; NASA/CNES
  with CSA and UK Space Agency.
- **Transfers (concepts only):** water-surface change monitoring - rivers,
  coastline, flood, drainage - as a repeat-observation product; and the 21-day
  revisit shows precisely why **on-demand airborne complements satellite
  cadence** for time-critical local events.
- **Does not transfer:** an orbital Ka-band interferometer. Global water
  topography is a spacecraft measurement.
- **Spec vs demonstrated:** SWOT is operating (demonstrated since 2022).

## S6 - Fugro / Western Power Distribution (vendor case; our closest product analogue)

- **Mission & measurements (vendor-stated):** modernising WPD's vegetation
  management using lidar in Fugro ROAMES, a virtual-world asset-management
  product, to find "critical clearance issues such as growing clearances and
  vegetation intrusions". WPD serves 8 million customers over 55,500 km² in the
  UK.
- **Platform/data role:** WPD **modified their own helicopters** with a digital
  camera, a lidar system and computing power, collected lidar regularly, and sent
  it to Fugro for processing and publishing.
- **Sensors & processing:** lidar point clouds processed with largely automated
  routines on AWS into a 3D virtual world with clearance analytics; ~10-20 TB raw
  per campaign; analytics generated within 2-3 weeks; WPD's own business rules
  integrated into the analytics.
- **Calibration/validation:** not detailed on the page.
- **Transfers (strong, product level):** this is almost exactly our first product
  - **clearance / encroachment change over repeat surveys, prioritised by the
  customer's business rules, delivered as analytics (not raw data), in weeks.**
  It also confirms a real utility buys this kind of service.
- **Does not transfer / cautions:** Fugro is an established, large-scale provider
  with a mature product and a helicopter-fleet data source and TB-scale
  pipelines; it is a **benchmark/competitor**, not a UAV template. The headline
  efficiency gain (5-year to a "**projected** 4-year" maintenance cycle) is a
  vendor/customer claim, and "projected".
- **Vendor claim vs demonstrated:** the deployment is demonstrated; the cycle-
  time improvement is projected; "quickly and at scale" is marketing language.

## S7 - ICEYE Flood Insights (vendor page; storm-response analogue)

- **Mission & measurements (vendor-stated):** "world's first global &
  always-on" flood data utility for insurers and emergency management; flood
  depth, extent and duration within hours of a flood peak; maximum extent and
  depth mapped "at the building level".
- **Platform/data role:** a **satellite constellation** ("world's largest
  constellation of cloud-penetrating satellites", vendor claim); SAR sees through
  darkness and cloud; a meteorology team tasks satellites when risk thresholds
  are met; flood extent updated every 6 hours.
- **Sensors & processing:** synthesises SAR with terrain, gauge and social data;
  rolling 24-hour forecasts; integrates into GIS, claims and underwriting
  systems.
- **Transfers (concept, product level):** storm-response mapping as a service -
  depth/extent/duration, a before/during/after lifecycle, **threshold-triggered
  tasking**, and integration into customer systems. These shape our storm-
  response product and ConOps.
- **Does not transfer / cautions:** ICEYE's value comes from a **satellite
  constellation** giving persistent, global, 6-hour revisit. A single UAV cannot
  match that revisit or coverage. The honest airborne niche is **on-demand,
  higher-resolution local detail** for a specific corridor or asset set, not
  global persistence. Revisit and coverage are the binding constraints.
- **Vendor claim vs demonstrated:** the superlatives ("world's first/largest",
  "within hours") are vendor claims; the Storm Babet (UK, Oct 2023) example is a
  vendor-reported demonstration.

## Decisions these sources influenced

- **Entry market = corridor monitoring (S6-led), storm response as an added
  service (S7-informed).** *Superseded as the entry by DECISION 0004.* See
  COMMERCIAL-MODEL for the original criteria.
- **SAR is the right sensor for all-weather/night response (S3, S4), but a
  UAV-class SAR is a later research payload, not day one (S3 vehicle caution).**
- **Airborne complements, does not replace, satellite cadence (S4, S5, S7).**
- **Flight-line precision is a requirement of repeat-pass radar interferometry
  (S3).** It is not a requirement of comparing existing surveys, and it is not
  evidence of measurement accuracy (Correction C2).
- **Repeat observation + calibration + explicit change evidence are core (S3,
  S4, S6).**

---

# Part 2 - Terrain Watch sources (milestone 3)

Research for this milestone was bounded to six named sources and a small number
of searches. **Five of the six pages could not be opened from this
environment**: the network policy refuses the hosts. Each was tried by direct
request, four of them also once through the session's page-fetch tool, and
then left. Nothing was done to widen network access.

Evidence levels used below:

- **read**: the page itself was fetched and read here.
- **search-level**: only search-result titles and summaries were seen. Useful
  for locating a source and for a first indication; not sufficient for a claim
  about what the source says in detail. Confirm at the source before relying
  on it.
- **prior knowledge**: stated from general knowledge of the published method,
  flagged as such, and not re-verified here.

| # | Source | Accessed | Level | Decision it supports |
|---|---|---|---|---|
| T1 | CloudCompare wiki, M3C2 plugin (`cloudcompare.org/doc/wiki/index.php/PluginM3C2`) | 2026-12-01 | **not readable** (host refused); search-level | M3C2 reports a distance uncertainty and a significance flag per core point, so a pipeline can carry both. CloudCompare itself was not adopted (see `terrain-watch/DATA.md`) |
| T2 | Lague, Brodu and Leroux (2013), "Accurate 3D comparison of complex topography with terrestrial laser scanner: Application to the Rangitikei canyon (N-Z)", ISPRS J. Photogramm. Remote Sens. 82, 10-26 | 2026-12-01 | **not readable** (host refused); search-level plus prior knowledge | Choice of M3C2 for point clouds; the detection limit combines local roughness, point count **and a registration error term** that the user must supply. That is why the pipeline takes registration error from independent checkpoints and never from point count alone |
| T3 | Winiwarter, Anders, Czerwonka-Schroder and Hofle (2023), "Full four-dimensional change analysis of topographic point cloud time series using Kalman filtering", Earth Surf. Dynam. 11, 593-613, doi:10.5194/esurf-11-593-2023, CC BY 4.0 | 2026-12-01 | **not readable** (host refused); search-level | Kalman-filter time series is **deferred**: the paper is reported to use hundreds of epochs from a fixed scanner and to be poorly suited to discrete large events; a pilot has three dates. History is therefore pairwise, with no smoothing or interpolation |
| T4 | NASA/JPL OPERA products overview (`www.jpl.nasa.gov/go/opera/products/`) | 2026-12-01 | **read** | Satellite products are wide-area context at 30 m or coarser, for stated regions and record periods. See `terrain-watch/SATELLITE-CONTEXT.md` |
| T4b | OPERA displacement and disturbance suite pages; Alaska Satellite Facility displacement FAQ | 2026-12-01 | **not readable** (site returned 403 twice); search-level | Displacement is along the radar line of sight with a recommended mask. Details unconfirmed |
| T5 | USGS Lidar Base Specification, tables (`www.usgs.gov/ngp-standards-and-specifications/lidar-base-specification-tables`) | 2026-12-01 | **not readable** (host refused); search-level | Public lidar specifications state **absolute vertical accuracy, relative (swath-to-swath) accuracy and point density as separate requirements**. The search summary gave, for Quality Level 2, about 0.10 m vertical RMSE, at least 2 pulses per m2, and relative-accuracy limits of a few centimetres, and noted that figures and terminology differ between revisions. Used only to support the design choice of asking a customer for the survey's stated accuracy and treating it separately from the empirical limit. **No figure from it is used in code or in any claim** |
| T6 | Propeller Aero help centre, "Quality Assurance When Uploading Data" | 2026-12-01 | **not readable** (host refused); search-level; vendor material | An established commercial survey platform separates ground control (used to build the model) from checkpoints (used only to validate it). Supports the same separation here. It is also evidence that this discipline is ordinary industry practice, not something SWORT invented |
| T7 | Norwegian Polar Institute elevation models and glacier outlines, via `GlacioHack/xdem-data` at commit `ca0e872` | 2026-12-01 | **read** (hosting repository README and files); original data pages not readable | The real example. See `terrain-watch/DATA.md` |
| T8 | py4dgeo 1.2.1 and xdem 0.2.3 (installed packages, their documentation strings and behaviour) | 2026-12-01 | **exercised** | The M3C2 implementation used; the co-registration adapter, including the observation that it can return poor solutions on small smooth grids |
| T9 | Two web searches for firms offering repeat-survey change detection | 2026-12-01 | search-level | United States transport agencies have published repeat-lidar slope studies, and at least one large engineering firm describes repeat lidar change detection in its geohazard services. Supports "do not claim engineers cannot do this" and the Partner category. Not a prospect list |

**Winiwarter et al. (2021), M3C2-EP**, which propagates per-point sensor error,
was identified at search level only. It is listed as a possible later method in
`terrain-watch/CAPABILITY.md` (per-point precision: missing).

## Corrections to Part 1

Six statements in Part 1, or in documents that cite it, said more than the
source supports. The original text is left in place above for the record,
except where noted; these corrections govern.

| # | Overstatement | Correction |
|---|---|---|
| C1 | **Satellite constellation revisit compared with an aircraft.** S7 was used to argue an "airborne niche" against a constellation's 6-hour revisit | The two are not the same quantity. A constellation's revisit is a property of many satellites over the whole globe; a single aircraft has no revisit figure at all until someone pays for a flight. No airborne revisit, coverage or response time has been demonstrated or priced by this program. The comparison supports only "they are different things" |
| C2 | **Flight-line precision presented as if it were measurement accuracy.** S3's "within 10 m" flight tube was linked to product quality and to SWORT's resilience kit | The 10 m tube is a condition for repeat-pass interferometry to be possible. It says nothing about the accuracy of the displacement measured, which depends on calibration, coherence, atmosphere and processing. The resilience kit does not measure or provide flight-line precision. Text in S3 and in "Decisions" was edited to say so |
| C3 | **Radar imagery treated as a terrain elevation model.** S3 to S5 and S7 were grouped under "change products" alongside terrain surveys | Radar backscatter, interferometric displacement and water extent are not repeat measurements of surface height. Only single-pass interferometry (for example GLISTIN-A) produces topography, and at its own accuracy. Terrain Watch compares elevation data; a radar product can be context beside it, never a substitute. See `terrain-watch/SATELLITE-CONTEXT.md` |
| C4 | **Terrestrial laser scanning precision carried over to UAV data.** M3C2 was developed and demonstrated on terrestrial laser scans (the paper's title says so), where detection limits at the centimetre scale and below are reported (prior knowledge of the paper, not re-read here) | Those figures belong to that sensor, range and registration. UAV photogrammetry and UAV or airborne lidar have different, usually larger and more spatially correlated errors. This program quotes **no** detection limit from the literature. The limit in every run is estimated from that run's own stable ground, and in the one real example here it is metres |
| C5 | **Public NASA data read as NASA endorsement.** Part 1 says the program "claims none", but several documents place NASA sources beside the product description | Stated without qualification: NASA has no involvement with, knowledge of, or position on this program. No NASA data is used in Terrain Watch. Using a public NASA product later would be use of public data and nothing more |
| C6 | **Scheduled mission products read as available datasets.** S4 describes NISAR products and performance; OPERA lists NISAR-based products with future dates | A product on a schedule is not a dataset someone has downloaded for a site. No NISAR or OPERA granule has been retrieved, and no coverage, latency or quality over any site has been checked. Every satellite product in this program's documents is "listed by the provider", not "verified available" |


---

# Part 3 - Adaptive-observation sources (milestone 4)

Accessed 2026-12-13 from a network that allows a fixed list of hosts. Each
retrieval was tried once, with one bounded retry on an alternative official
host where one existed. Network settings were not changed. "Access" says how
much was actually read; nothing below is taken from memory of a paper that
could not be opened.

| # | Source | Access | Used for |
|---|---|---|---|
| A1 | NASA Dynamic Targeting on CogniSAT-6 (`www.nasa.gov/.../how-nasa-is-testing-ai-to-make-earth-observing-satellites-smarter/`) | **inaccessible** (host not reachable; the `www.jpl.nasa.gov` copy returned 403) | nothing |
| A2 | NASA ASTRA field test (`science.nasa.gov/blogs/planetary-expeditions/2026/09/15/nasa-field-tests-ai-fleet-capability-for-science-exploration/`) | **full text** of a NASA blog post; no technical paper | framing only |
| A3 | Informative path planning survey or paper, Springer, DOI `10.1007/s10514-020-09903-2` | **inaccessible** (host not reachable) | nothing |
| A4 | GOFusion, arXiv `2610.25261` | **inaccessible**; publication status **not verified** | nothing |
| A5 | F Prime (`github.com/nasa/fprime`, README on `devel`) | repository **README only**; the project site was not reachable | pod framework trade |
| A6 | NASA cFS (`github.com/nasa/cFS`, README on `main`) | repository **README only** | pod framework trade |

## A2 - ASTRA field test (NASA blog)

- **Demonstrated, as described:** in July 2026 at the Virginia Tech
  Transportation Institute, a fleet of three robots (a drone and two ground
  rovers) chose areas of interest from goals set by people, weighed risk
  against science value, assigned the best-suited robot, checked for hazards,
  re-planned on new information and reported to its human team. When the drone
  found a new area of interest it kept its task and brought in another robot.
- **Conditions:** a field test on Earth by NASA Goddard with Noblis, Aurora
  Engineering and the University of Tulsa. The stated purpose is future
  planetary missions.
- **Limitations:** a blog post. No metrics, no comparison against a baseline,
  no failure cases, no method description.
- **Relevance:** it supports the framing that follow-up observation chosen by
  the system, inside limits set by people, is an active research direction. It
  is a ground-robot fleet for planetary science, not a single airborne
  instrument, and offers nothing we could reuse.
- **Changed a decision?** No. It is one reason the demonstrator keeps the
  operator's priorities and risk limits as explicit inputs and does not let
  the planner define them. A fleet was not added.

## A5 - F Prime (README)

- **States:** a component-driven framework for "spaceflight and other embedded
  software applications", "tailored but not limited to small-scale spaceflight
  systems such as CubeSats, SmallSats, and instruments"; discrete components
  with defined interfaces, a C++ framework, modelling tools with code
  generation, unit and integration test tools.
- **Limitations of this read:** README only. Supported platforms, resource
  needs and heritage details are on pages that were not reachable.
- **Changed a decision?** It is the proposed candidate for the pod processor
  at the bench gate (`adaptive-observatory/POD.md`). It was not adopted now.

## A6 - cFS (README)

- **States:** "a generic flight software architecture framework used on
  flagship spacecraft, human spacecraft, cubesats, and Raspberry Pi". The open
  bundle is a demo: it "has not been fully verified as an operational system"
  and "should not be flown as is"; mission verification is the mission's job.
  Apache-2.0. A separate government version exists under a user agreement.
- **Changed a decision?** Yes, narrowly: recorded as the heavier option and
  not proposed for a single-instrument pod.

## A1, A3, A4 - not read

No capability, condition or limitation is recorded for these, because none
was read. In particular: no informative-path-planning method from A3 is
claimed as the basis of the planner (it is a simple marginal-cost rule,
documented in `ARCHITECTURE.md`), and nothing from A4 was adopted. Gaussian
splatting, a language model, radar and multi-vehicle operation were
considered only as "is there evidence in hand that this milestone needs it",
and the answer in each case was no.

**Consequence for novelty:** with the planning literature unread, this
program makes no claim that its result is new. The finding in
`adaptive-observatory/RESULTS.md` is a result about our simulator.
