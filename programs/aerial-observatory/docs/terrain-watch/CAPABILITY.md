<!-- SPDX-License-Identifier: Apache-2.0 -->
# What exists, what is synthetic-only, and what is missing

## 1. The measurement gap that was found

Before this milestone the observation program's only executable comparison was
`obs detect` (package `observatory/`). Inspection of that code shows:

- It consumes **one prepared number per asset** (`min_clearance_m` per corridor
  span) from a JSON file. It reads no point cloud, elevation model or image.
- It subtracts the baseline number from the follow-up number. There is no
  alignment, no stable-area check, no detection limit and no uncertainty: the
  change record's `uncertainty` field is always `None`.
- Its thresholds are proposed defaults, and its fixtures are simulated.

That is a sound demonstration of evidence discipline (missing data is never
"no change"), but it is not a measurement workflow. A customer with repeat
terrain surveys could not put their data through it. It is kept, unchanged, as
a **legacy example**; see section 4.

## 2. Capability table

| Capability | Implemented and tested | Implemented, synthetic data only | Missing | Needs external data or specialist validation |
|---|---|---|---|---|
| Project manifest with CRS, vertical reference, units, date, source, licence, input SHA-256 | yes | | | |
| Reject incompatible inputs (CRS, vertical reference, units, grid, single survey) with the specific reason | yes | | | |
| Originals preserved; processing version recorded | yes | | | |
| Elevation-grid differencing (`dod` backend) | yes, on real and synthetic grids | | | accuracy on a site with surveyed reference points |
| 3D point-cloud comparison (`m3c2` backend, py4dgeo) | | yes | a run on a real point-cloud pair | a real pair with independent checkpoints |
| Coverage and overlap; missing is `no_data`, never zero | yes | | | |
| Stable areas declared explicitly; alignment controls separate from independent checkpoints | yes | | | stable areas agreed by the customer's engineer |
| Vertical-offset alignment, reported before and after | yes | | | |
| Horizontal co-registration of elevation grids (opt-in xdem, accepted only if independent checkpoints improve) | yes, on the real example | | | |
| Horizontal co-registration of point clouds (for example ICP on stable areas) | | | **missing**; a shifted cloud pair is diagnosed by residuals, not corrected | |
| Horizontal-shift diagnostic (reports, never corrects) | yes | | | |
| Detection limit from independent checkpoints, by slope class | yes | | | |
| Detection limit from provider-stated uncertainty | yes | | | a provider statement to test against |
| Significance withheld when there is no basis for a limit | yes | | | |
| Per-point precision (M3C2-PM or M3C2-EP style) | | | **missing** | sensor and trajectory error model |
| Candidate regions with area, mean, median, maximum, limit, indicative volume bound | yes | | | volumes are indicative only; not validated |
| Sensitivity of the candidate count to the limit and minimum size | yes | | | |
| Asset association by horizontal distance, with the asset source and status | yes | | | real customer asset geometry |
| History across three or more dates (single interval, successive, reversal, insufficient evidence) | | yes | | three real dates of one site |
| Review page: provenance, coverage, limits, candidates, cross-sections, reviewer state | yes | | | review by a practising engineer |
| Exports: `findings.json`, `findings.csv`, `candidates.geojson`, `review.json` | yes | | | import into a customer's GIS or asset system |
| Classification of ground versus vegetation, structures, water | | | **missing**; inputs must already be ground or bare-earth | |
| Raw image or raw lidar reconstruction | | | **out of scope** | |
| Cause of a change, failure prediction, risk rating | | | **not offered** | |
| Analyst time per candidate or per site | | | **not measured** | a timed review by a human |

"Implemented and tested" means the code path is exercised by the test suite and
by the acceptance matrix in [`VALIDATION.md`](VALIDATION.md). It does not mean
validated against field truth: no result in this repository has been compared
with surveyed reference points.

## 3. The Terrain Watch pipeline

Package `terrainwatch/`, command `terrain`.

| Stage | What happens | Code |
|---|---|---|
| 1. Intake | Read the manifest; check required fields, units, references and dates; hash every input | `project.py` |
| 2. Compatibility | Refuse a survey whose CRS, vertical reference, units or grid differs. Nothing is reprojected or converted silently | `project.py`, `io.py` |
| 3. Common grid and coverage | One grid for all surveys; each cell is observed or not; overlap reported | `io.py`, `pipeline.py` |
| 4. Stable areas | Customer-declared polygons, split by a checkerboard into alignment controls and independent checkpoints | `measure.py` |
| 5. Alignment | None, a vertical offset, or opt-in co-registration; fitted on controls only; residuals reported before and after on both sets; the horizontal-shift diagnostic runs either way | `measure.py`, `pipeline.py` |
| 6. Comparison | `dod`: later minus earlier per cell. `m3c2`: py4dgeo M3C2 at one core point per cell | `measure.py` |
| 7. Detection limit | From independent checkpoints by slope class, else provider-stated uncertainty, else withheld | `measure.py` |
| 8. Candidates and assets | Connected regions over the limit of a minimum size; horizontal distance to the nearest asset; sensitivity table | `measure.py`, `pipeline.py` |
| 9. History, review, export | Interval results linked across dates; reviewer decisions; machine-readable exports and the review page | `history.py`, `pipeline.py`, `report.py` |

### Two backends that are not the same thing

- **`m3c2`** compares point clouds along the local surface normal (Lague, Brodu
  and Leroux, 2013), using the py4dgeo implementation. It handles steep and
  overhanging surfaces and gives a per-point uncertainty from local roughness.
- **`dod`** subtracts elevation grids vertically. It is the right tool when the
  customer holds grids, and a bounded alternative when they hold clouds. On a
  steep slope a vertical difference overstates a surface-normal displacement,
  and a horizontal misregistration turns into apparent vertical change. It is
  **not equivalent to a 3D comparison** and is never presented as M3C2.

A project uses one backend, named in every output.

### Safeguards and where each is tested

| Safeguard | Test |
|---|---|
| Inputs are hashed and never modified | `test_inputs_are_not_modified_and_are_hashed` |
| Incompatible inputs are rejected with every problem listed | `test_project_validation_lists_every_problem`, matrix V6 |
| Missing coverage is `no_data`, not zero and not "no change" | matrix V4 |
| Alignment needs declared stable areas | `test_alignment_is_refused_without_declared_stable_areas` |
| Alignment controls and checkpoints do not overlap | `test_control_and_checkpoint_cells_are_disjoint` |
| Alignment does not remove real change | matrix V3b |
| A co-registration that does not help independent checkpoints is rejected | `test_a_co_registration_that_does_not_help_is_rejected`, `test_a_diverging_co_registration_is_rejected` |
| No significance without a basis; never from point count alone | `test_significance_is_withheld_without_stable_areas_or_stated_uncertainty`, `test_m3c2_limit_matches_py4dgeo_own_registration_error_term` |
| The limit takes the more conservative estimate | `test_empirical_limit_takes_the_more_conservative_estimate` |
| Measurement state, review state and customer priority are separate | `test_three_fields_are_separate_and_default_honestly`, `test_review_changes_only_the_review_field` |
| The page never calls ground safe, stable or unchanged | `test_report_states_what_it_is_and_never_calls_ground_safe` |
| Proximity is distance, not risk | wording fixed in `pipeline.DISCLAIMERS` and checked by the report test |

## 4. The scalar demo is a legacy example

`obs demo`, `obs validate` and `obs detect` still run and are still tested (22
tests). They show the change-record discipline on simulated per-span clearance
values. They are **not** part of Terrain Watch, share no code with it, and
should not be shown to a prospect as the product. The corridor-clearance market
decision they were built for is superseded by
[decision 0004](../decisions/0004-existing-data-first-terrain-watch.md).
