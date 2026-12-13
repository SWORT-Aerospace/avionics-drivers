<!-- SPDX-License-Identifier: Apache-2.0 -->
# Terrain Watch validation

> **Read section 5 first.** It corrects how the evidence in sections 2 to 4
> should be labelled (validation, not held-out evaluation) and records a
> held-out check on the real example that failed.

## 1. Acceptance matrix (written before any result was produced)

These criteria were fixed before the comparison code was run on any data. They
were not adjusted afterwards to make an output look better; section 3 records
every parameter that was changed after first results, and why.

"LoD" is the level of detection at 95%: a difference smaller than it cannot be
told from measurement noise. A cell "below the detection limit" is never
reported as "no change".

| ID | Case | Data | Acceptance criterion |
|---|---|---|---|
| V1a | Identical survey compared with itself | synthetic | zero candidates; no cell reported as detected change |
| V1b | Same surface, two independent noise realisations (no real change) | synthetic | cell-level false-detection rate <= 7.5% (nominal 5%); candidates <= 2 per 10,000 compared cells |
| V2 | Known erosion and deposition patches, magnitude >= 3 x LoD, >= 25 cells | synthetic | each found as one candidate with the right sign; mean magnitude within 20% of truth; >= 80% of true cells recovered |
| V3a | Vertical bias of 0.5 m added to the second survey, alignment off | synthetic | stable-area residual median reports the bias within 10%; a systematic-offset warning is raised |
| V3b | Same bias, vertical-offset alignment on | synthetic | residual median on **independent** checkpoints within 0.05 m of zero; the real patch magnitude outside stable areas is preserved within 20% (alignment must not remove real change) |
| V3c | Horizontal shift on sloping terrain | synthetic | a slope-dependent-error warning is raised; false candidates on stable terrain stay <= 2 per 10,000 cells |
| V4 | A region missing from the second survey, with a real change inside it | synthetic | those cells are `no_data`; no candidate there; coverage gap reported; the hidden change is not reported as below-detection or no-change |
| V5 | Second point cloud at one quarter of the density | synthetic | no systematic false change (V1b bounds hold); LoD is larger where sparse; a >= 3 x LoD patch is still found |
| V6 | CRS, vertical reference or unit mismatch; file CRS differs from declared | synthetic | project rejected before comparison, with the specific reason |
| V7 | Real change at 0.3 x LoD | synthetic | not flagged; state `below_detection_limit` |
| V8 | Three dates, abrupt step only in the second interval | synthetic | nothing detected there in interval 1; full magnitude (within 20%) in interval 2; history class `single_interval_change` |
| V9 | Three dates: same-sign change in both intervals; opposite signs; a gap in one interval | synthetic | classes `successive_change`, `reversal`, `insufficient_evidence` respectively |
| V10 | Real two-date terrain data | real | pipeline completes with full provenance; residuals on independent checkpoints reported before and after alignment; share of detected change inside independently mapped glacier outlines reported. **No accuracy claim**: see section 4 |

False findings are measured in V1b, V3c and V5; missed changes in V2, V5 and V7.
Synthetic performance is not real-world detection accuracy.

## 2. Results

Reproduce with `terrain matrix` (under 10 seconds) or `pytest
programs/aerial-observatory`. The frozen record is
[`results/validation_matrix.json`](results/validation_matrix.json); the matrix
is deterministic (fixed seeds), and `terrain matrix --json` reproduced every
metric exactly on 2026-12-01. Environment: Python 3.13.18, py4dgeo 1.2.1,
numpy 2.5.3, scipy 1.18.1, rasterio 1.5.2, laspy 2.7.0, xdem 0.2.3, 4 CPUs.

**16 of 18 pre-registered synthetic cases meet their criterion. Two do not, and
they are recorded as misses, not redefined.**

| ID | Backend | Result | Measured |
|---|---|---|---|
| V1a | dod | meets | 0 candidates, 0 detected cells |
| V1a | m3c2 | meets | 0 candidates, 0 detected cells |
| V1b | dod | meets | cell false-detection rate 4.93%; 0.63 false candidates per 10,000 cells |
| V1b | m3c2 | meets | cell false-detection rate 0.02%; 0 false candidates |
| V2 | dod | meets | 1.0 m patches (3.6 x LoD): each found once with the right sign; recall 100%; mean magnitude error 0.7% (lowering), 1.8% (gain) |
| V2 | m3c2 | **MISS** | 0.3 m patches (9 x LoD): each found once with the right sign; recall 100%; **mean magnitude error 24.1% (lowering), 20.1% (gain)** against a 20% criterion; median error 9.5% and 7.3% |
| V3a | dod | meets | stable-area median 0.4992 m for a 0.5 m bias; offset warning raised |
| V3b | dod | meets | independent-checkpoint median 0.0016 m after alignment; planted patch preserved (mean absolute error 0.011 m, recall 100%) |
| V3c | dod | meets | misregistration warning raised; shift estimated at 1.17 m east for a true 1.5 m; cell false-detection rate 1.33%; 0 false candidates |
| V4 | dod | meets | all 448 gap cells are `no_data`; 0 candidate cells in the gap; gap reported |
| V4 | m3c2 | meets | all 448 gap cells are `no_data`; 0 candidate cells in the gap |
| V5 | m3c2 | meets | cell false-detection rate 0.15%; 0 false candidates; median LoD 0.033 m at equal density, 0.050 m at one quarter density; patch found, recall 86.6% |
| V6 | dod | meets | each of five incompatibilities rejected before comparison with its specific reason (CRS, vertical reference, units, file CRS differs from declared, grids differ) |
| V7 | dod | meets | 0.083 m planted against a 0.278 m limit: no candidate; 91% of the patch reported `below_detection_limit` |
| V8 | dod | meets | 0 candidate cells in interval 1; interval 2 mean magnitude error 0.01%; class `single_interval_change` |
| V8 | m3c2 | **MISS** | 0 candidate cells in interval 1; class `single_interval_change`; **interval 2 mean magnitude error 29.3%** against a 20% criterion; median error 14.3% |
| V9 | dod | meets | `successive_change`, `reversal`, `insufficient_evidence` at the planted locations; `no_candidate_in_any_interval` where the planted change was below the limit |
| V9 | m3c2 | meets | same four classes |
| V3d* | dod | meets (post-hoc) | with the opt-in xdem co-registration, the 1.5 m shift is estimated at 1.485 m; independent-checkpoint spread 0.272 m without, 0.123 m with; planted patch preserved |

`V3d*` was added after first results (see section 3) and is **not** part of the
pre-registered count.

### The two misses

Under M3C2 the **mean** magnitude of a small, sharp-edged patch is biased low by
20 to 30%. M3C2 averages the points inside a cylinder around each core point;
where the cylinder straddles the patch edge it mixes changed and unchanged
ground, so edge cells under-report and pull the candidate mean down. The patches
are found, at the right place, with the right sign and full recall, and the
**median** magnitude is within 7 to 14%. The criterion was written for the mean,
so both cases stand as misses. They are pinned in
`terrainwatch/tests/test_matrix.py`: if either starts passing, or any other case
starts missing, the test suite fails until this record is updated.

Consequence for use: with the M3C2 backend, quote the median change of a
candidate, treat the mean and any volume of a small feature as a lower bound,
and do not sell volumes.

### False findings and missed changes

- **False findings** (no real change present): at most 4.93% of cells and 0.63
  candidates per 10,000 cells (V1b, V3c, V5). The cell rate is close to the 5%
  the limit allows by construction; the minimum candidate size is what keeps
  isolated noise cells from becoming candidates.
- **Missed changes**: none of the planted features at 3 x LoD or more was missed
  (V2, V5, V8, V9). Change at 0.3 x LoD is, as intended, not found (V7), and is
  reported as below the detection limit, not as "no change".
- These are rates on synthetic terrain with independent Gaussian noise. Real
  survey error is spatially correlated and heavier-tailed (section 4), so these
  numbers are **not** real-world detection accuracy.

### Compute time (measured) and analyst time (not measured)

From [`results/benchmarks.json`](results/benchmarks.json), on 4 CPUs, synthetic
inputs, comparison only (report writing excluded). Produced with `terrain bench
--dod-sides 1000 2000 4000 --m3c2-points 250000 1000000 4000000 8000000`:

| Backend | Size | Comparison time |
|---|---|---|
| dod | 1,000,000 cells | 0.20 s |
| dod | 4,000,000 cells | 0.78 s |
| dod | 16,000,000 cells | 3.52 s |
| m3c2 | 248,000 points per survey, 31,000 core points (1.6 MB LAZ per survey) | 1.06 s |
| m3c2 | 1.0 million points per survey, 125,000 core points (6.9 MB) | 1.56 s |
| m3c2 | 4.0 million points per survey, 500,000 core points (28.6 MB) | 7.30 s |
| m3c2 | 8.0 million points per survey, 1,000,000 core points (58.3 MB) | 15.51 s |

Peak memory over the whole benchmark was 1.77 GB. Nothing larger than 8 million
points per survey or 16 million grid cells has been run. The real example
(1.3 million cells) takes 4.8 s end to end without co-registration and 6.1 s
with it, including reading the inputs and writing every output.

**Analyst time has not been measured.** No human has reviewed a set of
candidates with this tool, so there is no reviewer-minutes-per-candidate figure
and no comparison with a manual workflow. The 8 specialist hours in the pilot
finance scenario are a planning hypothesis, not a measurement. No manual
benchmark was invented.

## 3. Changes made after first results

Every change to code or parameters after the first run is listed. **No
acceptance criterion in section 1 was changed.**

| # | What changed | Why | Effect on the matrix |
|---|---|---|---|
| 1 | History classes are decided from candidate membership, not from single cells | The first version classified cells: 1,078 cells came out as "reversal" where about 368 were planted. Two intervals share the middle survey, so its noise appears with opposite sign in both and fakes reversals cell by cell | V9 moved from wrong class counts to the planted classes. The class once called "no change detected" was renamed `no_candidate_in_any_interval` |
| 2 | M3C2 results are kept only where **both** surveys have points in the cell | M3C2 could return a distance for a core point the later survey never observed, by reaching neighbouring points | V4 (m3c2) moved from failing to meeting |
| 3 | Point-cloud grid extent tolerates LAZ coordinate quantisation (1 mm) | Quantised coordinates overshot the extent and made the grid one cell too wide | None on results; a grid-shape defect |
| 4 | A horizontal-shift diagnostic was added: least-squares fit of stable-ground residuals against the terrain gradient | V3c first ran with no warning at all for a 1.5 m shift | V3c moved from failing to meeting. The diagnostic reports; it never corrects |
| 5 | An opt-in co-registration adapter around xdem (Nuth and Kaab) for elevation grids, accepted only if it improves the **independent** checkpoints by more than 2% | The real example showed an apparent 10.8 m horizontal shift that a vertical offset cannot remove. On small smooth synthetic grids xdem returned poor or diverging solutions, hence the acceptance rule | New post-hoc case `V3d*`. A rejected solution leaves the surveys unaligned and raises a warning |
| 6 | The empirical detection limit changed twice. First `1.96 x NMAD + abs(median)`. Then the 95th percentile of absolute checkpoint residuals. Final: **the larger of the two**, per slope class | The first rule assumes a Gaussian. Real residuals are heavier-tailed: 7.5% of off-glacier cells were flagged. The percentile fixed that but let structured misregistration error through in V3c (25 false candidates per 10,000 cells) | The final rule is never less conservative than either earlier one. V1b and V3c meet their bounds under it |
| 7 | Map rendering: candidates in full colour, isolated over-limit cells faint | Isolated noise cells read as findings | Presentation only |

Item 6 is the one closest to tuning, and it was driven by the real example, so
it is stated plainly: the detection-limit rule was changed after seeing real
data, in the conservative direction only. The synthetic criteria were not
touched, and the real example has no pass or fail criterion that the change
could have been aimed at.

## 4. Limits of the real-data example (V10)

What was run: the Norwegian Polar Institute elevation models of the Longyearbyen
area for 1990 and 2009 (20 m grid, 985 x 1332 cells, EPSG:25833), with ground
outside the mapped glacier outlines (buffered by 100 m) declared as stable. See
[`DATA.md`](DATA.md) for sources, licence and checksums. Results are frozen in
[`results/real_data_evidence.json`](results/real_data_evidence.json) and were
reproduced exactly on 2026-12-01.

| | Vertical offset only | With xdem co-registration |
|---|---|---|
| Applied | -2.333 m vertical | east +9.09 m, north +2.73 m, up -1.99 m |
| Independent checkpoints after: median | -0.052 m | -0.020 m |
| Independent checkpoints after: robust spread (NMAD) | 3.27 m | 2.42 m |
| Apparent horizontal shift remaining | 10.80 m (not corrected) | 1.65 m |
| Detection limit by slope class (0 to 10, 10 to 30, over 30 degrees) | 4.55, 7.93, 16.06 m | 4.47, 5.93, 8.72 m |
| Candidates (of which at least 1 ha; at least 10 ha) | 2,006 (397; 56) | 1,990 (412; 70) |
| Share of detected lowering area inside glacier outlines | 84.4% | 82.7% |
| Share of detected gain area inside glacier outlines | 8.3% | 7.0% |
| Cells detected on glacier; off glacier | 51.3%; 4.3% | 62.1%; 4.9% |
| Of the 20 largest candidates, mostly on glacier | 20 | 19 |

Glaciers cover 13.5% of the site. What this does and does not show:

1. **It is a plausibility check, not an accuracy validation.** There is no
   independent measurement of elevation change for this site in this
   repository. Lowering concentrating inside independently mapped glacier
   outlines is what glacier thinning would produce; it says nothing about
   whether the magnitudes are right.
2. **The off-glacier rate of 4 to 5% is not a finding.** The limit is set from
   the 95th percentile of residuals on stable checkpoints, so about 5% of
   stable cells exceed it by construction. Most candidates **by count** are
   small off-glacier clusters; they are neither confirmed nor dismissed here.
3. **The detection limit is metres, not centimetres.** These are 20 m
   photogrammetric elevation models. Nothing about centimetre-level erosion can
   be concluded from this example.
4. **It is the wrong change category for the pilot.** This is glacier thinning,
   not exposed-ground erosion and deposition near infrastructure. It was chosen
   because it is real, legally reusable, pinned and reachable from this
   environment.
5. **Two dates only.** The three-date history (V8, V9) is exercised on
   synthetic data only. No third real acquisition was manufactured.
6. **Elevation grids only.** No real point-cloud pair has been processed, so
   the M3C2 backend is validated on synthetic clouds only.
7. **The asset line is synthetic.** Asset distances in the real example
   illustrate the workflow and describe no real infrastructure.
8. **The stable-area declaration is ours.** "Outside the glacier outlines" was
   chosen by us from a public layer; it includes permafrost slopes and
   riverbeds that may have moved. A customer project needs stable areas the
   customer's engineer agrees with.
9. **No human review took place.** Every candidate in the real run is
   `unreviewed`.
10. **The vertical datum is as stated by the source** ("height above mean sea
    level"), not further specified; both surveys come from the same provider
    and product family.

## 5. Evidence roles, corrected on 2026-12-13

Sections 1 to 4 are kept as written. This section corrects how their evidence
should be labelled, and adds one new measurement. No acceptance criterion and
no detection-limit rule was changed.

### What the earlier wording got wrong

The pipeline calls one set of stable cells "independent checkpoints". They are
independent of the alignment fit and of nothing else. The same cells were used
for three decisions:

1. to **accept or reject** a co-registration solution (change 5 in section 3);
2. to **set** the detection limit (the 95th percentile of their own residuals);
3. to **report** the residual after alignment and the off-glacier rate.

So the "about 5% of stable cells exceed the limit" in section 4 was true by
construction on the cells that defined the limit, and the reported checkpoint
spread was measured on the cells that selected the alignment. Those are
validation numbers. They were not held-out evaluation, and should not have
been read as such. The split was also an interleaved checkerboard, and
neighbouring cells of an elevation model share error, so even for the
alignment the independence was weaker than the word suggests.

| Role | Cells | Used for | Status of numbers measured on them |
|---|---|---|---|
| Calibration | alignment-control blocks | fitting the vertical offset or the co-registration | in-sample |
| Validation | checkpoint blocks ("independent checkpoints" in the output) | accepting a co-registration; setting the detection limit | development evidence; optimistic for false-detection rate |
| Held-out evaluation | none until this section | nothing | did not exist in milestone 3 |

Also development evidence, not evaluation: the whole real example, because
detection rule 6 was revised after looking at all of its off-glacier cells;
and the synthetic matrix cases V3c and V4, which changes 2 and 4 were made to
satisfy. The synthetic criteria themselves were fixed first and never moved,
which is why the two M3C2 magnitude misses (V2, V8) still stand as misses.

### What changed in the code

A project may now declare a third role
(`stable_areas.split.holdout: {side, fraction, guard_m}`): a contiguous region,
separated by a guard band, that is excluded from the alignment fit, from the
co-registration acceptance test and from the detection limit. After everything
else is fixed, the pipeline reports the residual there and the share of its
stable cells that exceed the detection limit (`held_out_evaluation`). Every
run now carries an `evidence_roles` block; a run without a hold-out says it
has no held-out evidence. Without the option, outputs are numerically
unchanged: the acceptance matrix and the 60 existing tests reproduce.

### New measurement: the real example with the eastern quarter held out

The region (east, 25% of the grid, 1000 m guard band) was written into the
project files before the pipeline was run on it, and it was run once. The
detection rule is the milestone-3 rule, unchanged. Frozen in
[`results/heldout_evidence.json`](results/heldout_evidence.json); reproduce
with `terrain run examples/longyearbyen/project_coregistered_heldout.json`.

| | Vertical offset only | With co-registration |
|---|---|---|
| Held-out stable cells | 248,291 | 248,291 |
| Median residual on validation checkpoints | -0.05 m | -0.01 m |
| **Median residual on held-out stable ground** | **+2.93 m** | **+2.67 m** |
| Robust spread (NMAD), validation; held-out | 2.87 m; 2.06 m | 2.05 m; 1.76 m |
| **Held-out stable cells over the detection limit** (nominal 5%) | **19.5%** | **17.7%** |
| The same, by slope class (0 to 10, 10 to 30, over 30 degrees) | 28.4%, 11.4%, 2.0% | 18.0%, 21.3%, 7.8% |

**This is a failed check, recorded as one.** The detection limit derived on
interleaved checkpoints does not transfer to ground 1 km away: there the
stable-ground difference is offset by nearly 3 m and three to four times as
many cells exceed the limit as the limit allows for. A single site-wide shift
does not describe the disagreement between these two elevation models; the
error varies across the site.

What it does and does not show:

- It does show that the false-detection rate quoted in section 4 was
  optimistic, and that candidates in a region with no nearby stable control
  are not supported by the stated limit.
- It does not show which survey is wrong, or whether part of the offset is
  real ground change on terrain we declared stable (limit 8 in section 4).
- It is still the same dataset that the detection rule was developed on. The
  region was held out of the fitting, not out of our earlier viewing. An
  independent dataset remains missing.
- It is not a ground-truth accuracy test. No surveyed reference points exist
  for this site in this repository.

Consequence for use, added to the list in section 2: do not quote a single
site-wide detection limit for a real project. Either require stable control
distributed across the site, including near every area of interest, or report
a held-out region and widen the limit to what it shows.

## 6. Real point clouds with no change expected (2026-12-13)

Until this section every point-cloud result came from synthetic clouds. This is
the first run of the `m3c2` backend on real lidar. It is a no-change test: it
measures how many candidates the pipeline raises when nothing moved. It says
nothing about whether the pipeline finds real change in point clouds.

**Data (real, public domain).** USGS 3D Elevation Program collection
`HI_Volcano_B1_2019`, a 1 km square near Leilani Estates, Hawaii, ground class
only, 29,119,310 points. One campaign, split by flight day: 2019-07-19
(5,440,859 points) against 2019-07-21 and 22 (23,678,451 points). Details and
how to fetch it are in [DATA.md](DATA.md).

**Declared first.** The project file, stable area, held-out region (eastern
quarter, 50 m guard) and all parameters were committed before the comparison
ran (commit `01465b3`), and it was run once. One file changed after that
commit: the stable-area file gained the required `swort_crs` member, because
the intake check refused it without one. No analysis parameter changed.

**Result.** Evidence file:
[results/leilani_null_evidence.json](results/leilani_null_evidence.json).

| Measure | Value |
|---|---|
| Cells compared (2 m) | 201,020 of 251,001 |
| Vertical offset applied | 0.000 m |
| Checkpoint residual after alignment | median -0.002 m, robust spread 0.018 m (n = 61,622) |
| Median detection limit | 0.064 m |
| Cells above the limit | 6,292 (3.1% of compared) |
| **Candidates raised (4 or more joined cells)** | **116, all false by construction** |
| Area of those candidates | 2,544 m2, 0.3% of the compared area; median 20 m2, largest 92 m2 |
| Direction | 110 lowering, 6 gain |
| Held-out ground: share above the limit | 4.28% against a nominal 5% (53,298 cells) |
| Held-out ground: residual | median -0.005 m, robust spread 0.024 m |
| Compute time for the comparison | 18.0 s |

**What this shows.**

1. The point-cloud path runs on real data at this size in seconds.
2. The detection limit transfers to ground it was not derived from: 4.28% of
   held-out stable cells exceed a limit built for 5%. This is the check that
   failed on the Svalbard grids in section 5; here it passes.
3. A calibrated limit still leaves false candidates. 116 small patches were
   raised on ground where nothing is known to have moved. An analyst would have
   to dismiss every one. Requiring 8 joined cells instead of 4 would have cut
   this to 17, as the sensitivity table in the evidence file shows, but the
   threshold was declared at 4 and is not changed after the fact.
4. The false candidates lean one way (110 lowering, 6 gain). The cause was not
   investigated. A likely one is that the two days sample vegetation or rough
   lava edges differently in the ground class. That is a guess, not a finding.

**What this does not show.**

- It is one campaign and one sensor, days apart. A repeat survey years apart,
  with a different sensor or processing, will have a higher noise floor. This
  is a best case.
- No real change was present, so no detection rate can be taken from it.
- The vertical reference was not read from the collection metadata. Both
  inputs share it, so it cancels here, but it is unverified.
- A true repeat pair was sought and not found: the 2017 island-wide collection
  has no points at this site or at the Kilauea summit box that was tried.
