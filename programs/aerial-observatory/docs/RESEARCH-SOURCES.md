<!-- SPDX-License-Identifier: Apache-2.0 -->
# Research sources and transfer analysis

Primary sources read for this program, with what transfers to a small/medium
civilian survey-UAV business and what does not. Pages were fetched from this
environment on the access date shown; NASA mission facts are public-domain, and
vendor pages are treated as vendor claims.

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
- **Transfers:** (1) **Flight-line precision as a measurement enabler** - this
  is directly relevant to SWORT, whose other product is a navigation-resilience/
  flight-precision kit; repeat-survey geometry is a requirement, not a nicety.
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
  service (S7-informed).** See COMMERCIAL-MODEL for the criteria.
- **SAR is the right sensor for all-weather/night response (S3, S4), but a
  UAV-class SAR is a later research payload, not day one (S3 vehicle caution).**
- **Airborne complements, does not replace, satellite cadence (S4, S5, S7).**
- **Flight-line precision is a measurement requirement (S3), linking this
  program to SWORT's existing navigation-resilience work.**
- **Repeat observation + calibration + explicit change evidence are core (S3,
  S4, S6).**
