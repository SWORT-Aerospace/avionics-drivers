<!-- SPDX-License-Identifier: Apache-2.0 -->
# Requirements and verification matrix

Provisional. Requirements are traceable to a verification method and an honest
status. **Software and data requirements are verified now** (automated tests).
**Measurement, platform and operational requirements are PROPOSED** and cannot
be verified without hardware and field data; they are listed so the gap is
explicit, not hidden.

Verification methods: **T** test (automated), **D** demonstration (runnable),
**A** analysis, **I** inspection. Status: **MET**, **PARTIAL**, **PROPOSED**.

## Legacy scalar demo: software and data (verified now)

| ID | Requirement | Method | Status | Evidence |
|---|---|---|---|---|
| OBS-D1 | An observation set is strictly validated (schema, required fields, finite numbers, coordinate pairs, ISO times); invalid input is rejected with specific reasons. | T | MET | `observatory/tests/test_ingest.py` |
| OBS-D2 | The four value states (measured/derived/simulated/unavailable) stay distinct; a value present while "unavailable" is rejected. | T | MET | `test_ingest.py::test_value_present_while_unavailable_is_rejected` |
| OBS-D3 | Raw input is preserved untouched through load. | T | MET | `test_ingest.py::test_raw_input_is_preserved_untouched` |
| OBS-D4 | Acquisition time is recorded separately from processing time. | I | MET | `observation` schema fields `acquisition_time`, `processing_time` |
| OBS-C1 | A change is computed only from a compatible baseline+follow-up pair (same quantity, unit, coordinate reference, usable values). | T | MET | `observatory/tests/test_change.py` |
| OBS-C2 | Missing baseline, missing follow-up, unavailable value, or incompatible reference produce `UNDETERMINED`, never "no change" and never a zero. | T | MET | `test_change.py::test_missing_*`, `::test_unavailable_value_*`, `::test_incompatible_*` |
| OBS-C3 | Inspection priority is a rule with a numeric rationale; no invented confidence percentage. | T | MET | `test_change.py::test_no_change_record_invents_a_confidence_percentage` |
| OBS-C4 | Each change record carries asset id, location+reference, both acquisition times, source identities, change+units, method+version, limitations, evidence, review state, and priority rationale. | T/I | MET | `schema.ChangeRecord`, `test_change.py::test_every_record_is_unreviewed_and_carries_evidence_and_method` |
| OBS-C5 | The result is exported machine-readable and exposes coverage gaps explicitly. | D | MET | `obs demo --json`, `change.summarize` |
| OBS-C6 | Simulated inputs are never presented as real results. | T/I | MET | `simulated` flag surfaced in CLI and result; fixtures labelled |
| FIN-1 | The unit-economics model is editable and labels each input sourced/quote/illustrative, warning when all are illustrative. | D | MET | `finance/model.py`, `finance/assumptions.csv` |

## Terrain Watch: repeat-survey comparison (verified now, within stated limits)

"MET" here means the behaviour is exercised by an automated test or the
acceptance matrix. It does not mean validated against field truth. Tests are in
`terrainwatch/tests/`; matrix cases are in `docs/terrain-watch/VALIDATION.md`.

| ID | Requirement | Method | Status | Evidence |
|---|---|---|---|---|
| TW-I1 | Each survey records CRS, vertical reference, units, date, source, licence and a SHA-256; originals are never modified. | T | MET | `test_inputs_are_not_modified_and_are_hashed` |
| TW-I2 | Incompatible surveys (CRS, vertical reference, units, grid, declared versus file CRS) are rejected with the specific reason, never converted silently. | T | MET | matrix V6, `test_project_validation_lists_every_problem` |
| TW-C1 | Ground not observed by both surveys is `no_data`; it is never zero, a finding, or a non-finding. | T | MET | matrix V4 |
| TW-A1 | Alignment needs explicitly declared stable areas and is fitted on control cells only. | T | MET | `test_alignment_is_refused_without_declared_stable_areas` |
| TW-A2 | Checkpoints used to judge alignment and set the detection limit are disjoint from alignment controls. | T | MET | `test_control_and_checkpoint_cells_are_disjoint` |
| TW-A3 | Alignment does not remove real change outside stable areas. | T | MET | matrix V3b |
| TW-A4 | A co-registration is accepted only if independent checkpoints improve; otherwise it is rejected with a warning. | T | MET | `test_a_co_registration_that_does_not_help_is_rejected`, `test_a_diverging_co_registration_is_rejected` |
| TW-A5 | Horizontal misregistration is detected and reported. | T | MET for grids; **PARTIAL** for point clouds (diagnosed through residuals, not corrected) | matrix V3c |
| TW-U1 | A detection limit is stated only with a basis: independent checkpoints, or provider-stated uncertainty. Otherwise significance is withheld. | T | MET | `test_significance_is_withheld_without_stable_areas_or_stated_uncertainty`, `test_provider_stated_uncertainty_is_propagated` |
| TW-U2 | Uncertainty is never derived from point count alone. | T | MET | `test_m3c2_limit_matches_py4dgeo_own_registration_error_term` |
| TW-U3 | Change below the detection limit is reported as below the limit, not as no change. | T | MET | matrix V7 |
| TW-D1 | False findings on unchanged ground stay within the stated bounds. | T | MET on synthetic data | matrix V1a, V1b, V3c, V5 |
| TW-D2 | Planted changes of at least 3 x the limit are found with the right sign, and magnitude within 20%. | T | MET for `dod`; **PARTIAL** for `m3c2` (found, right sign, full recall; mean magnitude 20 to 30% low; median within 15%) | matrix V2, V8 |
| TW-H1 | History across dates distinguishes single-interval change, successive change, reversal and insufficient evidence, with no interpolation or forecast. | T | MET on synthetic data | matrix V8, V9 |
| TW-R1 | Measurement state, review state and customer priority are separate fields; a review changes only the review field. | T | MET | `test_three_fields_are_separate_and_default_honestly`, `test_review_changes_only_the_review_field` |
| TW-R2 | The review page states real or synthetic status and never calls ground safe, stable or unchanged. | T | MET | `test_report_states_what_it_is_and_never_calls_ground_safe` |
| TW-R3 | Findings export as JSON, CSV and GeoJSON. | T/D | MET | `test_csv_export_carries_all_three_fields`, `test_cli_demo_and_review_round_trip` |
| TW-V1 | The pipeline completes on real two-date data with full provenance and residuals on independent checkpoints. | D | MET (elevation grids); **not met** for point clouds | `examples/longyearbyen/`, `test_real_example_runs_with_provenance_and_plausible_evidence` (skipped when the data is not downloaded) |
| TW-V2 | Detected change agrees with surveyed reference measurements at a real site. | T (field) | **PROPOSED** | needs a site with independent checkpoints of change |
| TW-V3 | A practising engineer or surveyor has reviewed a full set of candidates, with time logged. | D | **PROPOSED** | needs a human reviewer |
| FIN-2 | The existing-data pilot scenario reproduces its planning figures and counts no cost twice. | T | MET | `finance/test_pilot_model.py` |

## Measurement and product quality (proposed, needs hardware/field data)

| ID | Requirement | Method | Status | Note |
|---|---|---|---|---|
| MEAS-1 | Delivered clearance has a stated uncertainty validated against a surveyed reference. | T (field) | PROPOSED | needs a calibrated ground reference |
| MEAS-2 | Every product states its horizontal coordinate reference and vertical datum. | I | PARTIAL | enforced in software for change pairs; product-level TBD |
| MEAS-3 | Sensors share one GNSS-disciplined time base; timing verified. | T (bench) | PROPOSED | integration test |
| MEAS-4 | Lidar/camera/thermal boresight and lever arms measured and applied. | T (bench) | PROPOSED | calibration procedure TBD |

## Platform and operations (proposed, needs an aircraft)

| ID | Requirement | Method | Status | Note |
|---|---|---|---|---|
| PLAT-1 | Repeat lines flown within a defined tube so a follow-up is comparable to its baseline. | T (flight) | PROPOSED | a condition for some methods (repeat-pass radar), not a measure of product accuracy; not provided by the resilience kit |
| PLAT-2 | Flight-critical control is isolated from mission processing; a payload fault cannot affect flight control. | A/T | PROPOSED | design principle; no certification claimed |
| OPS-1 | Go/no-go separates aircraft operating conditions from sensor observation conditions. | I | PROPOSED | ConOps stage 4 |
| OPS-2 | Acquisition, processing and delivery times are tracked separately; any SLA states when its clock starts. | I | PARTIAL | defined in ConOps; not yet operated |

## Traceability

Every MET row has an automated test or a runnable demonstration named in its
evidence column. Every PROPOSED row names the verification that would move it to
MET. No row is marked MET on the basis of a document alone.
