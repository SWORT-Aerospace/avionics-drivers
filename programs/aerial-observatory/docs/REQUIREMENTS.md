<!-- SPDX-License-Identifier: Apache-2.0 -->
# Requirements and verification matrix

Provisional. Requirements are traceable to a verification method and an honest
status. **Software and data requirements are verified now** (automated tests).
**Measurement, platform and operational requirements are PROPOSED** and cannot
be verified without hardware and field data; they are listed so the gap is
explicit, not hidden.

Verification methods: **T** test (automated), **D** demonstration (runnable),
**A** analysis, **I** inspection. Status: **MET**, **PARTIAL**, **PROPOSED**.

## Software and data (verified now)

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
| PLAT-1 | Repeat lines flown within a defined tube so a follow-up is comparable to its baseline. | T (flight) | PROPOSED | links to SWORT navigation-resilience work |
| PLAT-2 | Flight-critical control is isolated from mission processing; a payload fault cannot affect flight control. | A/T | PROPOSED | design principle; no certification claimed |
| OPS-1 | Go/no-go separates aircraft operating conditions from sensor observation conditions. | I | PROPOSED | ConOps stage 4 |
| OPS-2 | Acquisition, processing and delivery times are tracked separately; any SLA states when its clock starts. | I | PARTIAL | defined in ConOps; not yet operated |

## Traceability

Every MET row has an automated test or a runnable demonstration named in its
evidence column. Every PROPOSED row names the verification that would move it to
MET. No row is marked MET on the basis of a document alone.
