<!-- SPDX-License-Identifier: Apache-2.0 -->
# SWORT Terrain Watch *(provisional name)*

> Turn existing repeat terrain surveys into a reviewed history of changes near
> customer assets, with measurement limitations and evidence their engineers
> can inspect.

Terrain Watch is the first, deliberately narrow offer inside the SWORT Aerial
Observatory program. It works on survey data a customer **already holds**. It
has no aircraft, no sensor and no acquisition step.

**Status: demonstration ready; not paid-pilot ready.** It runs end to end on
real public elevation data and on synthetic tests. It has not been run on a
customer's data or on a real point-cloud pair, no result has been compared with
surveyed reference points, and no human review has been timed. There is no
customer.

![Review page for the real 1990 to 2009 example: selected candidate, cross-section and limitations](figures/review-real-map.jpg)

## What works now

- **Intake that refuses bad inputs.** A project manifest records the coordinate
  reference, vertical reference, units, date, source and licence of each
  survey; inputs are hashed and never modified; a mismatch is rejected with the
  specific reason and is never converted silently.
- **Two named comparison backends.** `m3c2` for point clouds (the py4dgeo
  implementation of the M3C2 method) and `dod` for elevation grids. They are
  not equivalent and each output says which was used.
- **Explicit stable areas**, split into alignment controls and independent
  checkpoints, with residuals reported before and after alignment.
- **A detection limit from the data**: independent checkpoints by slope class,
  or provider-stated uncertainty, or significance withheld.
- **Four measurement states per cell**: not observed, significance withheld,
  below detection limit, change detected. Never "no change", "stable" or
  "safe".
- **Candidates near assets**, with area, mean, median and maximum change, the
  local limit, limitations, a cross-section, and horizontal distance to the
  nearest asset.
- **History across dates** without prediction: change in one interval,
  successive change, reversal, or insufficient evidence.
- **Review and export**: a self-contained review page, reviewer decisions kept
  separate from the measurement and from any customer priority rule, and
  `findings.json`, `findings.csv`, `candidates.geojson`, `review.json`.

## Quick start

```sh
pip install -e "programs/aerial-observatory[terrain,dev]"

# 1. Synthetic three-date example (labelled synthetic everywhere)
terrain demo-synthetic --out /tmp/tw-demo
terrain demo-synthetic --out /tmp/tw-demo-pc --backend m3c2
# open /tmp/tw-demo/run/report.html in a browser

# 2. Real two-date example (data is downloaded, not stored in this repository)
python programs/aerial-observatory/tools/fetch_longyearbyen.py
terrain validate programs/aerial-observatory/examples/longyearbyen/project.json
terrain run programs/aerial-observatory/examples/longyearbyen/project.json \
    --out programs/aerial-observatory/data/runs/longyearbyen
python programs/aerial-observatory/tools/real_data_evidence.py \
    programs/aerial-observatory/data/runs/longyearbyen

# 3. Same, with the optional co-registration of elevation grids
pip install -e "programs/aerial-observatory[coreg]"
terrain run programs/aerial-observatory/examples/longyearbyen/project_coregistered.json \
    --out programs/aerial-observatory/data/runs/longyearbyen_coreg

# 4. Record a review decision, then rewrite the exports
terrain review programs/aerial-observatory/data/runs/longyearbyen \
    --set I1-C001=confirmed --note "matches the mapped glacier tongue" --reviewer "your name"
terrain export programs/aerial-observatory/data/runs/longyearbyen

# 5. Reproduce the validation record and the benchmarks
terrain matrix
terrain bench
```

Review states are `unreviewed`, `confirmed`, `rejected` and `needs_data`.
Decisions can also be made on the review page, downloaded as `review.json`, and
applied with `terrain review DIR --apply review.json`.

## What a run writes

| File | Contents |
|---|---|
| `findings.json` | everything: provenance, coverage, alignment residuals, detection limit, candidates, history, warnings, disclaimers |
| `findings.csv` | one row per candidate, with the three separate fields |
| `candidates.geojson` | candidate outlines for GIS |
| `review.json` | reviewer decisions |
| `report.html` | the review page; opens from disk, needs no server |
| `arrays_*.npz` | the per-cell grids, for anyone who wants to check the numbers |

## A project manifest

See [`examples/longyearbyen/project.json`](../../examples/longyearbyen/project.json).
The required parts are: the project's `crs`, `vertical_reference` and `units`;
at least two `surveys`, each with a file, a date, a source, and the same three
references; `stable_areas` (or `"mode": "none"`, in which case significance is
withheld unless the provider stated an uncertainty); an `alignment` method; and
optionally `assets` with a `status` of `real` or `synthetic`.

## Limits, in one place

- No real point-cloud pair has been processed; M3C2 is validated on synthetic
  clouds only. Point-cloud horizontal misalignment is diagnosed, not corrected.
- The real example is two dates of 20 m elevation grids showing glacier
  thinning, with a detection limit of metres. It is not the pilot's change
  category, has no independent ground truth, and its asset line is synthetic.
- Under M3C2 the mean magnitude of small sharp-edged features is biased low by
  20 to 30% (two recorded validation misses). Volumes are indicative only.
- Inputs must already be ground or bare-earth products. There is no
  classification and no raw-data reconstruction.
- It reports measured differences. It does not explain causes, rate risk,
  certify anything or predict failure.
- Analyst time is not measured.

## Documents

| | |
|---|---|
| [`CAPABILITY.md`](CAPABILITY.md) | what is tested, synthetic-only or missing; pipeline stages; legacy scalar demo |
| [`VALIDATION.md`](VALIDATION.md) | acceptance matrix written before the results, results, post-result changes, real-data limits |
| [`DATA.md`](DATA.md) | data provenance, licences, checksums, what is synthetic |
| [`PILOT-SOW.md`](PILOT-SOW.md) | draft statement of work for one bounded pilot |
| [`outreach/`](outreach/README.md) | buyer profile, draft emails, discovery guide, tracking template; nothing sent |
| [`SATELLITE-CONTEXT.md`](SATELLITE-CONTEXT.md) | NASA OPERA products as context, and their limits |
| [`../../finance/`](../../finance/README.md) | the existing-data pilot scenario |
| [`../decisions/0004-existing-data-first-terrain-watch.md`](../decisions/0004-existing-data-first-terrain-watch.md) | why the commercial entry was narrowed |
| [`results/`](results/) | frozen validation, benchmark, real-data and finance results |

## More of the review page

![Provenance, real and synthetic banners and warnings](figures/review-real-provenance.png)

![Candidate table: measurement state, review state and customer priority are separate](figures/review-real-candidates.png)

![History across three dates, synthetic example](figures/review-synthetic-history.png)
