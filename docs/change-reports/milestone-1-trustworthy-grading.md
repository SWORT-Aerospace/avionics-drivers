<!-- SPDX-License-Identifier: Apache-2.0 -->
# Change report: evidence-backed assessments and trustworthy grading

Milestone 1. Baseline commit `1ca6c8b`. This change makes the ground station
and the scorer say only what the recorded evidence supports, and makes the
Python scorer the single source of a grade. It adds no aircraft features, no
hardware claims, and no visual redesign; the black-and-gray appearance is
unchanged.

## What was wrong

Exercised directly, the assessment and grading logic turned missing or
ambiguous evidence into favourable, confident results:

| Input | Old behaviour |
|---|---|
| No position-error measurement before the event | "NOMINAL ... agree within 0 m" |
| No ground truth during the event | "ATTACK CONTAINED ... within 0 m" |
| Displacement with an EKF value of 0.10 (alarm 0.80) | "the estimator is rejecting the true GPS" |
| `NO_DATA` after the event | "RECOVERED" |
| Seven duplicate S1 PASS records, no baseline | overall grade **A** in the browser |
| A `NO_DATA` replicate beside a passing one | hidden; scenario read as PASS |
| Truncated, errored, or stale record | scored as if complete |
| Flights from different campaigns/autopilots | combined into one grade |
| Any departure from GUIDED | counted as a "failsafe" that caps the verdict |

Root causes: the browser recomputed its own grade (`overallGrade`) by counting
flights rather than requiring the correct unique scenarios; `assess()`
substituted `0` for missing values, inferred cause from the scenario label and
a single EKF metric, and treated every mode change as a failsafe; the Python
scorer's `_aggregate` hid `NO_DATA` behind `PASS`, had no completeness or
identity gates, and softened a large excursion whenever the mode left GUIDED.

## What changed

**Scorer (`response.py`, `scorecard.py`).**
- Explicit `evidence` state per flight: `OK`, `NO_HOLD`, `NO_GROUND_TRUTH`,
  `INCOMPLETE`, `STALE`. Any non-`OK` flight is `NO_DATA`; its numbers are
  `None`, never `0`. Ground truth must cover the fault window itself.
- Mode change, recovery mode, containment and recovery are separate fields
  (`mode_changed`, `mode_after`, `mode_change_latency_s`, `entered_recovery`,
  `contained`, `recovered`). A large excursion is no longer softened just
  because the mode changed; recovery is "not established" when there is no clean
  recovery window. "Failsafe", as a cause, is never asserted.
- `_aggregate` surfaces `NO_DATA` (one bad replicate makes the scenario
  `NO_DATA`). `build_scorecard` withholds a complete grade, with specific
  reasons, unless baseline, every scenario, every declared replicate, unique
  identities, compatible campaign/autopilot identities, and fully scored
  replicates are all present. `grade == "withheld"` is distinct from `F`.
  `failsafe_rate` is renamed `recovery_rate`; scorecards carry `grading_version`.

**Browser (`groundstation/`).**
- The viewer no longer grades. `export_groundstation.py` ships the authoritative
  scorecard (`window.SWORT_SCORECARD`); the page displays it and shows `n/a`
  when it is withheld or absent.
- Assessment, parsing and the grade badge moved into `srk-assess.js`, a pure
  module with no DOM, tested under Node (`srk-assess.test.cjs`). Missing
  evidence reads `UNAVAILABLE`; the EKF ratio is shown as a recorded metric with
  no acceptance/rejection claim; the scenario name is a configured test
  condition, not a detected cause.
- Recorded vehicle telemetry and simulator reference are separate panels.
  Live assessment values use the discrete sample at or before the selected time
  (no future-interpolated value feeds a claim). Displacement is shown as
  now / max-so-far, with the whole-run peak in the header. The fabricated
  per-scenario tail number is replaced by a single `SIM-AC-01` label; imported
  text is HTML-escaped; `idxAt` returns the last sample at the end of a record.
- A dragged-in record is replayed but marked `IMPORTED` / ungraded, kept apart
  from the bundled run, with malformed lines reported.

## Which tests demonstrate the correction

- `harness/tests/test_grading_integrity.py` (new, 15 tests): missing ground
  truth, truncated and errored records, unrelated vs recovery mode changes,
  `NO_DATA` not hidden behind `PASS`, and withholding for missing baseline,
  missing scenario, missing/duplicate replicate, mixed identities, and an
  incomplete replicate.
- `groundstation/srk-assess.test.cjs` (new, 13 tests): the five browser display
  defects above, the mode-change-is-not-a-failsafe cases, the withheld/absent
  grade badge, the `idxAt` end-of-record fix, import-is-ungraded, and a
  UI-vs-backend agreement check that the viewer's grade and each per-scenario
  end-state match the exported scorecard.
- `harness/tests/test_resilience.py` updated to the separated vocabulary.
- CI runs the Node tests in a new `ground station` job.

All Python tests (74 passed, 2 skipped) and all Node tests (13) pass. The
interface was inspected in a real browser at desktop, narrow (390 px) and 200%
zoom with no console errors; the committed screenshot was regenerated.

## Whether historical results changed when rescored

No. The committed ArduCopter 4.7.3 SITL run still grades **D (5/14)** under the
new scorer, with the same per-scenario verdicts and excursions. The original
scorecard is preserved as `scorecard.v1.{json,html}`; the rescored one is
stamped `grading_version: resilience-grade/2`. The frozen `standard-v1` suite
SHA is unchanged (the per-scenario hard-cap is computed, not stored, so
`PassCriteria` and the suite hash are untouched).

## What remains unverified / out of scope

Deliberately left for later milestones in the broader plan:
- The strict importer (schema-version validation, finite-number and
  coordinate-pair checks, per-line error reporting beyond a count, strict
  rejection as the default) is only partially done: imports are escaped, kept
  separate, ungraded, and count malformed lines, but are still parsed
  leniently.
- Provenance and identity fields (run ID, replicate ID, evidence source,
  reference source; per-record provenance footer) are not yet modelled; the
  footer still reads as a simulator replay.
- A full published evidence bundle (hashes, run manifest, one regenerating
  command) is not assembled here.
- Hardware bench work is explicitly deferred.
