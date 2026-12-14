<!-- SPDX-License-Identifier: Apache-2.0 -->
# SWORT Aerial Observatory *(provisional name)*

> **Provisional.** "SWORT Aerial Observatory" and "SWORT Terrain Watch" are
> working titles, not brand decisions. There is no aircraft, no flight result,
> no customer, no paid pilot and no validated measurement chain. Everything
> flight-related in this directory is a proposed target.

## What this program is now

The long-term program is repeated observation of terrain and infrastructure.
The first offer is much narrower, and uses no aircraft at all:

**SWORT Terrain Watch**: turn existing repeat terrain surveys into a reviewed
history of changes near customer assets, with measurement limitations and
evidence their engineers can inspect.

It is for a surveying, civil or geotechnical firm that already holds repeat
surveys of a site. The first change category is exposed-ground erosion and
deposition near infrastructure. See
[DECISION 0004](docs/decisions/0004-existing-data-first-terrain-watch.md).

**Start here: [`docs/terrain-watch/README.md`](docs/terrain-watch/README.md).**

A second, separate line of work lives beside it: the **adaptive-observation
demonstrator**, a simulation-only experiment on whether a science module
should use navigation quality when deciding what to re-measure. Its primary
hypothesis was not supported. See
[`docs/adaptive-observatory/README.md`](docs/adaptive-observatory/README.md).

## What works now

| | State |
|---|---|
| Repeat-survey comparison pipeline (`terrain`), two named backends | runs end to end; 32 tests |
| Evidence roles (calibration, validation, held-out) reported by every run | working; the real example's held-out check **failed** (see VALIDATION section 5) |
| Real public two-date example (Svalbard, 1990 and 2009, elevation grids) | runs with pinned, checksummed data; plausibility evidence only |
| Synthetic acceptance matrix, written before the results | 16 of 18 cases met; 2 recorded misses |
| Review page and exports (JSON, CSV, GeoJSON) | working |
| Existing-data pilot finance scenario | working; planning figures, not measurements |
| Pilot statement of work and outreach pack | drafted; **nothing sent** |
| Adaptive-observation demonstrator (`adaptobs`): interfaces, pod emulator, planner, constraint checker, evaluation harness, replay console | runs; 26 tests; simulation and replay only; two protocol versions evaluated; integrated design did not beat adaptive-alone on verified coverage in either |
| Legacy scalar demo (`obs`) | still runs; 22 tests; an example, not the product |

## What does not exist

A run on a customer's data or on a real repeat point-cloud pair (the one real
point-cloud run is a no-change test within a single campaign); three real dates of
one site; any comparison with surveyed reference points; a timed human review;
point-cloud co-registration; a customer, a conversation with one, or a price
anyone has agreed to.

## Quick start

```sh
pip install -e "programs/aerial-observatory[terrain,dev]"
terrain demo-synthetic --out /tmp/tw-demo        # SYNTHETIC three-date example
python programs/aerial-observatory/tools/fetch_longyearbyen.py
terrain run programs/aerial-observatory/examples/longyearbyen/project.json \
    --out programs/aerial-observatory/data/runs/longyearbyen
terrain matrix                                   # the validation record
python programs/aerial-observatory/finance/pilot_model.py
pytest programs/aerial-observatory -q
```

Open the `report.html` a run writes. More commands, including the optional
co-registration and the review workflow, are in the
[Terrain Watch README](docs/terrain-watch/README.md).

## Honesty rules this program holds itself to

Measured, derived, simulated and unavailable information are kept distinct.
Missing evidence is never rendered as a favourable zero or as "no change".
Ground is never called safe or stable. Priorities are a customer's own stated
rules, never an invented confidence or trust score. Real and synthetic data,
and real and synthetic asset geometry, are labelled on every output. A
validation case that misses its criterion is recorded as a miss.

## What this is, and is not

- A **self-contained program directory inside the resilience-kit repository**,
  kept separate so it can be extracted later with no code changes.
- It does **not** depend on the GNSS resilience kit, and CSIA (a separate
  assurance concept) is not a dependency.
- It claims no NASA involvement, endorsement or licence. No NASA data is used.

## Contents

```
programs/aerial-observatory/
  terrainwatch/       Terrain Watch: project intake, comparison, limits, candidates,
                      history, review page, exports, validation matrix, tests
  adaptiveobs/        adaptive-observation demonstrator: interface records, pod emulator,
                      planner, constraint checker, coordinator, replay console;
                      evalharness/ holds truth and is never imported by the rest
  examples/           the real two-date example project (data is downloaded, not stored)
  tools/              data fetch with checksums; real-data plausibility evidence
  finance/            existing-data pilot scenario (current); acquisition scenario (historical)
  observatory/        LEGACY scalar demo on simulated per-span values
  docs/
    terrain-watch/           README, capability table, validation, data provenance,
                             pilot statement of work, outreach pack, satellite context,
                             frozen results, figures
    adaptive-observatory/    README, architecture, frozen protocol, results, resilience
                             integration, pod interface and budget, design-partner
                             brief, unsent drafts, frozen outputs
    decisions/               decision records 0001 to 0004
    RESEARCH-SOURCES.md      source register, access status, and corrections
    ROADMAP.md               phases with measurable exit criteria
    REQUIREMENTS.md          requirements-to-verification matrix
    COMMERCIAL-MODEL.md      original commercial reasoning, partly superseded
    CONOPS.md, HARDWARE-TRADE-STUDY.md   the later, airborne stage; proposals only
```

## The legacy scalar demo

```sh
obs demo
obs detect BASELINE.json FOLLOWUP.json --json result.json
```

`obs` compares one prepared number per corridor span between a simulated
baseline and a simulated follow-up. It reads no survey data and has no
alignment, detection limit or uncertainty. It is kept as an example of the
change-record discipline. It is not Terrain Watch and is not shown to
prospects. See [`docs/terrain-watch/CAPABILITY.md`](docs/terrain-watch/CAPABILITY.md).

## Extraction path

This directory is import-closed: `terrainwatch/`, `observatory/` and `finance/`
import only themselves, the standard library and the optional third-party
packages named in `pyproject.toml`, and no file outside
`programs/aerial-observatory/` imports from it. To extract: move this directory
to a new repository root and keep `pyproject.toml`. That needs explicit
authorisation and is **not** done here; no second remote repository has been
created.
