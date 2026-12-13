<!-- SPDX-License-Identifier: Apache-2.0 -->
# Hardware architecture and trade study

Provisional. All performance figures are **proposed targets or TBD**, not
measured or committed specifications. The guiding rule from the trade: **start
with an existing aircraft demonstrator and partner-operated collection; do not
assume a new airframe, and do not put every sensor on one aircraft.**

## Platform options

Rated for the first product (corridor monitoring) plus storm-response surveys.
Scores are 1 (poor) to 5 (strong) engineering judgement, not measurements.

| Criterion | Small survey UAV (multirotor/VTOL) | Medium fixed-wing UAV | Partner crewed survey aircraft | High-altitude persistent UAV (later) | Satellite data (complement) |
|---|---|---|---|---|---|
| Payload capacity | 2 (sub-kg to few kg) | 3 (several kg) | 5 (tens of kg) | 4 | n/a (buy product) |
| Power for payload | 2 | 3 | 5 | 4 | n/a |
| Endurance | 2 (<1 h) | 4 (hours) | 4 | 5 (very long) | n/a |
| Area coverage per day | 2 | 4 | 5 | 4 | 5 (global) |
| Weather tolerance (aircraft) | 2 | 3 | 4 | 4 | 5 (space) |
| Deployment burden | 5 (van, 2 crew) | 3 | 2 | 1 | 5 (none) |
| Operating/airspace access | 3 (VLOS/BVLOS rules) | 2 (BVLOS) | 4 (crewed rules) | 1 | 5 |
| Maintenance burden | 4 | 3 | 2 (outsourced) | 1 | 5 |
| Capital/cost certainty | 4 (low capital) | 3 | 5 (pay per sortie) | 1 (high, uncertain) | 4 (subscription) |
| **Fit for day-one service** | corridor spot checks | routine corridors | **primary at launch** | research only | baseline + wide-area |

**Read:** at launch, buy collection from **partner-operated crewed survey
aircraft** (lowest capital, highest coverage/quality certainty) and use **small
UAVs** for targeted high-resolution spot checks and storm-response where access
allows. A **medium fixed-wing UAV** is the owned-fleet step once volume and
unit-economics justify the capital. **High-altitude persistent** is a research
option only. **Satellite** data is bought as a complementary wide-area baseline,
not a platform we operate. See DECISION 0003.

## Interchangeable payload concepts

Payloads are modular; **not all fly together**. Budgets are proposed targets;
unknowns are `TBD` with how they resolve.

### P1 Terrain package (first product)
Lidar + mapping camera + precision position/attitude (GNSS-INS/PPK).

| Budget item | Proposed target / TBD | How resolved |
|---|---|---|
| Mass | TBD, target <= small-UAV class | vendor datasheets + integration test |
| Average power | TBD | bench measurement |
| Peak power | TBD (laser pulse, camera) | bench measurement |
| Storage per hour | TBD (point cloud + imagery) | measured on first sortie |
| Comms | store-and-forward (no live downlink needed) | design choice |
| Cooling | passive target; TBD if lidar needs active | thermal test |
| Mounting / vibration | isolated mount; TBD isolation spec | vibration test |
| Timing | GNSS-disciplined PPS to all sensors | integration test |

### P2 Radar package (research/later)
A small SAR suited to a UAV. L-band repeat-pass InSAR is the capability of
interest (per UAVSAR, S3), but a UAV-class SAR is far lower performance than
UAVSAR and is **not a day-one payload**.

| Budget item | Proposed target / TBD | How resolved |
|---|---|---|
| Mass / power / peak power | TBD (SAR is the heaviest/power-hungriest) | vendor + trade |
| Platform precision | repeat-pass needs a tight flight tube (cf. UAVSAR 10 m) | flight-precision test; ties to SWORT resilience kit |
| Storage / processing | high raw rate; onboard vs ground processing TBD | prototype |

### P3 Thermal package
Calibrated thermal + visible imagery (e.g. leak/overheat/field-condition work).

| Budget item | Proposed target / TBD | How resolved |
|---|---|---|
| Mass / power | TBD (low) | datasheet + test |
| Calibration | blackbody reference; periodic re-cal | calibration procedure (TBD) |
| Timing / alignment | co-registered to visible | bench alignment |

### P4 Research package
Customer instruments via documented mechanical, power, data and timing
interfaces. Deliberately generic; the interface spec is the deliverable, not a
fixed sensor.

## Flight-critical vs mission processing (separation)

- **Flight-critical control** (autopilot, propulsion, failsafes) is isolated
  from **mission processing** (sensors, storage, analytics). They do not share a
  failure domain: a mission-computer fault must not affect flight control.
- **Interfaces:** mission payload draws from a separate power rail, exchanges
  data over a defined bus, and takes timing from a shared GNSS-disciplined clock.
  A payload fault surfaces as missing/flagged data, never as a control event.
- **No certification is claimed.** This is an engineering separation principle,
  not an airworthiness statement.

## Measurement foundations (required for meaningful products)

Per UAVSAR (S3) and NISAR (S4), the following are requirements, not options:

- **Calibration:** each sensor has a documented calibration and re-cal interval;
  uncalibrated data is not delivered as a measurement.
- **Time synchronisation:** one GNSS-disciplined time base; every sample
  timestamped from it; acquisition time recorded separately from processing time.
- **Sensor alignment / boresight:** lever arms and boresight angles measured and
  applied; co-registration of lidar/camera/thermal verified.
- **Coordinate systems:** a stated horizontal reference (e.g. a specific EPSG
  code) on every product; mixing references is rejected (the `obs` tool enforces
  this for change detection).
- **Vertical reference:** ellipsoidal vs orthometric height stated explicitly;
  clearance is meaningless without a declared vertical datum.
- **Repeat-survey geometry:** repeat lines flown within a defined tube so that a
  follow-up is comparable to its baseline; the achievable tube is a key unknown
  and links directly to SWORT's navigation-resilience/flight-precision work.

## Unknowns to retire (highest leverage first)

1. Achievable repeat-line precision on the chosen platform.
2. Lidar/camera payload mass/power/storage on a real integration.
3. Partner-aircraft sortie cost and availability (feeds the finance model).
4. Delivered clearance measurement uncertainty against a surveyed reference.
