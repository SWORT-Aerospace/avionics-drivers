<!-- SPDX-License-Identifier: Apache-2.0 -->
# SWORT Adaptive Observatory: integrated adaptive-observation demonstrator

> **Simulation and replay only.** No aircraft, no instrument and no flight
> controller was commanded. Navigation evidence is either a synthetic model or
> a replay of recorded ArduCopter SITL telemetry. Nothing here is a claim of
> flight readiness, operational safety or commercial validation.

The long-term goal is a removable airborne science module that judges
navigation and measurement quality, asks for a useful follow-up observation
while the aircraft can still fly it, and stays inside limits that something
independent enforces:

**observe, assess evidence, form hypotheses, select a next measurement, check
flight constraints, collect, verify.**

This milestone is one bounded step toward it: a reproducible simulated survey
mission in which navigation quality and instrument quality change
independently, flown by four systems on identical worlds, and scored against
truth that only the evaluator holds.

## In plain words

An aircraft flies a survey. Some of what it collects turns out bad, and
normally nobody knows until after landing. This experiment asks whether a
small science module could notice in flight, and spend spare battery
re-measuring the parts worth re-measuring.

| Step | What happens | Who does it |
|---|---|---|
| 1. Observe | fly a survey line and record elevation for each tile | instrument (simulated) |
| 2. Judge | score each tile: enough returns, clean fit, navigation good enough? | science module |
| 3. Ask | propose one follow-up from a short fixed list, with the reason and the cost | planner |
| 4. Check | accept or reject it against boundary, battery reserve and navigation limits | independent checker |
| 5. Verify | compare what was accepted with the truth nobody onboard could see | evaluator, after the flight |

Four systems fly the same missions: one that never adapts (A), one that only
watches navigation (B), one that only adapts (C), and one that does both (D).

## The result, stated first

<p align="center">
  <img src="figures/evaluation_synthetic.png" alt="Mean verified and wrongly accepted tiles per mission for configurations A to D, held-out synthetic seeds" width="92%">
</p>

The research question was whether combining navigation-quality information
with measurement-recoverability estimates increases independently verified
coverage under a fixed budget. **On the held-out evaluation seeds it did not.**

| Held-out synthetic missions (540), mean of 96 tiles | Verified against truth | Accepted but wrong |
|---|---|---|
| A. Fixed survey plan | 72.9 | 8.6 |
| B. Flight-resilience awareness alone | 68.5 | 6.1 |
| C. Adaptive observation alone | **78.0** | 8.1 |
| D. Integrated flight-aware adaptive observation | 73.9 | **6.0** |

- D verified **4.1 fewer** tiles than C (95% interval 3.1 to 5.2 fewer) and
  accepted **2.2 fewer wrong** tiles. It trades coverage for fewer wrong
  acceptances; it does not win on the primary outcome.
- Most of the loss comes from D asking the flight controller to return when
  reported navigation quality is far outside the limit. Where no mission ended
  early, D is 1.1 tiles behind C and has 1.5 fewer wrong tiles.
- The recoverability model beat the simple repeat-pass rule by 0.2 tiles, an
  interval that includes zero. It flew fewer follow-up tiles (4.8 against 7.6).
- When onboard metrics looked good and the data were wrong, **every** system
  accepted about 53 of 96 tiles wrongly. Nothing here detects that.

Full tables, the replay results and the failed hypotheses are in
[RESULTS.md](RESULTS.md).

## Second round: two fixes tested (protocol version 2)

Two weaknesses above were turned into changes, frozen as a new protocol before
any new evaluation seed was run, then evaluated once on fresh seeds.

| Change | What it does | Held-out result (540 synthetic missions) |
|---|---|---|
| Corroborated return (I) | return only when the navigation source itself is reported invalid, not on a poor quality score alone | **+3.2** verified tiles over D (interval 2.1 to 4.3); still 1.2 behind C; missions ended early fall from 45 to 14 |
| Ground-control check (J) | compare four surveyed control tiles with what the instrument measured, and refuse the data if they disagree | wrong tiles **0.4** against 7.9 for C; under a constant height bias, 0 wrong against 93 |

| Mean of 96 tiles | Verified | Accepted but wrong |
|---|---|---|
| C. Adaptive observation alone | **78.9** | 7.9 |
| D. Integrated, eager return | 74.6 | 5.9 |
| I. Integrated, corroborated return | 77.7 | 5.9 |
| J. I plus ground-control check | 76.4 | **0.4** |

What did not improve: the integrated design still verifies fewer tiles than
adaptive observation alone, and the false-alarm case (navigation reported bad
when it was fine) still costs about 9 tiles. The control check needs surveyed
ground points, which the simulation assumes exist. Details are in
[RESULTS.md](RESULTS.md) sections 9 to 13 and [PROTOCOL.md](PROTOCOL.md).

## See one mission

`adaptobs run` writes a self-contained replay page. The operator view shows
only what the system knew; a separate evaluator tab shows the truth.

<p align="center">
  <img src="figures/console-replay.jpg" alt="Replay console, operator view: collection plan, navigation and instrument evidence, proposed next observation and decision timeline. Labelled as a simulation replay." width="92%">
</p>

A screenshot shows that the page renders. It is not evidence that adaptive
behaviour works; the evidence is the table above and [RESULTS.md](RESULTS.md).

## What exists

| Part | State |
|---|---|
| Six validated interface records | implemented, tested |
| Science-module (pod) emulator | implemented; instrument physics are simulated |
| Navigation-quality adapter | implemented; synthetic source and recorded-flight replay |
| Bounded deterministic planner, seven-action list | implemented |
| Independent constraint checker | implemented; boundary cases tested |
| Evaluation harness holding truth | implemented; a test enforces the separation |
| Nine synthetic scenario families, four replay families | implemented |
| Frozen protocol, development and evaluation seed split | frozen in commit `769f33b`, evaluated once |
| Experiment console (replay page) | implemented |
| Pod hardware | interface-level architecture and budget only; nothing built or measured |
| Hardware in the loop, any flight | not done |

## Reproduce

```sh
pip install -e "programs/aerial-observatory[adaptive,dev]"
adaptobs protocol                                   # frozen protocol id and hash
adaptobs run --family F4 --seed 2000 --config D --out /tmp/adaptobs-demo
#   open /tmp/adaptobs-demo/console.html
adaptobs matrix --split evaluation --out /tmp/eval.json            # about 2 minutes
adaptobs matrix --split evaluation --replay --out /tmp/replay.json # recorded-flight replay
adaptobs --protocol adaptive-observation-v2 matrix --split evaluation --out /tmp/eval2.json  # second round
python programs/aerial-observatory/tools/adaptive_summary.py /tmp/eval.json
python programs/aerial-observatory/tools/plot_adaptive_results.py /tmp/eval.json /tmp/eval.png   # needs matplotlib
pytest programs/aerial-observatory/adaptiveobs -q
```

The runs are deterministic. `results/evaluation_synthetic.json.gz` and
`results/evaluation_replay.json.gz` are the frozen outputs.

## Documents

| | |
|---|---|
| [ARCHITECTURE.md](ARCHITECTURE.md) | responsibilities, interfaces, action list, constraint checker, truth separation |
| [PROTOCOL.md](PROTOCOL.md) | frozen evaluation protocol, scenarios, what was decided on which seeds |
| [RESULTS.md](RESULTS.md) | comparative results, feature removal, negative findings, limits |
| [RESILIENCE-INTEGRATION.md](RESILIENCE-INTEGRATION.md) | live SITL baseline, one configuration change, the replay adapter |
| [INTERCEPTOR-METHODS.md](INTERCEPTOR-METHODS.md) | status of the XTECH Interceptor method assessment |
| [POD.md](POD.md), [pod_budget.csv](pod_budget.csv) | pod interface architecture, framework trade, editable budget |
| [TERRAIN-NAV-SHADOW.md](TERRAIN-NAV-SHADOW.md) | specification for an optional terrain-consistency shadow interface |
| [DESIGN-PARTNER.md](DESIGN-PARTNER.md), [outreach/](outreach/) | research offer and unsent drafts |

## Separation from the other programs

- **GNSS resilience kit** (`harness/`): not imported. The replay adapter reads
  the kit's published flight-record files; the kit does not know it exists.
- **Terrain Watch** (`terrainwatch/`): not imported and not fed by this
  package. Its outputs do not reach any navigation or planning logic.
- **CSIA** (a separate repository): not a dependency.
