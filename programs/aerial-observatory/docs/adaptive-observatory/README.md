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

## The result, stated first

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
python programs/aerial-observatory/tools/adaptive_summary.py /tmp/eval.json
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
