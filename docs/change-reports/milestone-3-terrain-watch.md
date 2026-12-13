<!-- SPDX-License-Identifier: Apache-2.0 -->
# Change report: Terrain Watch - real-data feasibility, a bounded pilot, outreach readiness

Branch `claude/terrain-watch`, stacked on `claude/trustworthy-grading` (commit
`91ba430`). All work is inside `programs/aerial-observatory/`, plus pointers in
the top-level README, `docs/VERIFICATION.md` and the CI job. The GNSS
resilience kit is untouched.

**End status: Demonstration ready.** Not yet "design-partner outreach ready"
(two named items missing, below). Not "paid pilot ready".

## 1. The supplied report, checked against the checkout

Every statement in the report supplied with the brief was checked before any
change and found true of commit `91ba430`: the observation program existed as a
self-contained directory; its only comparison was the scalar `obs detect` on
simulated per-span values; the finance model was illustrative with acquisition
inputs; no real observation data had been run.

## 2. What changed

**A working measurement workflow (new package `terrainwatch/`, command `terrain`).**

- Project intake with recorded references and input hashes; incompatible
  surveys are rejected with the specific reason.
- Two named comparison backends on one grid: `m3c2` (py4dgeo, point clouds) and
  `dod` (elevation grids). They are stated not to be equivalent.
- Explicit stable areas, split into alignment controls and independent
  checkpoints; vertical-offset alignment; opt-in xdem co-registration for
  grids, accepted only if the independent checkpoints improve; a horizontal-
  shift diagnostic that reports and never corrects.
- A detection limit from the data, by slope class, or from provider-stated
  uncertainty, or withheld.
- Candidates with area, magnitudes, local limit, limitations, cross-section
  and horizontal distance to the nearest asset; a sensitivity table.
- History across dates (single interval, successive, reversal, insufficient
  evidence) with no interpolation or forecast.
- A self-contained review page and JSON, CSV and GeoJSON exports. Measurement
  state, review state and customer priority are three separate fields.
- `terrain matrix` reproduces the acceptance matrix; `terrain bench` measures
  compute time.

**A real public example.** Norwegian Polar Institute elevation models of the
Longyearbyen area, 1990 and 2009 (CC BY 4.0), fetched by a script pinned to one
commit with SHA-256 checks. No data is stored in the repository.

**Commercial material.** Decision record 0004 (existing-data entry), a draft
pilot statement of work, an existing-data pilot finance scenario with tests, an
outreach pack (nothing sent), a satellite-context note on NASA OPERA.

**Coherence.** Program README rewritten; roadmap reordered with exit criteria;
commercial model, decisions 0002 and 0003 and the milestone-2 report marked
where superseded; six overstatements in the research register corrected;
requirements matrix extended; the scalar demo relabelled as a legacy example.

## 3. What works now (verified on 2026-12-01)

- `pytest programs/aerial-observatory`: **60 passed** here (22 legacy, 31
  Terrain Watch, 7 finance). In a clean Python 3.12 environment with
  `[dev,terrain]` and without the optional xdem package and without the
  downloaded data, as CI will run it: **58 passed, 2 skipped** (the two skips
  are the xdem test and the real-data test).
- `terrain demo-synthetic` runs with both backends; `terrain matrix`
  reproduces the frozen validation record exactly; both real-example projects
  reproduce the frozen evidence exactly.
- Resilience kit unchanged: `pytest harness` 75 passed, 2 skipped;
  `groundstation/srk-assess.test.cjs` 18 passed.
- Licence-header check passes. No em or en dash in any changed text file.
- GitHub Actions `ci` on commit `1f5fc7c` (the commit before this line was
  added): **all 16 jobs passed**, including the changed observatory job, which
  installs the terrain extra and runs the tests, the synthetic example with
  both backends, the acceptance matrix and both finance models.
- **Not run:** the `sitl` workflow (untouched by this work); anything on
  hardware.

## 4. Validation, as measured

Acceptance criteria were written before any result
(`docs/terrain-watch/VALIDATION.md`, section 1) and were not changed.

- **16 of 18 pre-registered synthetic cases meet their criterion.**
- **Two misses, recorded and pinned in tests:** under M3C2 the mean magnitude
  of a small sharp-edged patch is 20 to 30% low (V2, V8). The patches are
  found, with the right sign and full recall, and the median is within 15%.
- False findings on unchanged synthetic ground: at most 4.93% of cells and
  0.63 candidates per 10,000 cells.
- One post-hoc case (`V3d*`, co-registration) is reported separately and not
  counted.
- Seven changes made after first results are listed with their reasons,
  including the one closest to tuning: the detection-limit rule was changed
  after seeing real data, in the conservative direction only.

**Real example (plausibility only, no ground truth).** With co-registration,
independent-checkpoint spread is 2.42 m and the detection limit is 4.5 to 8.7 m
by slope class; 82.7% of detected lowering area lies inside independently
mapped glacier outlines, which cover 13.5% of the site; 19 of the 20 largest
candidates are on glacier. An apparent 10.8 m horizontal shift between the
surveys as delivered was diagnosed and reduced to 1.65 m.

**Compute:** up to 8 million points per survey (15.5 s) and 16 million grid
cells (3.5 s) on 4 CPUs. **Analyst time: not measured.**

## 5. Real, synthetic, missing

| | |
|---|---|
| Real | the two elevation models and the glacier outlines; every number in section 4's real example |
| Synthetic | the acceptance matrix; the three-date history; all M3C2 results; the asset line in the real example |
| Missing | a real point-cloud pair; three real dates; surveyed reference points; a timed human review; point-cloud co-registration; ground classification |

The real example is glacier thinning on 20 m grids. It is not exposed-ground
erosion near infrastructure, and its detection limit is metres.

## 6. Research, and what could not be read

Six sources were named. **One was read** (NASA/JPL OPERA products overview).
**Five were refused by this environment's network policy** (CloudCompare M3C2
wiki, the M3C2 paper, the Earth Surface Dynamics Kalman-filter paper, the USGS
Lidar Base Specification, Propeller's quality-assurance page), and two OPERA
sub-pages were refused by the site. Each was tried a bounded number of times
and then left; network settings were not changed. Where a decision leans on
one of them, the register marks the evidence as search-level or prior
knowledge. No figure from an unread source is used in code or in a claim.

Six overstatements in the earlier research register were corrected:
constellation revisit versus an aircraft; flight-line precision versus
measurement accuracy; radar imagery versus an elevation model; terrestrial
laser scanning precision versus UAV data; public NASA data versus NASA
endorsement; scheduled products versus verified available datasets.

## 7. Commercial position

- **Entry (DECISION 0004):** one bounded pilot on a customer's existing
  surveys: one site, three dates, one change category, reviewed findings,
  exports, one walkthrough, one correction round. Price hypothesis USD 1,500.
- **Finance scenario:** direct cost 900, contribution 600 (40%). With 12
  additional specialist hours: direct cost 1,800, a loss of 300. Counting
  illustrative unpaid sample checks and outreach, the contribution per paid
  pilot is negative (-188). At this price a pilot buys evidence; it is not a
  business.
- **Unvalidated:** that any firm wants this; the price; the 8 hours; the buyer
  type; the change category; any geography. Nothing was sent to anyone.
- **Superseded:** corridor vegetation clearance as the entry (0002);
  partner-operated acquisition as the first step (0003); the acquisition
  finance model as the current scenario.

## 8. Before a customer dataset is accepted

1. A confidentiality agreement and written data-handling terms: where files
   are stored, who can open them, when they are deleted.
2. Written confirmation from the customer that they may share the data.
3. One real point-cloud pair run through the `m3c2` backend beforehand, or the
   customer told plainly that theirs will be the first.
4. A decision on misaligned point clouds: implement co-registration, or decline
   such datasets at the sample check.
5. A named person at SWORT to do and time the review.

## 9. Before any payment is accepted

1. Everything in section 8.
2. A sample-data check on that customer's data answered "proceed", in writing.
3. Statement-of-work terms reviewed by counsel: liability, confidentiality,
   intellectual property, refund. None is drafted here.
4. A legal entity able to invoice, and a decision on professional liability
   cover. Neither is established by anything in this repository.
5. A time log in use from the first hour.

## 10. Why not "design-partner outreach ready"

The pack is drafted: buyer profile and disqualifiers, customer and partner
emails, a follow-up, a discovery guide, a sample-data request, a tracking
template and the statement of work. Two things are missing:

1. **A verified prospect list.** Web pages could not be opened here, and an
   unverified list was not written. A person needs to build it by hand from
   firms' own pages, using published contact routes only.
2. **A sender.** A named person, a reply address, and a confidentiality
   agreement to offer when a prospect asks for one.

## 11. The single next experiment

Run **one real multi-date ground point-cloud dataset through the `m3c2`
backend, with a person reviewing every listed candidate and logging the time**
(ROADMAP Phase 2). It tests the backend that has only seen synthetic clouds,
exposes whether point-cloud co-registration must be built first, and replaces
the 8-hour planning figure with a measurement. An open candidate dataset is
named in `docs/terrain-watch/DATA.md`; it could not be downloaded from this
environment.
