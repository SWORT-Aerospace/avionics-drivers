<!-- SPDX-License-Identifier: Apache-2.0 -->
# Pilot statement of work (draft template)

**Draft. Not sent to anyone, not reviewed by a lawyer, and not an offer.**
"SWORT Terrain Watch" is a provisional name. The price is a hypothesis that no
customer has seen. Replace every bracketed field before use, and have the
liability, confidentiality and data-handling terms reviewed by counsel.

## 1. Purpose

Turn three existing terrain surveys of one site into a reviewed history of
measured changes near the customer's assets, with the measurement limits stated
and the evidence available for the customer's engineers to inspect.

The pilot answers one question for both sides: **is this useful enough, on this
customer's real data, to repeat?**

## 2. What the customer provides

| Item | Requirement |
|---|---|
| Site | One site, one contiguous area |
| Surveys | Three survey dates the customer already holds |
| Form | Processed, georeferenced ground point clouds (LAS or LAZ) **or** bare-earth elevation grids (GeoTIFF). All three in the same form |
| References | The horizontal coordinate reference, the vertical reference and the units of each survey, in writing. All three surveys must share them |
| Accuracy | Any accuracy report, control and checkpoint residuals the surveys came with |
| Stable ground | Areas the customer's engineer considers not to have moved (polygons), or agreement to mark them together in the sample check |
| Assets | The customer's own asset geometry for the site (lines, points or polygons) with its coordinate reference |
| Change category | One: exposed-ground erosion and deposition |
| A reviewer | One named engineer or surveyor for the walkthrough and the correction round |
| Permission | Written confirmation that the customer may share the data for this purpose |

## 3. What SWORT delivers

1. An **intake report**: what was received, checksums, references, coverage and
   overlap, anything rejected and why.
2. An **alignment and detection-limit report**: residuals on stable ground
   before and after any alignment, on controls and on independent checkpoints,
   and the smallest change the data can support, by slope class.
3. **Candidate changes** for the two intervals, each with location, area, mean,
   median and maximum change, the local detection limit, measurement
   limitations, a before and after cross-section, and horizontal distance to
   the nearest customer asset.
4. A **history** across the three dates: change in one interval, in both, a
   reversal, or insufficient evidence. No rates, trends or forecasts.
5. **Review**: every candidate carries a review state set by SWORT's reviewer,
   with a note. Measurement state, review state and any customer priority rule
   are three separate fields.
6. **Exports**: `findings.json`, `findings.csv`, `candidates.geojson`,
   `review.json`, and a self-contained review page that opens in a browser
   with no server.
7. **One walkthrough** of up to 60 minutes with the customer's reviewer.
8. **One correction round**: the customer's reviewer marks candidates as
   confirmed, rejected or needing data, and may correct stable areas or asset
   geometry once; SWORT re-runs and re-issues.

## 4. What is not included

- Flights, sensor hire, or any new data acquisition.
- Reconstruction from raw images or raw lidar; classification of ground,
  vegetation, structures or water.
- Repair of surveys beyond what section 6 allows: no reprojection between
  datums, no merging of tiles, no gap filling, no re-georeferencing.
- Custom integrations with the customer's GIS, asset or work-order systems.
- Engineering certification, a stamped report, or any professional opinion.
- The cause of a change, a risk rating, a stability assessment, or any
  prediction of failure.
- More than one site, more than three dates, more than one change category, or
  more than one correction round. Each is a separately scoped change.

## 5. What the results are and are not

- A candidate is a measured difference between two surveys that exceeds the
  stated detection limit over a minimum area. It is not a diagnosis.
- Ground below the detection limit is reported as below the limit, not as
  unchanged. Ground not covered by both surveys is reported as not observed.
- Distance to an asset is horizontal distance. It is not a statement about
  risk to the asset.
- The customer's engineers decide what to inspect and what any finding means.
  SWORT does not replace that judgement and does not claim they could not do
  this work themselves; the pilot tests whether doing it this way is worth
  their time.

## 6. Limits, taken from what has actually been run

These limits come from this repository's benchmarks and validation record. They
are the tested range, not a capability claim beyond it.

| Limit | Value | Basis |
|---|---|---|
| Points per survey (point clouds) | up to 8 million after thinning; larger clouds are thinned first | largest size benchmarked: 8.0 million points, 15.5 s, 1.8 GB peak memory |
| Core points or grid cells | up to 1 million core points; up to 16 million grid cells | largest sizes benchmarked |
| File size | about 60 MB of LAZ per survey at the tested density | benchmark input size |
| Smallest reportable change | set by the customer's data, not by SWORT; stated in deliverable 2 | detection limit from independent checkpoints |
| Point-cloud horizontal misalignment | diagnosed and reported, **not corrected** | point-cloud co-registration is not implemented |
| Magnitude under point-cloud comparison | median reported; mean and volume of small sharp-edged features are lower bounds | validation misses V2 and V8: mean biased low by 20 to 30% |

**Not yet demonstrated, and said so to the customer before they pay:** the
point-cloud backend has been validated on synthetic clouds only; a three-date
history has been run on synthetic data only; no result has been compared with
surveyed reference points; and no human review has been timed.

## 7. Sample-data check, before any payment

1. The customer sends one small extract (for example one tile) of two of the
   surveys, the stated references, and any accuracy report.
2. SWORT runs intake and alignment only, without charge, and answers in
   writing within [5] working days: **proceed**, **proceed with stated
   limits**, or **cannot proceed**, with the reason.
3. Reasons to decline include: references missing or inconsistent; surveys not
   in the same form; no usable overlap; no ground that both sides accept as
   stable; a detection limit too coarse for the change the customer cares
   about; or data outside the limits in section 6.
4. No invoice is issued until the customer has the written answer and chooses
   to proceed.

## 8. Price and payment

- **Price hypothesis: USD 1,500, fixed**, for the scope above. This figure has
  not been tested with any customer.
- [50]% on kickoff, [50]% on acceptance. *(Illustrative split.)*
- Work outside the scope is quoted separately before it is done.

## 9. Acceptance

The pilot is accepted when the deliverables in section 3 have been issued and
the one correction round is complete, or [10] working days after delivery
without a correction request.

**Acceptance means the scope was delivered. It is not proof of savings.** It
does not show that the customer saved time or money, that every real change was
found, or that every candidate is real. Whether the pilot was worth it is a
separate question, answered by the customer in the closing conversation
(section 11).

## 10. Data handling

- Customer data is used only for this pilot, stored on [named system], and
  deleted on request or [30] days after acceptance, whichever is first.
- Original files are never modified; every input is recorded with a SHA-256.
- No customer data, site name or result is published, shown to another party
  or used in marketing without written permission.
- [Confidentiality, liability and intellectual-property terms: to be supplied
  by counsel. Not drafted here.]

## 11. What both sides learn, recorded at the close

| Question | Recorded as |
|---|---|
| SWORT specialist hours actually spent, by stage | hours, from a time log |
| Customer reviewer time actually spent | hours, as reported by the customer |
| Candidates confirmed, rejected, needing data | counts, from `review.json` |
| Anything the customer already knew about that was not found | list |
| Would the customer run it again, on what, and at what price | their words |
| What the customer would otherwise have done with the same data | their words |

Hours a customer's engineer no longer spends are capacity released. They are
cash saved only if the customer actually reduces a payment. The record keeps
the two apart and reports neither unless the customer supplied the figure.
