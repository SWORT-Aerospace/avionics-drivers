<!-- SPDX-License-Identifier: Apache-2.0 -->
# Architecture and interfaces

Package: `programs/aerial-observatory/adaptiveobs`. Simulation and replay.

## Responsibilities

| Part | Module | Does | Does not |
|---|---|---|---|
| Flight controller | behind `VehiclePort` (simulated in `evalharness/world.py`) | stabilisation, flight execution, aircraft limits, its own contingencies | take commands other than the four port calls |
| Navigation-quality interface | `navquality.py` | passes through reported estimator diagnostics, with freshness and what is missing | name a cause (jamming, spoofing, multipath) |
| Science module | `pod.py` | instrument state, onboard quality metrics, recording, measurement records | see truth; call a measurement validated |
| Mission coordinator | `coordinator.py`, `planner.py` | forms hypotheses, proposes actions from a fixed list, submits them | fly anything the checker did not accept; generate a path |
| Independent constraint checker | `constraints.py` | recomputes every quantity from its own inputs and rejects what it cannot show to be inside limits | share state with the planner; assume a missing value |
| Evaluation harness | `evalharness/` | holds truth, generates frames, scores the mission | pass truth to anything above |

```
  truth side (evalharness)                 operational side
  +-----------------------+   frames       +-------+   quality, records   +---------+
  | world: terrain truth, | -------------> |  pod  | -------------------> | planner |
  | instrument physics,   |   housekeeping +-------+                      +---------+
  | vehicle, events       |                                                    |
  |                       |   reported nav  +------------+  NavigationQuality   | ObservationRequest
  |                       | --------------> | navquality | -----------------+   v
  |                       |                 +------------+                  | +---------+
  |                       |   port calls (next tile, accepted segment,     +>| checker |
  |                       | <---------------------------------------------- |+---------+
  +-----------+-----------+   loiter, supported contingency)  coordinator <---+ ConstraintDecision
              | truth
              v
        +-----------+
        | evaluate  |   scores the finished mission; nothing flows back
        +-----------+
```

## The truth boundary

Only two things cross from the truth side: an instrument frame (sample
positions and ranges, a missing range where nothing returned) and a
dictionary of reported navigation diagnostics. Two tests enforce it:

- no operational module imports `evalharness` (checked on the syntax tree);
- the logged operational data of a run contains none of the truth fields, and
  the replay adapter's reported channel contains no simulator-reference or
  fault-injection field.

## Interface records (`schemas.py`)

Frozen, self-validating, round-trip through dictionaries. There is no single
confidence number: a consumer must look at validity, freshness, the reported
uncertainty and the missing-information reasons separately.

| Record | Carries | Rules enforced on construction |
|---|---|---|
| `NavigationQuality` | time, frame, source, provenance, source-stated validity, freshness, reported horizontal accuracy, estimator variance metric, fix type, satellites, flags, missing reasons | every absent field needs a reason; cannot be valid without freshness and at least one uncertainty metric |
| `SensorHealth` | instrument, timing validity, continuity, fault, recovery state and attempts, temperature, supply, storage, provenance | unmeasured housekeeping must be `None` with a reason (all three are `None` in simulation) |
| `ObservationQuality` | observation id, tile and footprint, time, measurement type, geometry, return fraction, fit scatter, discrepancy against the previous pass, fitted slope, coverage limitations, provisional or independently validated | status is `provisional` for everything the pod produces |
| `ObservationRequest` | action, requested measurement, reason, hypothesis, line and tiles, expected benefit and its basis, resource estimate, expiry, alternatives, supporting observations | action must be on the fixed list; a segment is one contiguous run |
| `ConstraintDecision` | accepted or rejected, reasons, constraints evaluated, inputs used, missing information, approval | cannot be accepted with missing information or without its approval |
| `MeasurementRecord` | raw reference, calibration reference, processing version, quantity, units, value, uncertainty or the reason it is unavailable, measured or derived or modelled or simulated | uncertainty and its unavailable-reason are mutually exclusive and one is required |

## Bounded action list

`continue_plan`, `repeat_segment`, `alt_geometry_segment`, `defer_region`,
`stop_science_notify`, `request_contingency`, `instrument_recovery`.

A segment is a contiguous run of tiles on an existing survey line, flown on
that line or on one fixed lateral offset toward the interior of the site.
There are no generated paths, no altitude changes and no language model. A
request, the decision on it and the execution are three separate log entries.

## Recoverability hypotheses (`planner.py`)

Labels for a pattern of onboard evidence, not diagnoses:

| Evidence | Hypothesis label | Action in `recov` mode |
|---|---|---|
| no frame recorded | `not_recorded` | repeat when the instrument is usable |
| instrument fault or invalid timing at acquisition | `instrument_fault_at_acquisition` | ask the instrument to recover (bounded attempts), then repeat |
| reported navigation outside the requirement at acquisition | `nav_degraded_at_acquisition` | repeat when navigation is back inside it; wait otherwise |
| few returns | `low_return` | try the other supported geometry once; if still low, stop spending (persistent obstruction suspected) |
| noisy surface fit | `high_noise` | repeat when the instrument's recent noise is normal; if noisy twice, stop (location effect suspected) |
| two acceptable-looking passes disagree | `inconsistent_repeats` | one more pass |

The `naive` mode is the simple repeat-pass rule: any failed tile is re-flown
with the same geometry at the next opportunity.

## Constraint checker (`constraints.py`)

| Constraint | Rejects when |
|---|---|
| action supported | the action is not in the aircraft's configured set |
| request not expired | now is later than the request's expiry |
| follow-ups per tile, segment length | a tile already had the configured number; the run is too long |
| vehicle state fresh | state is missing or older than the limit |
| mission boundary | either end of the track is outside the boundary |
| energy and return reserve | after the segment and the return, less than the reserve would remain; or the estimate is missing |
| navigation-quality requirement (where configured) | the record is missing, stale, not valid, or outside the limits |
| recovery attempts | the instrument already had the configured number |
| operator approval | the action needs it and the operator cannot be reached |

Limits are configuration in the protocol file. They are not universal safe
values. The energy model is flight distance, an approximation.

## Approximations to keep in view

Straight segments at constant speed; energy equals distance; a navigation
error does not bend the flown path, it displaces where samples are believed to
have landed; the operator is simulated and approves any request the checker
accepted when the link is up; a payload restart is modelled as a data gap
followed by a period of invalid timing, and planner state is assumed to
survive it (journal replay is not implemented).
