<!-- SPDX-License-Identifier: Apache-2.0 -->
# Concept of operations (ConOps)

Provisional, for the observation service. It describes how a customer need
becomes a delivered, evidence-backed change product, and how the service behaves
when something goes wrong. Nothing here asserts a flown capability.

## Workflow

```mermaid
flowchart LR
  REQ[Customer requirement] --> REV[Existing-data review]
  REV --> PLAN[Collection planning]
  PLAN --> RDY[Readiness checks]
  RDY -->|go| ACQ[Acquisition]
  RDY -->|no-go| HOLD[Hold / reschedule]
  ACQ --> REC[Recording + preliminary QC]
  REC -->|quality fail| PLAN
  REC --> PROC[Processing]
  PROC --> VAL[Validation + human review]
  VAL -->|rejected| PROC
  VAL --> DEL[Customer delivery]
  DEL --> FB[Field feedback]
  FB --> REPEAT[Repeat observation]
  REPEAT --> PLAN
```

Plain-text fallback:
`requirement -> existing-data review -> collection planning -> readiness checks
-> acquisition -> recording + preliminary QC -> processing -> validation + human
review -> delivery -> field feedback -> repeat` with quality failures returning
to planning and rejected results returning to processing.

## Observation modes

- **Routine monitoring** between events: scheduled repeat surveys of a corridor
  or area at an agreed cadence; the baseline for change detection.
- **Pre-event baseline**: a fresh survey ahead of a forecast severe-weather
  event, within aircraft and sensor limits, so a usable "before" exists.
- **Event monitoring**: observation during an event **only within stated
  aircraft operating limits and sensor observation conditions**. The service
  does not fly into conditions outside those limits; see the three-conditions
  note below.
- **Post-event survey**: rapid re-survey after conditions allow, compared to the
  most recent compatible baseline.

## Three different conditions (do not conflate)

1. **Aircraft operating conditions** - whether it is safe and legal to fly the
   platform (wind, icing, visibility, airspace).
2. **Sensor observation conditions** - whether the sensor can make a usable
   measurement (cloud for optical, sun angle, water state). SAR relaxes some of
   these; optical does not.
3. **Delivered product quality** - whether the processed, reviewed result meets
   the agreed coverage and measurement quality.

A flight can be legal, the sensor still blind, and the product still unusable.
Each stage records which of the three it is asserting.

## Timing (three separate clocks)

- **Acquisition time**: the sortie(s) to collect usable data.
- **Processing time**: ingestion through to a reviewed result.
- **Delivery time**: from accepted result to customer hand-off.

Any service-level deadline must state **when its clock starts**. For a
storm-response product the proposed trigger is "first safe, usable acquisition
after conditions permit", not the moment the storm is forecast - because
acquisition itself depends on conditions the service does not control.

## Stages

Each stage lists: inputs -> outputs; owner; acceptance criteria; degraded /
failure behaviour; recorded provenance; what remains unknown.

### 1. Customer requirement
- **In -> out:** area/corridor of interest, cadence, quality need -> a written
  requirement with acceptance criteria.
- **Owner:** account lead + customer.
- **Accept:** area, coordinate reference, quantity, cadence and quality agreed in
  writing.
- **Degraded:** ambiguous need -> do not plan; clarify first.
- **Provenance:** requirement id, date, agreed criteria.
- **Unknown:** whether the available platform/sensor can meet the quality need
  (resolved in planning, not assumed here).

### 2. Existing-data review
- **In -> out:** requirement -> inventory of usable prior data (own baselines,
  public satellite, customer records) and the gaps.
- **Owner:** analyst.
- **Accept:** each candidate source rated for coverage, recency, compatibility.
- **Degraded:** no compatible baseline -> the first survey is a baseline only;
  no change can be reported yet, and that is stated.
- **Provenance:** sources considered, with identities and dates.
- **Unknown:** true comparability of third-party data until a pair is tested.

### 3. Collection planning
- **In -> out:** requirement + gaps -> a collection plan (lines, altitude,
  overlap, sensor, repeat-pass geometry, windows).
- **Owner:** mission planner.
- **Accept:** plan covers the area at the required resolution with repeat
  geometry compatible with the baseline.
- **Degraded:** cannot cover in one sortie -> split, and record partial coverage
  as a known limit.
- **Provenance:** plan id, parameters, intended geometry.
- **Unknown:** achieved line precision until flown (the resilience kit's
  flight-precision work is relevant here; see RESEARCH-SOURCES UAVSAR).

### 4. Readiness checks
- **In -> out:** plan + conditions -> a go / no-go with reasons.
- **Owner:** operations.
- **Accept:** aircraft operating conditions AND sensor observation conditions
  both within stated limits; equipment and calibration current.
- **Degraded / fail:** no-go -> hold and reschedule; a partial-condition go is
  recorded as such.
- **Provenance:** checklist, conditions snapshot, decision and rationale.
- **Unknown:** in-flight conditions beyond forecast.

### 5. Acquisition
- **In -> out:** go + plan -> raw sensor + navigation/attitude recordings.
- **Owner:** flight crew / UAV operator (partner-operated at first).
- **Accept:** planned lines flown within tolerance; sensor and position/attitude
  recorded with time synchronisation.
- **Degraded / fail:** aborted or off-tolerance lines -> flagged; triggers a
  re-fly (the unit-economics model budgets this as the weather-abort rate).
- **Provenance:** sortie id, platform id (real or simulation id), achieved lines,
  timing source.
- **Unknown:** usable data yield until preliminary QC.

### 6. Recording + preliminary QC
- **In -> out:** raw recordings -> preserved raw evidence + a pass/fail quality
  flag per coverage unit.
- **Owner:** operations.
- **Accept:** coverage, overlap and basic signal quality meet thresholds; raw
  preserved read-only.
- **Degraded / fail:** quality fail -> return to planning for a re-fly; nothing
  is silently patched.
- **Provenance:** raw file hashes, QC metrics, pass/fail per unit.
- **Unknown:** final product quality (only processing + review can confirm it).

### 7. Processing
- **In -> out:** passed raw -> geo-referenced, calibrated observations in the
  product schema, with measured/derived marked per value.
- **Owner:** processing (automated, versioned).
- **Accept:** outputs carry coordinate reference, acquisition vs processing time,
  units, and a processing version.
- **Degraded:** partial input -> partial output with explicit missing coverage,
  not interpolated over gaps.
- **Provenance:** processing version, input hashes, parameters.
- **Unknown:** anything the inputs did not observe stays `unavailable`.

### 8. Validation + human review
- **In -> out:** processed observations + prior baseline -> change records with
  priority, rationale, limitations, review state.
- **Owner:** analyst (human in the loop).
- **Accept:** every change record is compatible-pair checked; coverage gaps are
  `UNDETERMINED`, not "no change"; a reviewer sets the review state.
- **Degraded:** low-quality pair -> flagged uncertain, not graded; escalated for
  re-collection if it matters to the customer.
- **Provenance:** method, processing version, reviewer, evidence references.
- **Unknown:** cause of a change (the product reports the change and the
  evidence, not the cause, unless separately established).

### 9. Customer delivery
- **In -> out:** reviewed change records -> the delivered product (machine-
  readable result + summary) against agreed acceptance.
- **Owner:** account lead.
- **Accept:** agreed coverage, measurement quality, evidence and delivery format
  met; gaps and uncertainties stated up front.
- **Degraded:** partial delivery clearly marked, with what is missing and why.
- **Provenance:** delivery id, acceptance record, result hash.
- **Unknown:** field truth until feedback.

### 10. Field feedback
- **In -> out:** delivery -> customer field findings (confirmed / not / missed).
- **Owner:** customer + analyst.
- **Accept:** findings linked back to the specific change records.
- **Degraded:** no feedback -> acceptance stands on agreed criteria, and the lack
  of ground truth is recorded.
- **Provenance:** feedback id, outcomes per asset.
- **Unknown:** anything not inspected on the ground.

### 11. Repeat observation
- **In -> out:** feedback + cadence -> the next collection plan; today's
  follow-up becomes tomorrow's baseline.
- **Owner:** account lead.
- **Accept:** cadence and scope updated from feedback and value.
- **Provenance:** links baseline -> follow-up across cycles.
- **Unknown:** future conditions and future change.
