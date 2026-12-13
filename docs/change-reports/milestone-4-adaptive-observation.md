<!-- SPDX-License-Identifier: Apache-2.0 -->
# Change report: integrated adaptive-observation demonstrator

Branch `claude/adaptive-observation`, stacked on `claude/terrain-watch`
(commit `91d0a73`), which is itself stacked on `claude/trustworthy-grading`
(open pull request 1 into `main`). No pull request was opened for this branch,
nothing was merged, and no history was rewritten.

**End status: a simulation demonstrator with a negative primary result.
Neither bench ready nor shadow-flight ready.**

## 1. Repository state, checked before changing anything

| Statement in the brief | Checked | Finding |
|---|---|---|
| Resilience kit grades ArduCopter 4.7.3 SITL at D, 5 of 14 | re-flown live | reproduced: D, 5 of 14, `resilience-grade/2`, valid, same verdict per scenario; the binary is a fresh build with a different hash |
| Terrain Watch: 16 of 18 synthetic cases met, two M3C2 misses | `terrain matrix` | reproduced, V2 and V8 still misses |
| Terrain Watch evidence was separated | read `pipeline.py` | **not as described**: "independent checkpoints" also chose the co-registration and set the detection limit |
| Interceptor paper available | searched both repositories | not present; listed as never supplied |
| Programs are separate | read imports | true, and kept true |

No `CLAUDE.md` or contributor instructions exist in this repository beyond the
existing documents, which were followed (licence headers, no long dashes,
evidence labels).

## 2. What changed

**New package `programs/aerial-observatory/adaptiveobs/`** (command `adaptobs`):

- `schemas.py`: `NavigationQuality`, `SensorHealth`, `ObservationQuality`,
  `ObservationRequest`, `ConstraintDecision`, `MeasurementRecord`, validated on
  construction. Quality is never one number.
- `pod.py`: science-module emulator (acquisition, plane fit, noise estimate,
  repeat discrepancy, health, bounded recovery).
- `navquality.py`: turns a reported navigation state into the record.
- `planner.py`: deterministic; hypotheses with stated evidence; seven
  supported actions; marginal-cost selection inside the budget.
- `constraints.py`: independent checker (boundary, reserve, navigation, age,
  repeat and recovery limits, operator approval, missing information). It can
  reject any request and gives reasons.
- `coordinator.py`: eight configurations, one mission loop.
- `evalharness/`: world, scenarios, SITL-record replay, scoring, experiment
  runner. The only code that sees truth. A test parses the operational modules
  and fails if any imports it.
- `console.py` and template: a replay page with separate operational and
  evaluator views, labelled as simulation.
- `protocols/adaptive-observation-v1.json`: frozen, hash pinned by a test.

**Terrain Watch** (`terrainwatch/pipeline.py`, one new test, two example
projects): evidence roles reported by every run; optional contiguous held-out
region with a guard band. Outputs are unchanged when the option is not used.

**Resilience harness** (`harness/.../autopilot.py`): paths resolved so a
relative `--out` works. Grading untouched.

**Documents:** `programs/aerial-observatory/docs/adaptive-observatory/`
(README, ARCHITECTURE, PROTOCOL, RESULTS, RESILIENCE-INTEGRATION,
INTERCEPTOR-METHODS, POD and budget, TERRAIN-NAV-SHADOW, DESIGN-PARTNER,
unsent drafts, frozen outputs); section 5 of the Terrain Watch validation
document; part 3 of the research register; roadmap phase 1b; README status
rows; changelog; one CI step.

## 3. What was executed, and what kind of evidence each is

| Run | Kind | Result |
|---|---|---|
| `standard-v1` suite, 24 flights, suite defaults | **live SITL** | D, 5 of 14 |
| The same with `FS_EKF_THRESH` 0.6 | **live SITL** | D, 5 of 14; no flight changed verdict |
| 540 missions times 8 configurations, evaluation seeds | **synthetic simulation** | section 4 |
| 240 missions times 8 configurations, replay families | **replay of recorded SITL telemetry** inside a synthetic mission | section 4 |
| Terrain Watch real example with a declared hold-out | **real public data**, not an independent dataset | held-out check failed |
| Hardware in the loop, flight | **not run** | |

## 4. Results

Mean tiles of 96 per mission, held-out seeds.

| | Verified | Wrong but accepted |
|---|---|---|
| A fixed plan | 72.9 | 8.6 |
| B resilience awareness alone | 68.5 | 6.1 |
| C adaptive alone | 78.0 | 8.1 |
| D integrated | 73.9 | 6.0 |

- D minus C: -4.09 verified [-5.17, -3.05]; -2.17 wrong. **Primary hypothesis
  not supported.**
- The loss is concentrated in 49 missions where navigation-aware
  configurations asked to return, including on false alarms.
- Recoverability model against a simple repeat rule: +0.18 verified
  [-0.04, 0.41]; about 37% less follow-up flying.
- Slope-aware navigation use, added after development results: no effect.
- Constant-bias scenarios: every configuration accepted about 53 wrong tiles.
- Replay: fixed plan verified most overall; D ahead of C by 0.65 only where no
  mission ended early.
- Terrain Watch held-out stable ground: median residual +2.67 to +2.93 m,
  17.7% to 19.5% of cells over a limit set for 5%.

## 5. Checks

| Check | Result |
|---|---|
| `pytest programs/aerial-observatory` | 83 passed (Terrain Watch 32, adaptive observation 22, legacy and finance 29) |
| `pytest harness` | 78 passed, 1 skipped |
| `node groundstation/srk-assess.test.cjs` | passes |
| Licence-header check | passes |
| Scan of changed files for long dashes | none |
| `terrain matrix` | 16 of 18, unchanged |

## 6. Deviations from the brief, stated

1. **Interceptor assessment not delivered.** The paper is not available and an
   automated read of quoted excerpts was stopped by a safety control. A
   missing-source note replaces the traceability table.
2. **Three of six research sources could not be opened**; GOFusion's status is
   unverified. The planner is not claimed to follow any of them.
3. **No unseen-seed evaluation of the resilience change.** The suite has no
   seed parameter and was not edited; the result was null.
4. **Terrain Watch held-out evidence is spatially held out, not an independent
   dataset.** The rule was developed after viewing the whole example.
5. **The slope-aware change was made after seeing development results.** It is
   isolated as ablation H.
6. **Full SITL flight records are not committed** (size); summaries are.

## 7. Readiness

- Bench: **no.** No hardware selected; no embedded timing; budget is a
  template.
- Shadow flight: **no.** No pod, no operator, no approval, and the simulation
  result does not yet justify carrying one.
- Design-partner conversation: drafts exist; a person must choose recipients
  and send. Nothing was sent.

## 8. The single next experiment

**Replay on real rejected-survey logs from one operator**, with their
acceptance criteria replacing the placeholder thresholds, asking one question:
of the data they rejected after landing, what fraction was visible in flight
from reported navigation and instrument signals, and what fraction (like the
constant bias here) was not? It replaces the two weakest assumptions in this
milestone, the world model and the thresholds, with measurements, and it
decides whether the wrong-acceptance reduction is worth its coverage cost
before any hardware is bought. If no operator will share logs, the fallback is
protocol version 2 in simulation: a contingency rule that requires
corroboration before ending a mission, and an overlap check for constant
bias, on new evaluation seeds.
