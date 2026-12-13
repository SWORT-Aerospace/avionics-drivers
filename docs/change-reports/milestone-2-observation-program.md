<!-- SPDX-License-Identifier: Apache-2.0 -->
# Change report: airborne-observation program + resilience-kit evidence hardening

> **Later note (2026-12-01).** The commercial hypothesis, the "single next
> experiment" and parts of the research summary in this report are superseded
> by [milestone 3](milestone-3-terrain-watch.md): the entry is now an
> existing-data pilot (DECISION 0004), and six research statements were
> corrected in `RESEARCH-SOURCES.md`. This report is kept as written.

Branch `claude/trustworthy-grading`, on top of commit `54b6a23`. Two logical
change groups: (A) resilience-kit honesty/evidence, (B) a new, separate airborne-
observation program with a runnable software foundation. No flight, customer,
certification or government affiliation is claimed anywhere.

## What changed, in plain language

**A. Resilience kit (honesty + evidence):**
- Replaced the unsupported "DISTRIBUTION STATEMENT A. Approved for public
  release..." wording in the ground station (strip, footer, and imported-record
  branch) with accurate repository language: "Public repository, Apache-2.0
  licensed. No official distribution determination." Updated the ground-station
  README to match.
- Added a **hardware-bench validation plan** (`docs/harness/HARDWARE-BENCH-VALIDATION.md`):
  equipment, procedure, recorded evidence, pass/fail criteria. It is marked
  **plan only, not executed**; no result in the repo comes from hardware.
- Added an **evidence-bundle definition** (`docs/harness/EVIDENCE-BUNDLE.md`)
  that lists the bundle contents and states the **checksum-vs-truth**
  distinction: a SHA-256 proves a file is unaltered (integrity), not that the
  measurement is correct (validity), and the simulated-vs-hardware labelling rule.

**B. SWORT Aerial Observatory (provisional) - new program under `programs/aerial-observatory/`:**
- A runnable observation-data foundation (`observatory/`): strict import +
  validation, raw-preserving load, a change-detection engine, and a CLI (`obs
  validate | detect | demo`). First product: corridor vegetation-clearance change.
- Clearly-labelled **simulated** fixtures and a pytest suite.
- An editable **unit-economics model** (`finance/`) with every input flagged
  illustrative and a visible warning to that effect.
- Program docs: mission/README, ConOps (+ diagram), hardware trade study with
  payload budgets, research source register, commercial model, requirements-to-
  verification matrix, roadmap with exit criteria, and three decision records.
- Top-level README now separates the two programs; a CI job runs the observatory
  tests, demo and finance model.

## What works now (verified)

- `obs demo` runs end-to-end on the simulated corridor fixtures and prints, per
  span, the clearance change, a rule-based priority with a numeric rationale, and
  the spans it cannot assess (`UNDETERMINED`, never "no change").
- `observatory` pytest: **22 passed**. Strict import rejects malformed sets with
  specific reasons; a value present while "unavailable" is rejected; missing
  baseline/follow-up, unavailable values and incompatible references all yield
  `UNDETERMINED`; no record invents a confidence percentage; every change record
  carries evidence, method, version and review state.
- `finance/model.py` runs and prints contribution/survey, break-even and
  sensitivity, warning that all inputs are illustrative.
- Resilience kit unchanged and still green: **75 Python passed / 2 skipped**,
  **18 Node passed**, ground station renders with no console errors, grade **D**,
  `resilience-grade/2`.

## What is still a proposal or simulation

- The entire aircraft, sensors, flight performance and measurement chain are
  **proposed targets or TBD** - there is no hardware, no flight, no measured
  product quality.
- All observation fixtures are **simulated**; no detection performance is
  validated.
- All finance inputs are **illustrative placeholders**, not quotes.
- The resilience hardware-bench plan is **not executed**.
- The commercial choices are **strategic judgement, not validated demand**.

## Research sources and the decisions they influenced

Read on 2026-12-01 (`docs/.../RESEARCH-SOURCES.md`): NASA Global Hawk + HS3
(split-role, pre/during/post storm CONOPS), **UAVSAR** (flight-line precision as
a measurement enabler - ties to SWORT's navigation work; calibration required),
NISAR (all-weather SAR, repeat-cycle, Cal/Val; orbital does not transfer), SWOT
(water-change concept; airborne complements satellite cadence), **Fugro/WPD**
(our closest product analogue: clearance/encroachment change, business-rule
priority, weeks turnaround), **ICEYE** (storm-response flood product; satellite
constellation revisit is the limit a UAV cannot match). The user's "XTECH
Interceptor" paper was **not supplied**; it is listed as missing, not invented.
These led to: entry market = corridor monitoring + storm-response add-on
(DECISION 0002); partner-aircraft-first, evidence-gated capital (0003); separate
self-contained program (0001).

## Verification results

- `programs/aerial-observatory`: 22 passed (pytest), `obs demo` and
  `finance/model.py` run.
- `harness`: 75 passed, 2 skipped. `groundstation/srk-assess.test.cjs`: 18
  passed. License-header check: OK. No em/en dashes in changed files.
- Ground station rendered headless (desktop): no console errors; distribution
  wording corrected. Narrow-width and the observatory CLI were exercised; the
  observatory has no browser UI to screenshot.
- **Not run:** any hardware; any real observation data; the full C/SITL CI
  matrix (unchanged by this work).

## Commercial hypothesis and its unvalidated assumptions

Hypothesis: **recurring corridor monitoring with storm-response surveys as an
add-on** is the entry business. Unvalidated: that a customer will pay for
on-demand/higher-resolution corridor coverage over an incumbent fleet product;
every cost and price in the finance model; the weather-abort rate; partner-sortie
availability and cost; achievable repeat-line precision; and delivered clearance
uncertainty. Acceptance is defined by agreed coverage/quality/evidence/delivery,
not flight hours.

## The single next experiment that most reduces uncertainty

Run **one real corridor baseline/follow-up pair** (open or customer lidar)
through the `observatory` pipeline and have a domain reviewer judge the change
records, with a measured clearance uncertainty against a surveyed reference
(Roadmap Phase 1, requirement MEAS-1). It simultaneously tests the product's
usefulness and the hardest measurement claim, at the lowest cost, before any
aircraft commitment.
