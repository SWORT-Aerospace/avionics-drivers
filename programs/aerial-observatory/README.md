<!-- SPDX-License-Identifier: Apache-2.0 -->
# SWORT Aerial Observatory *(provisional name)*

> **Provisional.** "SWORT Aerial Observatory" is a working title, not a brand
> decision. **Program status: concept + software foundation.** There is no
> aircraft, no flight result, no customer, and no validated measurement chain
> here. Everything flight-related in this directory is a *proposed target* until
> verified, and the bundled data is clearly labelled **simulated**.

## Mission

Repeated regional observation of terrain and infrastructure, including timely
assessment around severe weather, to help customers **find meaningful changes
and prioritise field work**. The product is decision-ready change information
with evidence and stated limits, not raw imagery and not a single opaque score.

The ambition is a capable UAV program, but the optimisation target is useful
coverage, endurance, measurement quality, operating cost and delivery time, not
maximum aircraft performance.

## What this is, and is not

- This is a **self-contained program directory inside the resilience-kit
  repository**. It is kept separate so it can be extracted into its own
  repository later with no code changes (see "Extraction path" below).
- It does **not** depend on the GNSS resilience kit, and it does **not** make
  CSIA (a separate assurance concept, not specified here) a dependency.
- It is **not** a renamed resilience dashboard. It has its own mission,
  architecture, customers, requirements and financial model.

## Honesty rules this program holds itself to

Measured, derived, simulated and unavailable information are kept distinct;
missing evidence is never rendered as a favourable zero or as "no change";
priorities are transparent rules with a numeric rationale, never an invented
confidence percentage; aircraft operating conditions, sensor observation
conditions and delivered product quality are treated as three different things;
and identifiers are real or explicitly marked as simulation IDs.

## Contents

```
programs/aerial-observatory/
  observatory/        runnable observation-data demo (import, validate, compare, change records)
    fixtures/         SIMULATED corridor-clearance baseline + follow-up
    tests/            pytest suite (strict import, change-detection discipline)
  finance/            editable unit-economics model (all inputs illustrative)
  docs/
    CONOPS.md                concept of operations + workflow diagram
    HARDWARE-TRADE-STUDY.md  platform comparison + payload engineering budgets
    COMMERCIAL-MODEL.md      delivery models, revenue, initial-market selection
    REQUIREMENTS.md          requirements-to-verification matrix
    RESEARCH-SOURCES.md      primary-source analysis + source register
    ROADMAP.md               staged roadmap with measurable exit criteria
    decisions/               decision records (ADRs) for the major trade-offs
```

## Run the demonstration

```sh
pip install -e programs/aerial-observatory
obs demo                                  # run the bundled SIMULATED fixtures
obs validate programs/aerial-observatory/observatory/fixtures/corridor_baseline.json
obs detect BASELINE.json FOLLOWUP.json --json result.json
python programs/aerial-observatory/finance/model.py
```

`obs demo` compares a simulated baseline against a simulated follow-up along a
utility corridor and prints, per span, whether vegetation clearance changed, the
inspection priority with its numeric rationale, and which spans could **not** be
assessed (missing baseline, missing follow-up, unavailable value, or an
incompatible coordinate reference) and are reported `UNDETERMINED`, never "no
change". `--json` writes the full machine-readable change records.

## The first product

Corridor vegetation-clearance change (utility / transport). It is the entry
market recommended in [`docs/COMMERCIAL-MODEL.md`](docs/COMMERCIAL-MODEL.md) on
explicit criteria. The change-record schema and the workflow generalise to the
other candidate products (flood/storm impact, mine/construction survey, erosion
monitoring), which are evaluated in the same document.

## Extraction path

This directory is import-closed: `observatory/` imports only itself and the
standard library, `finance/` the same, and no file outside
`programs/aerial-observatory/` imports from it. To extract: move this directory
to a new repository root, keep `pyproject.toml`, and nothing else changes. Doing
that needs explicit authorisation and is **not** done here; no second remote
repository has been created.
